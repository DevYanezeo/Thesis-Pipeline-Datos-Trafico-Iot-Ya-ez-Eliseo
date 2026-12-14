"""Rutas por defecto de la TUI."""
from __future__ import annotations

from pathlib import Path

from pipeline.ui.paths import default_metadata_json, default_output_dir, repo_root


def test_repo_root_is_pipeline_parent():
    root = repo_root()
    assert (root / "pipeline").is_dir()
    assert (root / "tests").is_dir()


def test_default_paths_are_under_repo():
    root = repo_root()
    meta = default_metadata_json()
    out = default_output_dir()
    assert meta == root / "fixtures/upstream-run-00/metadata.json"
    assert out == root / "output/demo-tui-00"
    assert isinstance(meta, Path)