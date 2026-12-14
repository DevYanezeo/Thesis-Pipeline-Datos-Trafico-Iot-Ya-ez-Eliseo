"""Reporte HTML generado desde los JSON de salida."""
from __future__ import annotations

import json
from pathlib import Path
from datetime import datetime, timezone

import pandas as pd

from pipeline.dataset_profile import build_profile
from pipeline.report_html import build_report


def _write(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data), encoding="utf-8")


def _run_outputs(out: Path, *, privacy: str = "none", action: str = "port_scan") -> None:
    _write(out / "manifest.json", {
        "experiment_id": "00",
        "run_id": "r1",
        "privacy_mode": privacy,
        "labeling_stats": {"total_flows": 10, "attack_flows": 4, "benign_flows": 1, "background_flows": 5},
        "datasets": [{"parquet": "flows.parquet", "flow_count": 10}],
    })
    _write(out / "traceability_report.json", {
        "total_events": 2,
        "events_with_flow_pct": 50.0,
        "orphan_events_count": 1,
        "event_ip_status": [{
            "event_id": "e1", "action": action, "source_ip": "192.168.1.84",
            "target_ip": "192.168.1.81", "ip_status": "partial_visible",
            "missing_ips": ["192.168.1.84"],
        }],
    })


def test_folder_without_reports_writes_nothing(tmp_path: Path) -> None:
    assert build_report(tmp_path) is None
    assert not (tmp_path / "report.html").exists()


def test_run_report_shows_alerts_and_escapes_input(tmp_path: Path) -> None:
    _run_outputs(tmp_path, action="<script>alert(1)</script>")
    html = build_report(tmp_path).read_text(encoding="utf-8")
    assert "1 evento(s) sin ningún flujo asociado." in html
    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;" in html


def test_privacy_mode_hides_ips(tmp_path: Path) -> None:
    for mode in ("pseudonymize", "anonymize"):
        _run_outputs(tmp_path, privacy=mode)
        html = build_report(tmp_path).read_text(encoding="utf-8")
        assert "192.168.1." not in html


def test_stale_io_metrics_are_ignored(tmp_path: Path) -> None:
    _run_outputs(tmp_path)
    _write(tmp_path / "io_metrics.json", {"compression_ratio": 99.0})
    assert "Eficiencia de almacenamiento" not in build_report(tmp_path).read_text(encoding="utf-8")


def test_ml_report_flags_failed_validation(tmp_path: Path) -> None:
    _write(tmp_path / "feature_manifest.json", {"generated_at": "2026-01-02", "split": {"split_by": "temporal"}})
    _write(tmp_path / "validation_report.json", {
        "passed": False, "n_checks": 1, "n_failed": 1,
        "checks": [{"name": "split_ratio", "passed": False, "critical": True, "detail": "x"}],
    })
    _write(tmp_path / "benchmark_qa.json", {"generated_at": "2026-01-01", "models": {}})
    html = build_report(tmp_path).read_text(encoding="utf-8")
    assert "no usar este paquete" in html
    assert "aprendibilidad" not in html


def test_profile_flags_label_without_declared_pair() -> None:
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    ms = int(start.timestamp() * 1000)
    flows = pd.DataFrame({
        "src_ip": ["10.0.0.9", "10.0.0.5"],
        "dst_ip": ["10.0.0.1", "10.0.0.6"],
        "dst_port": [22, 80],
        "bidirectional_first_seen_ms": [ms, ms + 100],
        "bidirectional_last_seen_ms": [ms + 50, ms + 200],
        "bidirectional_packets": [31, 2],
        "dst2src_packets": [10, 0],
        "flow_label": ["attack", "background"],
        "event_id": ["e1", ""],
    })
    events = pd.DataFrame([{
        "event_id": "e1", "action": "syn_flood", "event_kind": "attack", "source_ip": "10.0.0.1",
        "target_ip": "10.0.0.2", "_ts_parsed": start, "duration_s": 30,
    }])

    profile = build_profile(flows, events, privacy="pseudonymize")

    event = profile["events"][0]
    assert (event["flows"], event["flows_in_window"], event["exact_pair_flows"]) == (1, 2, 0)
    assert "Ningún flujo usa el par origen–destino declarado." in event["notes"]
    assert "10.0.0." not in json.dumps(profile)
