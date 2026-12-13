"""Rutas por defecto para la TUI (fixtures locales u upstream en Thesis-EY)."""
from __future__ import annotations

from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]


def repo_root() -> Path:
    return _REPO_ROOT


def default_metadata_json() -> Path:
    return _REPO_ROOT / "fixtures/upstream-run-00/metadata.json"


def default_output_dir() -> Path:
    return _REPO_ROOT / "output/demo-tui-00"


def discover_pcap() -> Path | None:
    candidates = (
        _REPO_ROOT / "fixtures/upstream-run-00/capture.pcap",
        Path.home() / "Documentos/Personal/Thesis-EY/fixtures/upstream-run-00/capture.pcap",
    )
    for p in candidates:
        if p.is_file():
            return p
    return None