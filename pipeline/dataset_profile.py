"""Perfil descriptivo del dataset etiquetado (``dataset_profile.json``).

Describe los flujos y la evidencia que respalda cada etiqueta. No modifica etiquetas ni
juzga si un evento ocurrió: entrega las cifras para que el investigador lo audite.
Las IP se enmascaran aquí mismo según el modo de privacidad de la corrida.
"""
from __future__ import annotations

import hashlib
import platform
from importlib import metadata as importlib_metadata
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from pipeline.dataset_spec import resolve_feature_columns
from pipeline.label import _event_window, annotate_ip_requirements
from pipeline.privacy import PrivacyMode, pseudonymize_ip

LABELS = ("attack", "benign", "background")
TIMELINE_BINS = 60
FEW_FLOWS = 5

#: Cortes fijos para que los histogramas de distintas corridas sean comparables.
DURATION_EDGES_MS = (0, 1, 10, 100, 1_000, 10_000, 60_000, np.inf)
DURATION_NAMES = ("<1 ms", "1–10 ms", "10–100 ms", "0,1–1 s", "1–10 s", "10–60 s", "≥60 s")
PACKET_EDGES = (0, 2, 3, 6, 11, 51, 501, np.inf)
PACKET_NAMES = ("1", "2", "3–5", "6–10", "11–50", "51–500", ">500")


def _num(frame: pd.DataFrame, column: str) -> pd.Series:
    if column not in frame.columns:
        return pd.Series(np.nan, index=frame.index, dtype=float)
    return pd.to_numeric(frame[column], errors="coerce")


def _round(value: Any, decimals: int = 2) -> float | None:
    return None if value is None or pd.isna(value) else round(float(value), decimals)


def _pct(part: float, total: float) -> float:
    return round(100.0 * part / total, 2) if total else 0.0


def _quantiles(series: pd.Series) -> dict[str, float | None]:
    clean = series.dropna()
    names = ("p25", "p50", "p75", "p95")
    if clean.empty:
        return dict.fromkeys(names)
    return {n: _round(v) for n, v in zip(names, clean.quantile([0.25, 0.5, 0.75, 0.95]))}


def _one_way_pct(frame: pd.DataFrame) -> float | None:
    """Flujos sin ningún paquete de respuesta (típico de sondeos o inundaciones)."""
    if "dst2src_packets" not in frame.columns or frame.empty:
        return None
    return _pct(int((_num(frame, "dst2src_packets") == 0).sum()), len(frame))


def _describe(frame: pd.DataFrame, total: int) -> dict[str, Any]:
    packets = _num(frame, "bidirectional_packets")
    volume = _num(frame, "bidirectional_bytes")
    return {
        "flows": len(frame),
        "flows_pct": _pct(len(frame), total),
        "packets": int(packets.sum()),
        "bytes": int(volume.sum()),
        "duration_ms": _quantiles(_num(frame, "bidirectional_duration_ms")),
        "packets_per_flow": _quantiles(packets),
        "bytes_per_flow": _quantiles(volume),
        "mean_packet_bytes": _round(volume.sum() / packets.sum()) if packets.sum() else None,
        "one_way_pct": _one_way_pct(frame),
    }


def _histogram(frame: pd.DataFrame, column: str, edges, names) -> dict[str, Any]:
    out: dict[str, Any] = {"bins": list(names), "pct": {}}
    for label in LABELS:
        values = _num(frame[frame["flow_label"] == label], column).dropna()
        if values.empty:
            continue
        counts, _ = np.histogram(values, bins=edges)
        out["pct"][label] = [_pct(int(c), len(values)) for c in counts]
    return out


def _top_by_label(frame: pd.DataFrame, column: str, limit: int = 8) -> list[dict[str, Any]]:
    if column not in frame.columns:
        return []
    table = pd.crosstab(frame[column].astype(str), frame["flow_label"])
    table["total"] = table.sum(axis=1)
    rows = table.sort_values("total", ascending=False).head(limit)
    return [
        {"value": str(value), **{c: int(row.get(c, 0)) for c in (*LABELS, "total")}}
        for value, row in rows.iterrows()
    ]


