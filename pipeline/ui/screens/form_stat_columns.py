"""Pantalla modal: columnas NFStream a conservar en modo personalizado."""
from __future__ import annotations

from textual.app import ComposeResult
from textual.containers import VerticalScroll
from textual.screen import ModalScreen
from textual.widgets import Static

from pipeline.column_policy import is_column_locked
from pipeline.nfstream_columns import nfstream_flow_columns
from pipeline.ui.i18n import t
from pipeline.ui.screens.retro_screen_mixin import _app_locale, install_locale_bindings
from pipeline.ui.widgets.form_fields import RetroToggleRow, SectionHeader


class StatColumnsScreen(ModalScreen):
    """Selección de columnas; las obligatorias no se pueden apagar."""

    BINDINGS = install_locale_bindings(
        [
            ("escape", "dismiss", "Volver"),
        ]
    )

    def __init__(
        self,
        *,
        selected: set[str] | None = None,
        id: str | None = None,
    ) -> None:
        super().__init__(id=id)
        self._columns = list(nfstream_flow_columns())
        if selected is None:
            self._selected = set(self._columns)
        else:
            self._selected = set(selected)

    def compose(self) -> ComposeResult:
        yield SectionHeader("", id="stat_cols_title")
        if not self._columns:
            yield Static("", id="stat_cols_empty")
        else:
            with VerticalScroll(id="stat_cols_scroll"):
                for name in self._columns:
                    locked = is_column_locked(name)
                    checked = name in self._selected or locked
                    yield RetroToggleRow(
                        name,
                        value=checked,
                        locked=locked,
                        id=f"col_{name}",
                    )

    def on_mount(self) -> None:
        loc = _app_locale(self)
        self.query_one("#stat_cols_title", SectionHeader).set_title(
            t(loc, "stat_cols_title"),
            desc=t(loc, "stat_cols_desc"),
        )
        if not self._columns:
            self.query_one("#stat_cols_empty", Static).update(t(loc, "stat_cols_empty"))

    def _collect(self) -> list[str]:
        out: list[str] = []
        for name in self._columns:
            try:
                row = self.query_one(f"#col_{name}", RetroToggleRow)
                if row.checked:
                    out.append(name)
            except Exception:
                if name in self._selected:
                    out.append(name)
        return sorted(out)

    def action_dismiss(self) -> None:
        self.dismiss(self._collect())