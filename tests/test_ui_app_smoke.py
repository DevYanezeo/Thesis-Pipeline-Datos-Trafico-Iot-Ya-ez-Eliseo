"""Montaje Textual headless (requiere extra ``ui``: textual)."""
from __future__ import annotations

import asyncio

import pytest

pytest.importorskip("textual")

from pipeline.ui.app import PipelineUiApp  # noqa: E402


def _screen_name(pilot) -> str:
    return pilot.app.screen.__class__.__name__


async def _home_mounts():
    app = PipelineUiApp()
    async with app.run_test(size=(100, 32)) as pilot:
        await pilot.pause()
        assert _screen_name(pilot) == "HomeScreen"
        menu = pilot.app.screen.query_one("#main_menu")
        assert len(menu.items) == 3


async def _navigate_run_form():
    app = PipelineUiApp()
    async with app.run_test(size=(100, 40)) as pilot:
        await pilot.press("1")
        await pilot.pause()
        assert _screen_name(pilot) == "FormRunScreen"
        await pilot.press("escape")
        await pilot.pause()
        assert _screen_name(pilot) == "HomeScreen"


async def _locale_toggle_updates_menu():
    app = PipelineUiApp()
    async with app.run_test(size=(100, 32)) as pilot:
        await pilot.press("ctrl+n")
        await pilot.pause()
        assert pilot.app.locale == "en"
        await pilot.press("ctrl+e")
        await pilot.pause()
        assert pilot.app.locale == "es"


def test_app_home_mounts():
    asyncio.run(_home_mounts())


def test_app_navigate_form_and_back():
    asyncio.run(_navigate_run_form())


def test_app_locale_shortcuts():
    asyncio.run(_locale_toggle_updates_menu())


async def _starts_in_english():
    app = PipelineUiApp()
    app.locale = "en"
    async with app.run_test(size=(100, 32)) as pilot:
        await pilot.pause()
        assert pilot.app.locale == "en"
        menu = pilot.app.screen.query_one("#main_menu")
        titles = [it.title for it in menu.items]
        assert titles and titles[0].startswith("Run")


def test_app_initial_locale_en():
    asyncio.run(_starts_in_english())

async def _lang_menu_item_toggles():
    app = PipelineUiApp()
    async with app.run_test(size=(100, 32)) as pilot:
        await pilot.pause()
        menu = pilot.app.screen.query_one("#main_menu")
        assert len(menu.items) == 3
        assert "Idioma" in menu.items[2].title
        await pilot.press("3")
        await pilot.pause()
        assert pilot.app.locale == "en"
        assert "Language" in pilot.app.screen.query_one("#main_menu").items[2].title
        await pilot.press("l")
        await pilot.pause()
        assert pilot.app.locale == "es"
        assert _screen_name(pilot) == "HomeScreen"


def test_lang_menu_item_toggles():
    asyncio.run(_lang_menu_item_toggles())


def _section_titles(screen) -> str:
    return " ".join(str(w.render()) for w in screen.query("SectionHeader"))


async def _locale_applies_to_revisited_forms():
    app = PipelineUiApp()
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()
        # visita el formulario en ES, vuelve, cambia a EN y reentra
        await pilot.press("1")
        await pilot.pause()
        assert "Archivos" in _section_titles(pilot.app.screen)
        await pilot.press("escape")
        await pilot.pause()
        await pilot.press("l")
        await pilot.pause()
        assert pilot.app.locale == "en"
        await pilot.press("1")
        await pilot.pause()
        assert "Files" in _section_titles(pilot.app.screen)
        assert "Menu" in str(pilot.app.screen.query_one("#top_bar").render())
        # y de vuelta a ES
        await pilot.press("escape")
        await pilot.pause()
        await pilot.press("l")
        await pilot.pause()
        await pilot.press("1")
        await pilot.pause()
        assert "Archivos" in _section_titles(pilot.app.screen)


def test_locale_applies_to_revisited_forms():
    asyncio.run(_locale_applies_to_revisited_forms())
