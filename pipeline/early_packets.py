"""Metadatos de la variante de flujo completo (el horizonte N está en ``horizon.py``)."""
from __future__ import annotations

import pandas as pd


def apply_full_flow_metadata(flows: pd.DataFrame) -> pd.DataFrame:
    if flows.empty:
        return flows
    df = flows.copy()
    original = pd.to_numeric(df.get("bidirectional_packets", 0), errors="coerce").fillna(0).astype(int)
    df["original_flow_packet_count"] = original
    df["packet_horizon_n"] = None
    df["extraction_mode"] = "full_flow"
    df["used_packet_count"] = original
    _add_timestamp_columns(df)
    return df


def _add_timestamp_columns(df: pd.DataFrame) -> None:
    if "bidirectional_first_seen_ms" in df.columns:
        df["timestamp_start"] = pd.to_datetime(
            pd.to_numeric(df["bidirectional_first_seen_ms"], errors="coerce"),
            unit="ms",
            utc=True,
        ).astype(str)
    else:
        df["timestamp_start"] = ""
    if "bidirectional_last_seen_ms" in df.columns:
        df["timestamp_end"] = pd.to_datetime(
            pd.to_numeric(df["bidirectional_last_seen_ms"], errors="coerce"),
            unit="ms",
            utc=True,
        ).astype(str)
    else:
        df["timestamp_end"] = ""