def _timeline(frame: pd.DataFrame, windows: list[dict[str, Any]]) -> dict[str, Any]:
    starts = _num(frame, "bidirectional_first_seen_ms").dropna()
    if starts.empty:
        return {}
    first, last = float(starts.min()), float(starts.max())
    width = max((last - first) / TIMELINE_BINS, 1.0)
    index = ((starts - first) // width).clip(0, TIMELINE_BINS - 1).astype(int)
    counts = {}
    for label in LABELS:
        picked = index[frame.loc[index.index, "flow_label"] == label]
        counts[label] = np.bincount(picked, minlength=TIMELINE_BINS).tolist()
    return {"start_ms": int(first), "bin_ms": width, "counts": counts, "events": windows}


def _quality(frame: pd.DataFrame) -> dict[str, Any]:
    """Duplicados y columnas sin información sobre las features que verá un modelo."""
    numerical, categorical = resolve_feature_columns(frame)
    features = numerical + categorical
    if not features or frame.empty:
        return {}
    duplicated = frame.duplicated(subset=features, keep=False)
    vectors = pd.util.hash_pandas_object(frame[features], index=False)
    labels_per_vector = frame["flow_label"].groupby(vectors.to_numpy()).nunique()
    mixed = labels_per_vector[labels_per_vector > 1].index
    constant = [c for c in features if frame[c].nunique(dropna=False) <= 1]
    cells = frame[features]
    return {
        "n_features": len(features),
        "duplicate_flows": int(duplicated.sum()),
        "duplicate_pct": _pct(int(duplicated.sum()), len(frame)),
        "duplicate_pct_by_label": {
            label: _pct(int(duplicated[frame["flow_label"] == label].sum()),
                        int((frame["flow_label"] == label).sum()))
            for label in LABELS
            if (frame["flow_label"] == label).any()
        },
        "cross_label_vectors": int(len(mixed)),
        "cross_label_flows": int(vectors.isin(mixed).sum()),
        "constant_features": constant,
        "null_cells_pct": _pct(int(cells.isna().sum().sum()), cells.size),
    }


def _evidence_by_label(flows: pd.DataFrame) -> dict[str, dict[str, int]]:
    if "label_evidence" not in flows.columns:
        return {}
    table = pd.crosstab(flows["flow_label"], flows["label_evidence"])
    return {
        str(label): {level: int(row.get(level, 0)) for level in ("pair", "one_ip", "time_only", "none")}
        for label, row in table.iterrows()
    }


def _event_evidence(
    flows: pd.DataFrame, events: pd.DataFrame, privacy: PrivacyMode
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    def mask(ip: str) -> str:
        if not ip or privacy == "none":
            return ip
        return pseudonymize_ip(ip) if privacy == "pseudonymize" else "(oculta)"

    events = events[events["event_kind"].isin(["attack", "benign"])]
    events = annotate_ip_requirements(events, flows)
    starts = _num(flows, "bidirectional_first_seen_ms")
    ends = _num(flows, "bidirectional_last_seen_ms").fillna(starts)
    src = flows.get("src_ip", pd.Series("", index=flows.index)).astype(str)
    dst = flows.get("dst_ip", pd.Series("", index=flows.index)).astype(str)

    rows: list[dict[str, Any]] = []
    windows: list[dict[str, Any]] = []
    for _, event in events.iterrows():
        begin, finish = _event_window(event)
        begin_ms, finish_ms = int(begin.timestamp() * 1000), int(finish.timestamp() * 1000)
        event_id = str(event.get("event_id", ""))
        source = str(event.get("source_ip", "") or "")
        target = str(event.get("target_ip", "") or "")
        mine = flows[flows["event_id"].astype(str) == event_id]

        pair = {source, target} - {""}
        exact = None
        if len(pair) == 2:
            exact = int(sum({a, b} == pair for a, b in zip(src[mine.index], dst[mine.index])))

        top_pairs = []
        keys = [c for c in ("src_ip", "dst_ip", "dst_port") if c in mine.columns]
        if keys and not mine.empty:
            grouped = mine.groupby(keys).size().sort_values(ascending=False).head(3)
            for key, count in grouped.items():
                values = dict(zip(keys, key if isinstance(key, tuple) else (key,)))
                top_pairs.append({
                    "src": mask(str(values.get("src_ip", ""))),
                    "dst": mask(str(values.get("dst_ip", ""))),
                    "dst_port": str(values.get("dst_port", "")),
                    "flows": int(count),
                })

        candidates = 0
        if "candidate_event_id" in flows.columns:
            candidates = int((flows["candidate_event_id"].astype(str) == event_id).sum())

        notes = []
        if candidates:
            notes.append(f"{candidates} flujos candidatos sin prueba del par declarado: quedan fuera del ML.")
        if mine.empty:
            notes.append("Evento sin flujos asociados.")
        else:
            if exact == 0:
                notes.append("Ningún flujo usa el par origen–destino declarado.")
            if len(mine) < FEW_FLOWS:
                notes.append(f"Etiqueta respaldada por menos de {FEW_FLOWS} flujos.")

        rows.append({
            "event_id": event_id,
            "action": str(event.get("action", "")),
            "kind": str(event.get("event_kind", "")),
            "window_s": _round((finish - begin).total_seconds()),
            "declared_source": mask(source),
            "declared_target": mask(target),
            "ip_status": str(event.get("ip_status", "")),
            "flows": len(mine),
            "flows_in_window": int(((starts <= finish_ms) & (ends >= begin_ms)).sum()),
            "exact_pair_flows": exact,
            "candidate_flows": candidates,
            "packets": int(_num(mine, "bidirectional_packets").sum()),
            "bytes": int(_num(mine, "bidirectional_bytes").sum()),
            "unique_dst_ports": int(mine["dst_port"].nunique()) if "dst_port" in mine.columns else None,
            "one_way_pct": _one_way_pct(mine),
            "top_pairs": top_pairs,
            "notes": notes,
        })
        windows.append({
            "event_id": event_id,
            "action": str(event.get("action", "")),
            "kind": str(event.get("event_kind", "")),
            "start_ms": begin_ms,
            "end_ms": finish_ms,
        })
    return rows, windows


def build_profile(
    flows: pd.DataFrame, events: pd.DataFrame, *, privacy: PrivacyMode = "none"
) -> dict[str, Any]:
    """Perfil de los flujos etiquetados (flujo completo, antes de aplicar privacidad)."""
    total = len(flows)
    starts = _num(flows, "bidirectional_first_seen_ms")
    ends = _num(flows, "bidirectional_last_seen_ms")
    sizes = [int((flows["flow_label"] == label).sum()) for label in LABELS]
    present = [s for s in sizes if s]
    event_rows, windows = _event_evidence(flows, events, privacy)
    ips: set[str] = set()
    for column in ("src_ip", "dst_ip"):
        if column in flows.columns:
            ips |= set(flows[column].astype(str))

    return {
        "overview": {
            **_describe(flows, total),
            "start_ms": None if starts.dropna().empty else int(starts.min()),
            "end_ms": None if ends.dropna().empty else int(ends.max()),
            "span_s": _round((ends.max() - starts.min()) / 1000.0),
            "unique_ips": len(ips),
            "imbalance_ratio": _round(max(present) / min(present), 1) if present else None,
        },
        "by_label": {
            label: _describe(flows[flows["flow_label"] == label], total)
            for label, size in zip(LABELS, sizes)
            if size
        },
        "events": event_rows,
        "evidence": _evidence_by_label(flows),
        "timeline": _timeline(flows, windows),
        "duration_histogram": _histogram(flows, "bidirectional_duration_ms", DURATION_EDGES_MS, DURATION_NAMES),
        "packets_histogram": _histogram(flows, "bidirectional_packets", PACKET_EDGES, PACKET_NAMES),
        "applications": _top_by_label(flows, "application_name"),
        "dst_ports": _top_by_label(flows, "dst_port"),
        "quality": _quality(flows),
    }


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def software_versions() -> dict[str, str]:
    versions = {"python": platform.python_version(), "system": f"{platform.system()} {platform.release()}"}
    for package in ("nfstream", "pandas", "polars", "pyarrow", "scikit-learn"):
        try:
            versions[package] = importlib_metadata.version(package)
        except importlib_metadata.PackageNotFoundError:
            continue
    return versions
