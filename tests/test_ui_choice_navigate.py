"""RetroChoiceList: flechas aplican valor con select_on_navigate."""
from __future__ import annotations

import asyncio

import pytest

pytest.importorskip("textual")

from textual.app import App, ComposeResult

from pipeline.ui.widgets.form_fields import ChoiceOption, RetroChoiceList


class _ChoiceApp(App):
    def compose(self) -> ComposeResult:
        yield RetroChoiceList(
            [
                ChoiceOption("none", "none"),
                ChoiceOption("pseudo", "pseudo"),
                ChoiceOption("anon", "anon"),
            ],
            initial="none",
            id="privacy",
            expanded=True,
            select_on_navigate=True,
        )


async def _arrow_changes_value():
    app = _ChoiceApp()
    async with app.run_test(size=(60, 20)) as pilot:
        await pilot.press("tab")
        await pilot.pause()
        w = app.query_one("#privacy", RetroChoiceList)
        assert w.value == "none"
        await pilot.press("down")
        await pilot.pause()
        assert w.value == "pseudo"
        await pilot.press("down")
        await pilot.pause()
        assert w.value == "anon"


def test_privacy_arrows_change_value():
    asyncio.run(_arrow_changes_value())