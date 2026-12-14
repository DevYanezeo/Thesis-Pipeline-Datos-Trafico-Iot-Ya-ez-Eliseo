"""Pantalla de inicio: menú por cursor."""
from __future__ import annotations

from textual import on
from textual.app import ComposeResult
from textual.screen import Screen

from pipeline.ui.i18n import LOCALES, t
from pipeline.ui.screens.retro_screen_mixin import RetroScreenMixin, _app_locale, install_locale_bindings
from pipeline.ui.screens.screen_paths import ScreenPath
from pipeline.ui.widgets.form_fields import SectionHeader
from pipeline.ui.widgets.retro_chrome import top_action_hint
from pipeline.ui.widgets.retro_menu import MenuItem, RetroMenuList


class HomeScreen(RetroScreenMixin, Screen):
    _screen_path = ScreenPath.MENU
    _footer_key = "home"

    BINDINGS = install_locale_bindings([("q", "quit", "Salir"), ("l", "toggle_lang", "Idioma"), ("ctrl+l", "toggle_lang", "Idioma")])

    def compose(self) -> ComposeResult:
        yield from self.compose_chrome()
        yield SectionHeader("", id="menu_section")
        yield RetroMenuList([], id="main_menu")

    def _menu_items(self) -> list[MenuItem]:
        loc = _app_locale(self)
        return [
            MenuItem("run", t(loc, "home_run"), t(loc, "home_run_desc")),
            MenuItem("preprocess", t(loc, "home_preprocess"), t(loc, "home_preprocess_desc")),
            MenuItem("lang", f"{t(loc, 'home_lang')}: {dict(LOCALES)[loc]}", t(loc, "home_lang_desc"), separated=True),
        ]

    def on_mount(self) -> None:
        RetroScreenMixin.on_mount(self)
        self.query_one("#main_menu", RetroMenuList).focus()

    def refresh_form_texts(self) -> None:
        loc = _app_locale(self)
        self.query_one("#menu_section", SectionHeader).set_title(t(loc, "home_section_menu"), desc=t(loc, "home_tagline"))
        self.query_one("#main_menu", RetroMenuList).set_items(self._menu_items())
        self._top_right = top_action_hint(loc, kind="quit")

    @on(RetroMenuList.Activated)
    def _menu_activated(self, event: RetroMenuList.Activated) -> None:
        if event.item_id == "lang":
            self.action_toggle_lang()
            return
        routes = {
            "run": "form_run",
            "preprocess": "form_preprocess",
        }
        name = routes.get(event.item_id)
        if name:
            self.app.push_screen(name)

    def action_toggle_lang(self) -> None:
        self.app.set_locale("en" if _app_locale(self) == "es" else "es")

    def action_quit(self) -> None:
        self.app.exit()