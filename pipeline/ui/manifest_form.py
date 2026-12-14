"""Carga de formularios TUI desde manifest.json / feature_manifest.json."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from pipeline.adapters.upstream_metadata_json import ordered_pcap_paths


@dataclass
class RunFormState:
    pcap: str = ""
    artifact_pcap_dir: str = ""
    metadata: str = ""
    output: str = ""
    packet_horizons: str = ""
    include_full: bool = False
    evaluate: bool = False
    privacy_mode: str = "none"
    ip_match: str = "lenient"
    statistical_mode: str = "default"
    statistical_columns: list[str] = field(default_factory=list)
    idle_timeout: int | None = None
    active_timeout: int | None = None
    n_dissections: int | None = None


@dataclass
class PreprocessFormState:
    input_parquet: str = ""
    output: str = ""
    test_size: float | None = None
    seed: int | None = None
    split_by: str | None = None
    stratify: bool | None = None
    classes: str | None = None
    scaler: str | None = None
    benchmark: bool | None = None
    evidence: str = "all"


def _horizons_string(horizons: list[Any], *, include_full_flag: bool) -> tuple[str, bool]:
    parts: list[str] = []
    include_full = include_full_flag
    for item in horizons:
        if item is None:
            include_full = True
            continue
        parts.append(str(int(item)))
    return ",".join(parts), include_full


def parse_run_manifest(path: Path) -> RunFormState:
    data = json.loads(path.read_text(encoding="utf-8"))
    out_dir = path.parent
    horizons_raw = data.get("packet_horizons") or []
    horizon_str, include_full = _horizons_string(
        list(horizons_raw),
        include_full_flag=bool(data.get("include_full_flow", False)),
    )
    stat_mode = data.get("statistical_mode")
    if not stat_mode:
        stat_mode = "off" if not data.get("statistical_analysis", True) else "default"
    stat_cols = data.get("statistical_columns") or []
    if stat_mode == "custom" and not stat_cols:
        stat_mode = "default"

    chunks = data.get("source_pcap_chunks")
    if chunks:
        artifact_dir = str(Path(chunks[0]).parent)
        pcap = ""
    else:
        artifact_dir = ""
        pcap = str(data.get("source_pcap") or "")

    timeouts = data.get("nfstream_timeouts") or {}
    return RunFormState(
        pcap=pcap,
        artifact_pcap_dir=artifact_dir,
        metadata=str(data.get("source_metadata") or ""),
        output=str(out_dir),
        packet_horizons=horizon_str,
        include_full=include_full,
        evaluate=any(e.get("io_metrics") for e in data.get("datasets") or []),
        privacy_mode=str(data.get("privacy_mode") or "none"),
        ip_match=str(data.get("ip_match") or "lenient"),
        statistical_mode=str(stat_mode),
        statistical_columns=list(stat_cols) if stat_cols else [],
        idle_timeout=timeouts.get("idle_timeout_s"),
        active_timeout=timeouts.get("active_timeout_s"),
        n_dissections=timeouts.get("n_dissections"),
    )


def parse_feature_manifest(path: Path) -> PreprocessFormState:
    data = json.loads(path.read_text(encoding="utf-8"))
    params = data.get("handoff_params") or {}
    split = data.get("split") or {}
    stratify = split.get("stratify") if "stratify" in split else params.get("stratify")
    return PreprocessFormState(
        test_size=params.get("test_size"),
        seed=params.get("seed") or split.get("seed"),
        split_by=params.get("split_by") or split.get("split_by"),
        stratify=stratify,
        classes=params.get("classes") or data.get("classes_mode"),
        scaler=params.get("scaler"),
        benchmark=params.get("benchmark"),
        evidence=str((data.get("evidence_filter") or {}).get("mode") or "all"),
    )


def parquet_from_run_manifest(manifest_path: Path) -> str | None:
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    out_dir = manifest_path.parent
    datasets = data.get("datasets") or []
    for entry in datasets:
        if entry.get("packet_horizon_n") is None:
            name = entry.get("parquet")
            if name:
                return str(out_dir / name)
    if datasets:
        name = datasets[0].get("parquet")
        if name:
            return str(out_dir / name)
    candidate = out_dir / "flows.parquet"
    if candidate.is_file():
        return str(candidate)
    return None


def preprocess_output_beside_run(manifest_path: Path) -> str:
    return str(manifest_path.parent / "ml-handoff")


def preview_pcap_chunks(metadata: Path, artifact_dir: Path) -> tuple[list[str] | None, str | None]:
    try:
        payload = json.loads(metadata.read_text(encoding="utf-8"))
        paths = ordered_pcap_paths(payload, artifact_dir)
        return [p.name for p in paths], None
    except Exception as exc:
        return None, str(exc)