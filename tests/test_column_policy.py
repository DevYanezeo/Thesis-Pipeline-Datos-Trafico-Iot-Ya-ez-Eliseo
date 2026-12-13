"""Política de columnas al persistir en modo personalizado."""
from __future__ import annotations

import pandas as pd
import pytest

from pipeline.column_policy import (
    apply_persist_column_selection,
    is_column_locked,
    persist_required_columns,
)
from pipeline.nfstream_columns import nfstream_column_name_set


def test_required_columns_locked():
    assert is_column_locked("src_ip")
    assert is_column_locked("flow_label")
    assert not is_column_locked("bidirectional_mean_ps")


def test_custom_cannot_drop_label_ips():
    cols = nfstream_column_name_set()
    if not cols:
        pytest.skip("NFStream no instalado")
    base = list(cols)[:5]
    df = pd.DataFrame({c: [1] for c in base})
    df["src_ip"] = "10.0.0.1"
    df["dst_ip"] = "10.0.0.2"
    df["flow_label"] = "attack"
    selected = [c for c in df.columns if c not in ("src_ip", "dst_ip")]
    out = apply_persist_column_selection(df, selected, nfstream_column_names=cols)
    assert "src_ip" in out.columns
    assert "dst_ip" in out.columns
    assert "flow_label" in out.columns


def test_required_set_covers_policy():
    req = persist_required_columns()
    assert "bidirectional_first_seen_ms" in req