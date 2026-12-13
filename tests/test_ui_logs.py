"""Tests del buffer y filtros de la consola TUI (sin Textual ni PCAP)."""
from __future__ import annotations

import logging
from datetime import datetime, timezone

from pipeline.ui.logs import (
    LogBuffer,
    LogFilter,
    LogLine,
    StageTracker,
    UiLogLevel,
    cycle_level_filter,
    default_stages_on,
    filtered_lines,
    level_from_logging,
    parse_stage,
    PREPROCESS_STAGES,
    RUN_STAGES,
)


def test_parse_stage_from_cli_prefixes():
    assert parse_stage("[ingest] PCAP=foo  metadata=bar") == "ingest"
    assert parse_stage("[extract] NFStream sobre cap") == "extract"
    assert parse_stage("[label] Correlación temporal") == "label"
    assert parse_stage("[preprocess] clases=three-class") == "preprocess"
    assert parse_stage("[validate] leakage check") == "validate"
    assert parse_stage("sin prefijo") == "pipeline"


def test_level_from_logging():
    assert level_from_logging(logging.ERROR) == UiLogLevel.ERROR
    assert level_from_logging(logging.WARNING) == UiLogLevel.WARNING
    assert level_from_logging(logging.INFO) == UiLogLevel.INFO


def test_cycle_level_filter():
    assert cycle_level_filter(0) == 1
    assert cycle_level_filter(1) == 2
    assert cycle_level_filter(2) == 0


def test_buffer_capacity_eviction():
    buf = LogBuffer(capacity=3)
    for i in range(4):
        evicted = buf.push(levelno=logging.INFO, message=f"line {i}")
        if i == 0:
            assert not evicted
        if i == 3:
            assert evicted
    assert len(buf.lines) == 3
    assert buf.lines[0].text == "line 1"


def test_buffer_pause_resume():
    buf = LogBuffer()
    buf.pause()
    buf.push(levelno=logging.INFO, message="[ingest] a")
    buf.push(levelno=logging.INFO, message="[ingest] b")
    assert len(buf.lines) == 0
    assert buf.pending_count == 2
    n = buf.resume()
    assert n == 2
    assert len(buf.lines) == 2


def test_filter_by_stage_and_solo():
    now = datetime.now(timezone.utc)
    lines = [
        LogLine("ingest", UiLogLevel.INFO, "a", "a", now),
        LogLine("extract", UiLogLevel.INFO, "b", "b", now),
    ]
    stages = default_stages_on(RUN_STAGES)
    stages["ingest"] = False
    filt = LogFilter(stages_on=stages)
    out = filtered_lines(lines, filt)
    assert len(out) == 1
    assert out[0].stage == "extract"

    filt.solo_stage = "ingest"
    out_solo = filtered_lines(lines, filt)
    assert len(out_solo) == 1
    assert out_solo[0].stage == "ingest"


def test_filter_by_level_and_query():
    now = datetime.now(timezone.utc)
    lines = [
        LogLine("pipeline", UiLogLevel.INFO, "ok", "ok", now),
        LogLine("pipeline", UiLogLevel.WARNING, "warn", "warn", now),
        LogLine("pipeline", UiLogLevel.ERROR, "fail", "fail", now),
    ]
    filt = LogFilter(stages_on=default_stages_on(["pipeline"]), level_mode=1)
    assert len(filtered_lines(lines, filt)) == 1
    filt.level_mode = 2
    assert len(filtered_lines(lines, filt)) == 2
    filt.level_mode = 0
    filt.query = "fail"
    assert len(filtered_lines(lines, filt)) == 1


def test_stage_tracker_advances_on_new_stage():
    now = datetime.now(timezone.utc)
    tr = StageTracker(RUN_STAGES)
    assert tr.status("ingest") == "running"
    tr.observe(LogLine("extract", UiLogLevel.INFO, "[extract] x", "x", now))
    assert tr.status("ingest") == "done"
    assert tr.status("extract") == "running"


