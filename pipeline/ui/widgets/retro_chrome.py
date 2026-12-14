"""Chrome persistente: top bar + footer (local-architecture)."""
from __future__ import annotations

from textual.reactive import reactive
from textual.widgets import Static

from pipeline.ui.i18n import t
from pipeline.ui.theme import footer_markup, top_bar_layout, top_bar_markup


class TopBar(Static):
    """Breadcrumb + idioma visible + hint derecho."""

    DEFAULT_CSS = """
    TopBar {
        dock: top;
        height: 1;
        width: 100%;
        padding: 0 0;
    }
    """

    crumb: reactive[str] = reactive("MENU")
    right_hint: reactive[str] = reactive("q quit")
    locale: reactive[str] = reactive("es")

    def render(self) -> str:
        return top_bar_markup(self.crumb, self.right_hint, locale=self.locale, width=self.size.width)

    def on_click(self, event) -> None:
        """Clic sobre ES·EN alterna el idioma."""
        _, start = top_bar_layout(self.crumb, self.right_hint, self.size.width)
        if start <= event.x < start + 5:
            app = self.app
            if hasattr(app, "set_locale"):
                app.set_locale("en" if self.locale == "es" else "es")

    def set_path(
        self,
        crumb: str,
        *,
        right: str | None = None,
        locale: str | None = None,
    ) -> None:
        self.crumb = crumb
        if right is not None:
            self.right_hint = right
        if locale is not None:
            self.locale = locale


class RetroFooter(Static):
    """Regla + leyenda de teclas (una línea corta)."""

    DEFAULT_CSS = """
    RetroFooter {
        dock: bottom;
        height: 2;
        width: 100%;
        padding: 0 0;
    }
    """

    hint_line: reactive[str] = reactive("")

    def render(self) -> str:
        return footer_markup(self.hint_line, width=self.size.width or 78)

    def set_hint(self, line: str) -> None:
        self.hint_line = line


def footer_hint_for(screen_key: str, locale: str) -> str:
    loc = locale
    hints = {
        "home": t(loc, "footer_home"),
        "form_run": t(loc, "footer_form_run"),
        "form_preprocess": t(loc, "footer_form_preprocess"),
        "console": t(loc, "footer_console"),
    }
    return hints.get(screen_key, t(loc, "footer_home"))


def top_action_hint(locale: str, *, kind: str) -> str:
    if kind == "quit":
        return t(locale, "top_quit")
    if kind == "back":
        return t(locale, "top_back")
    return t(locale, "top_quit")