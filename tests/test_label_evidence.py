"""Evidencia de etiquetado y modos ``--ip-match`` / ``--evidence``."""
from __future__ import annotations

from datetime import datetime, timezone

import pandas as pd
import pytest

from pipeline.label import label_flows
from pipeline.preprocess import filter_by_evidence

START = datetime(2026, 1, 1, tzinfo=timezone.utc)
MS = int(START.timestamp() * 1000)


def _flows(pairs: list[tuple[str, str]]) -> pd.DataFrame:
    return pd.DataFrame({
        "src_ip": [a for a, _ in pairs],
        "dst_ip": [b for _, b in pairs],
        "bidirectional_first_seen_ms": [MS] * len(pairs),
        "bidirectional_last_seen_ms": [MS + 10] * len(pairs),
    })


def _event(source: str, target: str, kind: str = "benign", event_id: str = "e1") -> dict:
    return {
        "event_id": event_id, "event_kind": kind, "action": "x", "label": kind,
        "source_ip": source, "target_ip": target, "_ts_parsed": START, "duration_s": 10,
    }


#: El evento declara Ana -> Luis, pero Ana no está: solo hay un tercero llamando a Luis.
ABSENT_SOURCE = (_flows([("10.0.0.89", "10.0.0.81")]), pd.DataFrame([_event("10.0.0.84", "10.0.0.81")]))


def test_lenient_labels_but_records_partial_evidence() -> None:
    row = label_flows(*ABSENT_SOURCE).iloc[0]
    assert (row.flow_label, row.label_evidence, row.event_id) == ("benign", "one_ip", "e1")


def test_strict_does_not_label_without_declared_pair() -> None:
    row = label_flows(*ABSENT_SOURCE, ip_match="strict").iloc[0]
    assert (row.flow_label, row.label_evidence, row.event_id, row.candidate_event_id) == (
        "background", "one_ip", "", "e1",
    )


def test_strict_keeps_exact_pair() -> None:
    flows = _flows([("10.0.0.81", "10.0.0.84"), ("10.0.0.5", "10.0.0.6")])
    out = label_flows(flows, ABSENT_SOURCE[1], ip_match="strict")
    assert out.flow_label.tolist() == ["benign", "background"]
    assert out.label_evidence.tolist() == ["pair", "none"]


def test_unverified_background_never_reaches_ml() -> None:
    labeled = label_flows(*ABSENT_SOURCE, ip_match="strict")
    kept, excluded = filter_by_evidence(labeled, "all")
    assert kept.empty
    assert excluded == {"unverified_background": 1, "partial_labels": 0}


def test_verified_drops_partial_labels() -> None:
    kept, excluded = filter_by_evidence(label_flows(*ABSENT_SOURCE), "verified")
    assert kept.empty
    assert excluded == {"unverified_background": 0, "partial_labels": 1}


def test_invalid_mode_is_rejected() -> None:
    with pytest.raises(ValueError):
        label_flows(*ABSENT_SOURCE, ip_match="laxo")
