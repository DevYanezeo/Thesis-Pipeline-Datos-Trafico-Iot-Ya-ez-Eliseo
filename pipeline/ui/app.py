"""Aplicación Textual del pipeline."""
from __future__ import annotations

from pathlib import Path

from textual.app import App

from pipeline.ui.i18n import DEFAULT_LOCALE, normalize_locale, resolve_initial_locale


class PipelineUiApp(App):
    TITLE = "pipeline-iot · retroterm"
    CSS_PATH = Path(__file__).with_name("tui.css")
    locale: str = DEFAULT_LOCALE
    SHOW_HEADER = False
    SHOW_FOOTER = False

    def on_mount(self) -> None:
        from pipeline.ui.screens.form_preprocess import FormPreprocessScreen
        from pipeline.ui.screens.form_run import FormRunScreen
        from pipeline.ui.screens.home import HomeScreen

        self.install_screen(HomeScreen(), name="home")
        self.install_screen(FormRunScreen(), name="form_run")
        self.install_screen(FormPreprocessScreen(), name="form_preprocess")
        self.push_screen("home")

    def set_locale(self, locale: str) -> None:
        loc = normalize_locale(locale)
        if loc == self.locale:
            return
        self.locale = loc
        self._apply_locale_to_stack()

    def _apply_locale_to_stack(self) -> None:
        seen: set[int] = set()
        installed = list(getattr(self, "_installed_screens", {}).values())
        for screen in [*self.screen_stack, *installed]:
            if not hasattr(screen, "apply_locale") or not screen.is_attached:
                continue
            sid = id(screen)
            if sid in seen:
                continue
            seen.add(sid)
            if hasattr(screen, "apply_locale"):
                screen.apply_locale()


def run_ui(*, locale: str | None = None) -> int:
    """Arranca la consola. Devuelve 0 si la app terminó sin error de arranque."""
    try:
        app = PipelineUiApp()
        app.locale = resolve_initial_locale(cli=locale)
        app.run()
    except KeyboardInterrupt:
        return 130
    return 0