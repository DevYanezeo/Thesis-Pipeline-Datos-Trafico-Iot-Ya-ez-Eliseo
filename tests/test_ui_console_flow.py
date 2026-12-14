"""Flujo completo de ConsoleScreen (headless): etapas finales y retorno al menú."""
from __future__ import annotations

import asyncio
import logging
import time

import pytest

pytest.importorskip("textual")

import pipeline.ui.screens.console as console  # noqa: E402
from pipeline.ui.app import PipelineUiApp  # noqa: E402
from pipeline.ui.handler import attach_pipeline_logging, detach_pipeline_logging  # noqa: E402


def _fake_runner(messages: list[tuple[int, str]], code: int):
    def run(buffer, *, verbose=False, **_opts):
        handler, prev = attach_pipeline_logging(buffer)
        try:
            lg = logging.getLogger("pipeline.fake")
            for level, msg in messages:
                lg.log(level, msg)
                time.sleep(0.03)
        finally:
            detach_pipeline_logging(handler, prev)
        return code

    return run


async def _run_console(monkeypatch, tmp_path, messages, code, after=None):
    monkeypatch.setattr(console, "run_full_pipeline", _fake_runner(messages, code))
    app = PipelineUiApp()
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()
        scr = console.ConsoleScreen(mode="run", verbose=False, run_opts={}, output_dir=tmp_path)
        app.push_screen(scr)
        for _ in range(60):
            await pilot.pause(0.1)
            if not scr.running:
                break
        await pilot.pause(0.5)
        if after is not None:
            await after(app, pilot, scr)
        return scr


def test_success_marks_every_stage_done(monkeypatch, tmp_path):
    msgs = [(logging.INFO, f"[{s}] x") for s in ("ingest", "extract", "label", "persist", "pipeline")]

    async def go():
        scr = await _run_console(monkeypatch, tmp_path, msgs, 0)
        assert not scr.running
        assert set(scr.stage_tracker.statuses().values()) == {"done"}

    asyncio.run(go())


def test_error_marks_failed_stage(monkeypatch, tmp_path):
    msgs = [(logging.INFO, "[ingest] x"), (logging.ERROR, "[extract] boom")]

    async def go():
        scr = await _run_console(monkeypatch, tmp_path, msgs, 1)
        st = scr.stage_tracker.statuses()
        assert st["extract"] == "error"
        assert st["ingest"] == "done"

    asyncio.run(go())


def test_q_returns_to_home_not_blank_screen(monkeypatch, tmp_path):
    msgs = [(logging.INFO, "[ingest] x")]

    async def go():
        async def after(app, pilot, _scr):
            await pilot.press("q")
            await pilot.pause(0.3)
            assert app.screen.__class__.__name__ == "HomeScreen"

        await _run_console(monkeypatch, tmp_path, msgs, 0, after=after)

    asyncio.run(go())

