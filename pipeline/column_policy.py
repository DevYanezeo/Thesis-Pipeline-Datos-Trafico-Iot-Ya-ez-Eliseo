"""Columnas que el pipeline debe conservar al filtrar salida NFStream."""
from __future__ import annotations

import pandas as pd

# Etiquetado, horizontes, IDs (label.py, early_packets.py, horizon.py, flow_ids.py).
PIPELINE_DERIVED_COLUMNS: frozenset[str] = frozenset(
    {
        "flow_id",
        "flow_label",
        "event_action",
        "event_id",
        "event_sublabel",
        "attack_category",
        "attack_subcategory",
        "mitre_ref",
        "event_tool",
        "label_evidence",
        "candidate_event_id",
        "scenario_id",
        "packet_horizon_n",
        "extraction_mode",
        "used_packet_count",
        "original_flow_packet_count",
        "source_ip",
        "target_ip",
    }
)

# NFStream + correlación temporal / horizonte (no se pueden apagar en modo personalizado).
NFSTREAM_REQUIRED_FOR_PIPELINE: frozenset[str] = frozenset(
    {
        "id",
        "src_ip",
        "dst_ip",
        "src_port",
        "dst_port",
        "protocol",
        "bidirectional_first_seen_ms",
        "bidirectional_last_seen_ms",
        "bidirectional_packets",
        "bidirectional_bytes",
        "bidirectional_duration_ms",
    }
)


def persist_required_columns() -> frozenset[str]:
    return NFSTREAM_REQUIRED_FOR_PIPELINE | PIPELINE_DERIVED_COLUMNS


def is_column_locked(name: str) -> bool:
    return name in NFSTREAM_REQUIRED_FOR_PIPELINE or name in PIPELINE_DERIVED_COLUMNS


def apply_persist_column_selection(
    df: pd.DataFrame,
    selected: list[str] | None,
    *,
    nfstream_column_names: frozenset[str],
) -> pd.DataFrame:
    """Filtra columnas NFStream no elegidas; conserva siempre derivadas del pipeline."""
    if selected is None or df.empty:
        return df
    required = persist_required_columns()
    chosen = set(selected) | required
    keep: list[str] = []
    for col in df.columns:
        if col in PIPELINE_DERIVED_COLUMNS or col not in nfstream_column_names:
            keep.append(col)
        elif col in chosen:
            keep.append(col)
    missing = [c for c in required if c in nfstream_column_names and c in df.columns and c not in keep]
    if missing:
        raise ValueError(f"Faltan columnas obligatorias tras filtro: {missing}")
    return df[[c for c in df.columns if c in keep]]