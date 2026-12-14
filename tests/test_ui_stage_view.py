"""Tests de la vista Jenkins (progreso y conteos)."""
from __future__ import annotations

from datetime import datetime, timezone

from pipeline.ui.logs import LogLine, UiLogLevel
from rich.markup import render as render_markup

from pipeline.ui.logs import StageTracker, RUN_STAGES
from pipeline.ui.stage_view import (
    count_lines_by_stage,
    format_duration,
    completed_stages,
    render_pipeline_rail,
    render_pipeline_stage_grid,
)

_NOW = datetime.now(timezone.utc)


def test_count_lines_by_stage():
    lines = [
        LogLine("ingest", UiLogLevel.INFO, "a", "a", _NOW),
        LogLine("extract", UiLogLevel.INFO, "b", "b", _NOW),
        LogLine("extract", UiLogLevel.INFO, "c", "c", _NOW),
    ]
    c = count_lines_by_stage(lines)
    assert c["ingest"] == 1
    assert c["extract"] == 2


def test_completed_stages_counts_only_done():
    order = ("ingest", "extract", "label")
    statuses = {"ingest": "done", "extract": "running", "label": "pending"}
    assert completed_stages(statuses, order) == 1


def test_stage_box_shows_state_not_percent():
    from pipeline.ui.stage_view import render_stage_square

    for status in ("pending", "running", "done", "error"):
        box = "".join(render_stage_square(
            "extract", status, selected=False, elapsed=1.0, inner_w=12,
        ))
        assert "%" not in box


def test_stage_grid_header_reports_stage_count():
    tr = StageTracker(("a", "b", "c"))
    grid = render_pipeline_stage_grid(
        tr, ("a", "b", "c"), {"a": "done", "b": "running", "c": "pending"}, {"a": 2},
        selected="b", spinner_frame=0, width=80, total_elapsed=3.0, locale="es",
    )
    assert "1 de 3 etapas" in grid
    assert "%" not in grid


def test_format_duration():
    assert format_duration(0.4) == "400ms"
    assert format_duration(12.5) == "12.5s"
    assert format_duration(65) == "1m05s"


def test_stage_grid_markup_valid():
    tr = StageTracker(("a", "b", "c"))
    grid = render_pipeline_stage_grid(
        tr,
        ("a", "b", "c"),
        {"a": "done", "b": "running", "c": "pending"},
        {"a": 2, "b": 1},
        selected="b",
        spinner_frame=1,
        width=80,
        total_elapsed=3.0,
    )
    render_markup(grid)


def test_pipeline_rail_markup_valid():
    order = ("ingest", "extract", "label")
    statuses = {"ingest": "done", "extract": "running", "label": "pending"}
    counts = {"ingest": 3, "extract": 12}
    rail = render_pipeline_rail(
        order, statuses, counts, selected="extract", spinner_frame=1, width=80
    )
    render_markup(rail)  # no debe lanzar MarkupError