"""Horizonte de primeros N paquetes (detección temprana) medido por NFStream.

Un plugin copia las estadísticas de cada flujo mientras lleva N paquetes o menos y deja de
copiar después. Así TODAS las columnas de un dataset ``flows_nN`` salen de los mismos N
paquetes, en la misma pasada y sobre el mismo flujo que la variante completa. Ninguna
columna conserva valores del flujo entero ni se estima por proporción.
"""
from __future__ import annotations

import pandas as pd
from nfstream import NFPlugin

_PREFIXES = ("bidirectional_", "src2dst_", "dst2src_")
_STATS = (
    "first_seen_ms", "last_seen_ms", "duration_ms", "packets", "bytes",
    "min_ps", "mean_ps", "stddev_ps", "max_ps",
    "min_piat_ms", "mean_piat_ms", "stddev_piat_ms", "max_piat_ms",
    "syn_packets", "cwr_packets", "ece_packets", "urg_packets",
    "ack_packets", "psh_packets", "rst_packets", "fin_packets",
)
#: Lo que nDPI sabe de la aplicación también depende de cuántos paquetes ha visto.
_DISSECTION = (
    "application_name", "application_category_name", "application_is_guessed",
    "application_confidence", "requested_server_name", "client_fingerprint",
    "server_fingerprint", "user_agent", "content_type",
)
SNAPSHOT_COLUMNS = tuple(p + s for p in _PREFIXES for s in _STATS) + _DISSECTION
_UDPS = "udps."


def _name(horizon: int, column: str) -> str:
    return f"h{horizon}_{column}"


class HorizonSnapshot(NFPlugin):
    """Guarda en ``flow.udps`` el estado del flujo tras su paquete número N."""

    def __init__(self, horizons: tuple[int, ...]) -> None:
        super().__init__(horizons=tuple(horizons))

    def _copy(self, flow, horizon: int) -> None:
        for column in SNAPSHOT_COLUMNS:
            if hasattr(flow, column):
                setattr(flow.udps, _name(horizon, column), getattr(flow, column))

    def on_init(self, packet, flow) -> None:
        for horizon in self.horizons:
            self._copy(flow, horizon)

    def on_update(self, packet, flow) -> None:
        for horizon in self.horizons:
            if flow.bidirectional_packets <= horizon:
                self._copy(flow, horizon)


def drop_snapshots(flows: pd.DataFrame) -> pd.DataFrame:
    return flows.drop(columns=[c for c in flows.columns if c.startswith(_UDPS)])


def horizon_violations(flows: pd.DataFrame) -> list[str]:
    """Columnas de conteo que superan N: señal de que traen datos del flujo completo."""
    if "packet_horizon_n" not in flows.columns:
        return []
    limit = pd.to_numeric(flows["packet_horizon_n"], errors="coerce")
    if limit.isna().all():
        return []
    return [
        column
        for column in flows.columns
        if column.startswith(_PREFIXES)
        and column.endswith("packets")
        and (pd.to_numeric(flows[column], errors="coerce") > limit).any()
    ]


def apply_horizon(flows: pd.DataFrame, horizon: int) -> pd.DataFrame:
    """Dataset de los primeros ``horizon`` paquetes, con las mismas filas que el completo."""
    packets = _UDPS + _name(horizon, "bidirectional_packets")
    if packets not in flows.columns:
        raise ValueError(f"La extracción no incluyó el horizonte N={horizon}")

    out = flows.copy()
    original = pd.to_numeric(out["bidirectional_packets"], errors="coerce").fillna(0).astype(int)
    # Un flujo de N paquetes o menos ya es su propio horizonte: conserva los valores finales,
    # que incluyen la clasificación de aplicación que nDPI cierra al expirar el flujo.
    longer = original > horizon
    for column in SNAPSHOT_COLUMNS:
        source = _UDPS + _name(horizon, column)
        if column in out.columns and source in out.columns:
            out[column] = out[column].mask(longer, out[source])
    out = drop_snapshots(out)

    out["original_flow_packet_count"] = original
    out["used_packet_count"] = pd.to_numeric(out["bidirectional_packets"], errors="coerce").astype(int)
    out["packet_horizon_n"] = int(horizon)
    out["extraction_mode"] = "first_n_packets"
    for source, target in (
        ("bidirectional_first_seen_ms", "timestamp_start"),
        ("bidirectional_last_seen_ms", "timestamp_end"),
    ):
        if source in out.columns:
            out[target] = pd.to_datetime(pd.to_numeric(out[source], errors="coerce"), unit="ms", utc=True).astype(str)

    bad = horizon_violations(out)
    if bad:
        raise ValueError(f"Columnas con más de {horizon} paquetes: {', '.join(bad)}")
    return out