def test_stage_tracker_error():
    now = datetime.now(timezone.utc)
    tr = StageTracker(RUN_STAGES)
    tr.observe(LogLine("label", UiLogLevel.ERROR, "[label] fail", "fail", now))
    assert tr.status("label") == "error"


def test_stage_tracker_mark_complete_error_closes_stages():
    now = datetime.now(timezone.utc)
    tr = StageTracker(RUN_STAGES)
    tr.observe(LogLine("extract", UiLogLevel.INFO, "[extract] ok", "ok", now))
    tr.mark_complete(error_stage="extract")
    assert tr.status("ingest") == "done"
    assert tr.status("extract") == "error"
    assert tr.status("label") == "done"


def test_level_filter_labels():
    from pipeline.ui.logs import level_filter_label

    assert level_filter_label(0) == "ALL"
    assert level_filter_label(1) == "ERR"
    assert level_filter_label(2) == "ERR+WRN"


def test_stage_tracker_mark_complete_success():
    now = datetime.now(timezone.utc)
    tr = StageTracker(RUN_STAGES)
    tr.observe(LogLine("persist", UiLogLevel.INFO, "[persist] ok", "ok", now))
    tr.mark_complete()
    assert tr.finished_success()
    assert all(tr.status(s) == "done" for s in RUN_STAGES)


def test_stage_tracker_untagged_line_keeps_current_stage():
    """Líneas sin prefijo [etapa] (bucket ``pipeline``) continúan la etapa en curso."""
    now = datetime.now(timezone.utc)
    tr = StageTracker(RUN_STAGES)
    tr.observe(LogLine("pipeline", UiLogLevel.INFO, "heartbeat", "heartbeat", now))
    assert tr.status("ingest") == "running"
    assert tr.status("pipeline") == "pending"


def test_stage_tracker_no_regress_after_later_stage():
    now = datetime.now(timezone.utc)
    order = PREPROCESS_STAGES
    tr = StageTracker(order)
    tr.observe(LogLine("validate", UiLogLevel.INFO, "[validate] ok", "ok", now))
    tr.observe(LogLine("preprocess", UiLogLevel.INFO, "[preprocess] late", "late", now))
    assert tr.status("validate") in ("running", "done")
    assert tr.status("preprocess") != "running"


def test_stage_tracker_elapsed_seconds():
    tr = StageTracker(("ingest", "extract"))
    t0 = tr._t0  # noqa: SLF001 — fixture de tiempo controlado
    assert tr.elapsed_seconds("ingest", now=t0 + 2.0) == 2.0
    assert not hasattr(tr, "stage_percent")  # sin porcentaje inventado
    tr.mark_complete()
    assert tr.status("ingest") == "done"


def test_preprocess_stages_parse_tags():
    for stage in ("preprocess", "split", "validate", "benchmark", "qa"):
        assert parse_stage(f"[{stage}] log") == stage

def test_untagged_lines_do_not_advance_to_last_stage():
    """Regresión: una línea sin [etapa] marcaba Label/Persist como terminadas."""
    import logging

    from pipeline.ui.logs import RUN_STAGES, LogBuffer, StageTracker

    buf = LogBuffer()
    for msg in (
        "[ingest] a",
        "[extract] NFStream",
        "Extracción NFStream: 19570 flujos",
        "  -> 19570 flujos extraídos",
        "[label] Correlación",
        "  -> attack=1 benign=0",
    ):
        buf.push(levelno=logging.INFO, message=msg, raw="INFO " + msg)
    tracker = StageTracker(RUN_STAGES)
    for line in buf.lines:
        tracker.observe(line)

    st = tracker.statuses()
    assert st["label"] == "running"
    assert st["ingest"] == st["extract"] == "done"
    assert st["persist"] == st["pipeline"] == "pending"
