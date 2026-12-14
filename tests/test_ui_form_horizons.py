"""Campo único de horizontes en la TUI."""
from __future__ import annotations

from pipeline.ui.horizon_parse import horizons_field_error


def test_empty_horizons_ok_without_full():
    assert horizons_field_error("", include_full=False) is None


def test_single_horizon_valid():
    assert horizons_field_error("5", include_full=False) is None


def test_duplicate_horizons_invalid():
    err = horizons_field_error("5,5", include_full=False)
    assert err is not None