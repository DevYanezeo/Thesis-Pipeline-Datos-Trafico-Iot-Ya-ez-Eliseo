"""Mixin: chrome retro + idioma e/n."""
from __future__ import annotations

from textual import on
from textual.app import ComposeResult
from textual.events import Focus
from textual.widgets import Input

from pipeline.ui.i18n import DEFAULT_LOCALE, t
from pipeline.ui.screens.screen_paths import ScreenPath
from pipeline.ui.widgets.retro_chrome import RetroFooter, TopBar, footer_hint_for


def _app_locale(screen) -> str:
    if hasattr(screen.app, "locale"):
        return str(screen.app.locale)
    return DEFAULT_LOCALE


class RetroScreenMixin:
    """TopBar + RetroFooter en cada pantalla."""

    _screen_path: ScreenPath = ScreenPath.MENU
    _footer_key: str = "home"
    _top_right: str = "q quit"

    def compose_chrome(self) -> ComposeResult:
        yield TopBar(id="top_bar")
        yield RetroFooter(id="retro_footer")

    def apply_locale(self) -> None:
        loc = _app_locale(self)
        self.refresh_form_texts()
        try:
            bar = self.query_one("#top_bar", TopBar)
            bar.set_path(t(loc, f"path_{self._screen_path.name.lower()}"), right=self._top_right, locale=loc)
        except Exception:
            pass
        try:
            foot = self.query_one("#retro_footer", RetroFooter)
            foot.set_hint(footer_hint_for(self._footer_key, loc))
        except Exception:
            pass

    def on_mount(self) -> None:
        self.apply_locale()

    def on_screen_resume(self) -> None:
        """Pantallas instaladas se reutilizan: reaplicar idioma al volver a mostrarlas."""
        self.apply_locale()

    def refresh_form_texts(self) -> None:
        """Override en pantallas."""

    def _set_locale(self, code: str) -> None:
        app = self.app
        if hasattr(app, "set_locale"):
            app.set_locale(code)

    def action_locale_es(self) -> None:
        if _app_locale(self) != "es":
            self._set_locale("es")
            from pipeline.ui.i18n import t

            self.notify(t("es", "lang_switched_es"), timeout=1.5)

    def action_locale_en(self) -> None:
        if _app_locale(self) != "en":
            self._set_locale("en")
            self.notify(t("en", "lang_switched_en"), timeout=1.5)

    def _restore_footer_hint(self) -> None:
        try:
            from pipeline.ui.widgets.retro_chrome import RetroFooter, footer_hint_for

            loc = _app_locale(self)
            self.query_one("#retro_footer", RetroFooter).set_hint(
                footer_hint_for(self._footer_key, loc)
            )
        except Exception:
            pass

    @on(Focus)
    def _on_focus(self, event: Focus) -> None:
        if not isinstance(event.control, Input):
            return
        from pipeline.ui.widgets.retro_chrome import RetroFooter

        loc = _app_locale(self)
        try:
            self.query_one("#retro_footer", RetroFooter).set_hint(t(loc, "footer_editing"))
        except Exception:
            pass

    @on(Input.Blurred)
    def _input_blurred(self, _event: Input.Blurred) -> None:
        self._restore_footer_hint()


def install_locale_bindings(bindings: list) -> list:
    """Ctrl+E / Ctrl+N para idioma (no robar e/n al escribir en Input)."""
    extra = [
        ("ctrl+e", "locale_es", "Español"),
        ("ctrl+n", "locale_en", "English"),
    ]
    return list(bindings) + extra