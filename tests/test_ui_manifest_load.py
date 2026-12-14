"""Carga de manifest.json en estado de formulario."""
from __future__ import annotations

from pathlib import Path

from pipeline.ui.manifest_form import (
    parse_feature_manifest,
    parse_run_manifest,
    parquet_from_run_manifest,
)


_FIXTURE_MANIFEST = (
    Path(__file__).resolve().parents[1]
    / "fixtures/upstream-run-00/output/manifest.json"
)


def test_parse_run_manifest_fixture():
    if not _FIXTURE_MANIFEST.is_file():
        return
    state = parse_run_manifest(_FIXTURE_MANIFEST)
    assert state.metadata
    assert state.output == str(_FIXTURE_MANIFEST.parent)
    assert state.packet_horizons in ("5,10", "5, 10", "5,10") or "5" in state.packet_horizons
    assert state.privacy_mode == "none"


def test_parquet_from_run_manifest():
    if not _FIXTURE_MANIFEST.is_file():
        return
    path = parquet_from_run_manifest(_FIXTURE_MANIFEST)
    assert path is not None
    assert Path(path).name.startswith("flows")


def test_feature_manifest_handoff_params_roundtrip(tmp_path: Path):
    src = {
        "handoff_params": {
            "test_size": 0.3,
            "seed": 99,
            "split_by": "temporal",
            "stratify": False,
            "classes": "attack-benign",
            "scaler": "standard",
            "benchmark": True,
        }
    }
    p = tmp_path / "feature_manifest.json"
    import json

    p.write_text(json.dumps(src), encoding="utf-8")
    st = parse_feature_manifest(p)
    assert st.test_size == 0.3
    assert st.seed == 99
    assert st.split_by == "temporal"
    assert st.stratify is False
    assert st.classes == "attack-benign"