"""Etiquetado por solapamiento temporal entre eventos y flujos.

Politica de etiquetado (acta reunion 10-jul-2026, DEC-003):
El ground truth del pipeline es DETERMINISTA y usa exactamente 3 clases objetivas:

    - ``attack``     : ataque artificial (evento JSON ``attack`` + solape temporal + coincidencia de IP).
    - ``benign``     : benigno artificial (evento JSON ``benign`` instrumentado, idem).
    - ``background`` : benigno natural / trafico no documentado en el JSON (sin solape con evento).

No existe una cuarta clase ``unknown``: un flujo sin correspondencia con ningun evento
es ``background`` por definicion (el JSON documenta episodios, no el trafico de fondo).
Cerrar ``unknown`` aqui mantiene el ground truth puro; la interpretacion "forzada vs
permisiva" de ``background`` (contarlo como normal o excluirlo) es una decision de
PREPROCESAMIENTO downstream (``python -m pipeline preprocess-ml``, flag ``--classes``), no
del etiquetado, para no contaminar el ground truth.

Prioridad ante solapes multiples: ``attack`` > ``benign`` (bitacora 4.2 / checklist punto 8).

Coincidencia de IP (decision propia de esta implementacion, una vez por evento):
el orquestador anota las IP que *cree* que participan, pero la captura puede mostrar otras
(NAT, VPN, IP de otra interfaz). Por eso la regla depende de cuales IP declaradas aparecen
como extremo de algun flujo de la captura:

    - ambas aparecen      -> el flujo debe tener exactamente ese par (cualquier sentido).
    - aparece solo una    -> el flujo debe tocar esa IP; el reporte indica cual falta.
    - no aparece ninguna  -> el evento no puede etiquetar flujos (queda huerfano).
    - no declara IP       -> no se filtra por IP (decide la ventana temporal).

Nivel de evidencia (columna ``label_evidence``), registrado en cada flujo que coincide:

    - ``pair``      : el flujo une exactamente el origen y destino declarados.
    - ``one_ip``    : solo se pudo comprobar una IP.
    - ``time_only`` : el evento no declara IP; solo coincide la ventana temporal.
    - ``none``      : el flujo no coincide con ningun evento.

``ip_match`` decide que evidencia basta para etiquetar. ``lenient`` (defecto) acepta las
tres primeras. ``strict`` solo ``pair``: el resto queda ``background`` con su evidencia y
``candidate_event_id``, y el preprocesamiento ML lo excluye (no esta probado que sea
normal). Justificacion completa en docs/ETIQUETADO.md.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import pandas as pd

IP_MATCH_MODES = ("lenient", "strict")
EVIDENCE_PAIR = "pair"
EVIDENCE_ONE_IP = "one_ip"
EVIDENCE_TIME_ONLY = "time_only"
EVIDENCE_NONE = "none"


@dataclass
class LabelingStats:
    total_flows: int
    labeled_flows: int
    attack_flows: int
    benign_flows: int
    background_flows: int

    def to_dict(self) -> dict[str, int]:
        return {
            "total_flows": self.total_flows,
            "labeled_flows": self.labeled_flows,
            "attack_flows": self.attack_flows,
            "benign_flows": self.benign_flows,
            "background_flows": self.background_flows,
        }


def _to_epoch_ms(value) -> int | None:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    if isinstance(value, (int, float)):
        return int(value)
    if isinstance(value, datetime):
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return int(value.timestamp() * 1000)
    return None


def _flow_window_ms(row: pd.Series) -> tuple[int | None, int | None]:
    start = _to_epoch_ms(row.get("bidirectional_first_seen_ms"))
    end = _to_epoch_ms(row.get("bidirectional_last_seen_ms"))
    if end is None:
        end = start
    return start, end


def _event_window(event: pd.Series) -> tuple[datetime, datetime]:
    start: datetime = event["_ts_parsed"]
    # duration_s=0 (upstream): ataque singular o benigno corto → ventana mínima 1 s.
    duration_s = float(event.get("duration_s", 0.0) or 0.0)
    if duration_s <= 0:
        duration_s = 1.0
    end = start + timedelta(seconds=duration_s)
    return start, end


def _overlaps(flow_start_ms: int, flow_end_ms: int, ev_start: datetime, ev_end: datetime) -> bool:
    ev_start_ms = int(ev_start.timestamp() * 1000)
    ev_end_ms = int(ev_end.timestamp() * 1000)
    return flow_start_ms <= ev_end_ms and flow_end_ms >= ev_start_ms


IP_STATUS_NO_IPS = "no_ips"
IP_STATUS_BOTH = "both_visible"
IP_STATUS_PARTIAL = "partial_visible"
IP_STATUS_NONE = "none_visible"


def _declared_ips(event: pd.Series) -> list[str]:
    ips: list[str] = []
    for key in ("source_ip", "target_ip"):
        value = str(event.get(key, "") or "").strip()
        if value and value.lower() not in ("nan", "none") and value not in ips:
            ips.append(value)
    return ips


def _capture_ips(flows: pd.DataFrame) -> set[str] | None:
    """IP que aparecen como extremo de algun flujo; ``None`` si no hay columnas IP."""
    if "src_ip" not in flows.columns or "dst_ip" not in flows.columns:
        return None
    return set(flows["src_ip"].astype(str)) | set(flows["dst_ip"].astype(str))


def annotate_ip_requirements(events: pd.DataFrame, flows: pd.DataFrame) -> pd.DataFrame:
    """Decide, una vez por evento, que IP se exige a un flujo (ver docstring del modulo).

    Agrega ``ip_status``, ``ip_required`` (tupla) e ``ip_missing`` (tupla de IP declaradas
    que no aparecen en la captura). Sin columnas IP en ``flows`` devuelve ``events`` sin cambios.
    """
    visible = _capture_ips(flows)
    if visible is None or events.empty:
        return events

    out = events.copy()
    statuses: list[str] = []
    required: list[tuple[str, ...]] = []
    missing: list[tuple[str, ...]] = []
    for _, event in out.iterrows():
        declared = _declared_ips(event)
        seen = [ip for ip in declared if ip in visible]
        lacking = tuple(ip for ip in declared if ip not in visible)
        if not declared:
            status = IP_STATUS_NO_IPS
        elif not seen:
            status = IP_STATUS_NONE
        elif len(seen) == len(declared):
            status = IP_STATUS_BOTH
        else:
            status = IP_STATUS_PARTIAL
        statuses.append(status)
        required.append(tuple(seen))
        missing.append(lacking)
    out["ip_status"] = statuses
    out["ip_required"] = required
    out["ip_missing"] = missing
    return out


def _ip_matches(flow_row: pd.Series, event: pd.Series) -> bool:
    """Coincidencia de IP segun el requisito decidido para el evento.

    Con el evento anotado por :func:`annotate_ip_requirements` aplica la regla por
    visibilidad. Sin anotar (llamada suelta) usa las IP declaradas: par exacto si son dos,
    tocar la IP si es una, sin filtro si no hay.
    """
    src = str(flow_row.get("src_ip", ""))
    dst = str(flow_row.get("dst_ip", ""))

    status = event.get("ip_status")
    if isinstance(status, str):
        if status == IP_STATUS_NO_IPS:
            return True
        if status == IP_STATUS_NONE:
            return False
        required = set(event.get("ip_required") or ())
        if len(required) >= 2:
            return {src, dst} == required
        return src in required or dst in required

    declared = set(_declared_ips(event))
    if not declared:
        return True
    if len(declared) == 1:
        return src in declared or dst in declared
    return {src, dst} == declared


def evidence_level(flow_row: pd.Series, event: pd.Series) -> str:
    """Que tan comprobado esta que un flujo que coincide pertenece al evento."""
    declared = set(_declared_ips(event))
    if not declared:
        return EVIDENCE_TIME_ONLY
    ends = {str(flow_row.get("src_ip", "")), str(flow_row.get("dst_ip", ""))}
    if len(declared) == 2 and ends == declared:
        return EVIDENCE_PAIR
    return EVIDENCE_ONE_IP


def compute_labeling_stats(flows: pd.DataFrame) -> LabelingStats:
    total = len(flows)
    if total == 0 or "flow_label" not in flows.columns:
        return LabelingStats(0, 0, 0, 0, 0)

    attack = int((flows["flow_label"] == "attack").sum())
    benign = int((flows["flow_label"] == "benign").sum())
    labeled = attack + benign
    background = total - labeled
    return LabelingStats(total, labeled, attack, benign, background)


def _align_relative_flow_timestamps(
    flows: pd.DataFrame,
    capture_started_at: datetime | None,
) -> pd.DataFrame:
    """Convierte ms relativos de captura a epoch ms si NFStream no usa epoch absoluto."""
    if flows.empty or capture_started_at is None:
        return flows
    if "bidirectional_first_seen_ms" not in flows.columns:
        return flows

    first_vals = pd.to_numeric(flows["bidirectional_first_seen_ms"], errors="coerce").dropna()
    if first_vals.empty or first_vals.max() >= 1_000_000_000_000:
        return flows

    anchor_ms = int(capture_started_at.timestamp() * 1000)
    min_rel = int(first_vals.min())
    df = flows.copy()
    df["bidirectional_first_seen_ms"] = (
        pd.to_numeric(df["bidirectional_first_seen_ms"], errors="coerce") - min_rel + anchor_ms
    )
    df["bidirectional_last_seen_ms"] = (
        pd.to_numeric(df["bidirectional_last_seen_ms"], errors="coerce") - min_rel + anchor_ms
    )
    return df


def _apply_event_to_flow(df: pd.DataFrame, idx, chosen: pd.Series, kind: str) -> None:
    action = str(chosen.get("action", ""))
    upstream_label = str(chosen.get("label", ""))
    # Esquema legacy: label traia el nombre de la accion; sirve si falta ``action``.
    if not action and upstream_label not in ("attack", "benign"):
        action = upstream_label

    df.at[idx, "flow_label"] = "attack" if kind == "attack" else "benign"
    df.at[idx, "event_action"] = action
    df.at[idx, "event_id"] = str(chosen.get("event_id", ""))
    df.at[idx, "event_sublabel"] = str(chosen.get("sublabel", ""))
    df.at[idx, "attack_category"] = str(chosen.get("category", ""))
    df.at[idx, "attack_subcategory"] = str(chosen.get("subcategory", ""))
    df.at[idx, "mitre_ref"] = str(chosen.get("mitre_ref", ""))
    df.at[idx, "event_tool"] = str(chosen.get("tool", ""))


def label_flows(
    flows: pd.DataFrame,
    metadata: pd.DataFrame,
    capture_started_at: datetime | None = None,
    *,
    ip_match: str = "lenient",
) -> pd.DataFrame:
    if ip_match not in IP_MATCH_MODES:
        raise ValueError(f"ip_match invalido: {ip_match!r}. Use uno de {IP_MATCH_MODES}")
    if flows.empty:
        return flows

    df = _align_relative_flow_timestamps(flows, capture_started_at)
    df["flow_label"] = "background"
    df["event_action"] = ""
    df["event_id"] = ""
    df["event_sublabel"] = ""
    df["attack_category"] = ""
    df["attack_subcategory"] = ""
    df["mitre_ref"] = ""
    df["event_tool"] = ""
    df["label_evidence"] = EVIDENCE_NONE
    df["candidate_event_id"] = ""

    events = metadata[metadata["event_kind"].isin(["attack", "benign"])].copy()
    if events.empty:
        return df
    events = annotate_ip_requirements(events, df)

    for idx, flow in df.iterrows():
        f_start, f_end = _flow_window_ms(flow)
        if f_start is None or f_end is None:
            continue

        matched_attack = None
        matched_benign = None
        candidate = None

        for _, event in events.iterrows():
            ev_start, ev_end = _event_window(event)
            if not _overlaps(f_start, f_end, ev_start, ev_end):
                continue
            if not _ip_matches(flow, event):
                continue
            if ip_match == "strict" and evidence_level(flow, event) != EVIDENCE_PAIR:
                # Un candidato de ataque pesa mas que uno benigno.
                if candidate is None or str(event.get("event_kind", "")) == "attack":
                    candidate = event
                continue

            kind = str(event.get("event_kind", ""))
            if kind == "attack":
                matched_attack = event
                break
            if kind == "benign" and matched_benign is None:
                matched_benign = event

        chosen = matched_attack if matched_attack is not None else matched_benign
        if chosen is None:
            if candidate is not None:
                df.at[idx, "label_evidence"] = evidence_level(flow, candidate)
                df.at[idx, "candidate_event_id"] = str(candidate.get("event_id", ""))
            continue

        df.at[idx, "label_evidence"] = evidence_level(flow, chosen)
        kind = str(chosen.get("event_kind", "benign"))
        _apply_event_to_flow(df, idx, chosen, kind)

    return df
