"""Filtrado de columnas en _persist_variant (dataframe sintético)."""
from __future__ import annotations

import pandas as pd

from pipeline.column_policy import apply_persist_column_selection
from pipeline.nfstream_columns import nfstream_column_name_set


def test_filter_keeps_subset_of_nfstream():
    nf = nfstream_column_name_set()
    if len(nf) < 4:
        return
    sample = list(nf)[:6]
    df = pd.DataFrame({c: [1, 2] for c in sample})
    df["flow_label"] = ["attack", "benign"]
    keep = sample[:2]
    out = apply_persist_column_selection(df, keep, nfstream_column_names=nf)
    assert "flow_label" in out.columns
    assert sample[0] in out.columns
    assert sample[1] in out.columns