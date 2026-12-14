"""Toggles y choice lists para formularios retro."""
from __future__ import annotations

from dataclasses import dataclass
from textual import events
from textual.message import Message
from textual.reactive import reactive
from textual.widget import Widget

from pipeline.ui.theme import (
    ACCENT,
    FG,
    FG_DIM,
    choice_row,
    escape_rich,
    section_title,
    submit_action_row,
    toggle_row,
)


def short_tip(tip: str, *, max_len: int = 64) -> str:
    tip = tip.replace("\n", " ").strip()
    if len(tip) <= max_len:
        return tip
    cut = tip[: max_len - 1].rsplit(" ", 1)[0]
    return f"{cut}…"


def field_caption_markup(label: str, tip: str) -> str:
    """Título visible + línea corta de ayuda (tooltip sigue con el texto completo)."""
    sub = escape_rich(short_tip(tip))
    title = escape_rich(label)
    return f"[bold {FG}]{title}[/]\n[{FG_DIM}]{sub}[/]"


class SectionHeader(Widget):
    """Título de sección (1 línea)."""

    can_focus = False

    DEFAULT_CSS = """
    SectionHeader {
        height: auto;
        min-height: 1;
        margin: 0 0 0 0;
        padding: 0 1;
    }
    """

    def __init__(self, title: str, *, id: str | None = None) -> None:
        super().__init__(id=id)
        self._title = title
        self._desc = ""

    def set_title(self, title: str, *, desc: str = "") -> None:
        self._title = title
        self._desc = desc
        self.refresh()

    def render(self) -> str:
        head = section_title(self._title, width=max(self.size.width - 2, 40))
        if self._desc:
            return f"{head}\n[{FG_DIM}]{escape_rich(self._desc)}[/]"
        return head


class RetroToggleRow(Widget):
    can_focus = True
    DEFAULT_CSS = """
    RetroToggleRow {
        height: auto;
        min-height: 2;
        padding: 0 1 1 1;
    }
    """

    checked: reactive[bool] = reactive(False)
    focused_row: reactive[bool] = reactive(False)

    class Changed(Message):
        def __init__(self, value: bool) -> None:
            self.value = value
            super().__init__()

    def __init__(
        self,
        label: str,
        *,
        value: bool = False,
        tip: str = "",
        id: str | None = None,
        locked: bool = False,
    ) -> None:
        super().__init__(id=id)
        self._label = label
        self._tip = tip
        self._locked = locked
        self.checked = value or locked

    def set_label(self, label: str, *, tip: str | None = None) -> None:
        self._label = label
        if tip is not None:
            self._tip = tip
        self.refresh()

    def caption_markup(self) -> str:
        if self._tip:
            return field_caption_markup(self._label, self._tip)
        return f"[bold {FG}]{escape_rich(self._label)}[/]"

    def on_focus(self) -> None:
        self.focused_row = True
        if self._tip:
            self.tooltip = self._tip

    def on_blur(self) -> None:
        self.focused_row = False

    def render(self) -> str:
        row = toggle_row(self._label, checked=self.checked, selected=self.focused_row)
        if self._tip:
            hint = f"\n     [{FG_DIM}]{escape_rich(short_tip(self._tip, max_len=56))}[/]"
            return row + hint
        return row

    def toggle(self) -> None:
        if self._locked:
            return
        self.checked = not self.checked
        self.post_message(self.Changed(self.checked))

    def on_key(self, event: events.Key) -> None:
        if event.key in ("space", "enter"):
            self.toggle()
            event.prevent_default()
            event.stop()


@dataclass
class ChoiceOption:
    value: str
    label: str


class RetroChoiceList(Widget):
    can_focus = True
    DEFAULT_CSS = """
    RetroChoiceList {
        height: auto;
        min-height: 1;
        padding: 0 1;
    }
    """

    cursor: reactive[int] = reactive(0)
    value: reactive[str] = reactive("")
    focused_row: reactive[bool] = reactive(False)

    class Changed(Message):
        def __init__(self, value: str) -> None:
            self.value = value
            super().__init__()

    class Confirmed(Message):
        """Enter o espacio en la fila enfocada (después de aplicar el valor)."""

        def __init__(self, value: str) -> None:
            self.value = value
            super().__init__()

    def __init__(
        self,
        options: list[ChoiceOption],
        *,
        initial: str,
        tip: str = "",
        title: str = "",
        id: str | None = None,
        expanded: bool = False,
        select_on_navigate: bool = False,
    ) -> None:
        super().__init__(id=id)
        self._options = list(options)
        self._tip = tip
        self._title = title
        self._expanded = expanded
        self._select_on_navigate = select_on_navigate
        self.value = initial
        for i, o in enumerate(self._options):
            if o.value == initial:
                self.cursor = i
                break

    def set_options(self, options: list[ChoiceOption], *, keep_value: bool = True) -> None:
        prev = self.value if keep_value else ""
        self._options = list(options)
        self.cursor = 0
        for i, o in enumerate(self._options):
            if o.value == prev:
                self.cursor = i
                self.value = prev
                break
        else:
            if self._options:
                self.cursor = 0
                self.value = self._options[0].value
        self.refresh()

    def on_focus(self) -> None:
        self.focused_row = True
        if self._tip:
            self.tooltip = self._tip

    def on_blur(self) -> None:
        self.focused_row = False

    def set_title(self, title: str, *, tip: str | None = None) -> None:
        self._title = title
        if tip is not None:
            self._tip = tip
        self.refresh()

    def _header(self) -> str:
        if not self._title:
            return ""
        if self._tip:
            return field_caption_markup(self._title, self._tip) + "\n"
        return f"[bold {FG}]{escape_rich(self._title)}[/]\n"

    def render(self) -> str:
        head = self._header()
        if not self._expanded and not self.focused_row and self._options:
            label = next((o.label for o in self._options if o.value == self.value), self.value)
            return head + f"  [{FG}][●][/] {escape_rich(label)}  [{FG_DIM}]tab ↑↓[/]"
        lines = [head] if head else []
        for i, opt in enumerate(self._options):
            lines.append(
                choice_row(
                    opt.label,
                    picked=(opt.value == self.value),
                    selected=(i == self.cursor and self.focused_row),
                )
            )
        return "\n".join(lines)

    def _commit_cursor(self) -> None:
        if not self._options:
            return
        new_val = self._options[self.cursor].value
        if new_val != self.value:
            self.value = new_val
            self.post_message(self.Changed(self.value))

    def on_key(self, event: events.Key) -> None:
        if event.key == "up" and self.cursor > 0:
            self.cursor -= 1
            if self._select_on_navigate:
                self._commit_cursor()
            event.prevent_default()
            event.stop()
        elif event.key == "down" and self.cursor < len(self._options) - 1:
            self.cursor += 1
            if self._select_on_navigate:
                self._commit_cursor()
            event.prevent_default()
            event.stop()
        elif event.key in ("enter", "space"):
            if self._options:
                self._commit_cursor()
                self.post_message(self.Confirmed(self.value))
            event.prevent_default()
            event.stop()


class SubmitPressed(Message):
    """Usuario activó la fila Ejecutar del formulario."""


class RetroSubmitBar(Widget):
    """Acción principal visible bajo el formulario (⏎ / ctrl+s)."""

    can_focus = True
    DEFAULT_CSS = """
    RetroSubmitBar {
        height: auto;
        min-height: 3;
        margin: 1 0 0 0;
        padding: 0 1 1 1;
        border-top: solid #0C3D0C;
    }
    """

    focused_row: reactive[bool] = reactive(False)

    def __init__(self, *, title: str = "Ejecutar", hint: str = "ctrl+s", id: str | None = None) -> None:
        super().__init__(id=id)
        self._title = title
        self._hint = hint

    def set_labels(self, title: str, *, hint: str | None = None) -> None:
        self._title = title
        if hint is not None:
            self._hint = hint
        self.refresh()

    def on_focus(self) -> None:
        self.focused_row = True

    def on_blur(self) -> None:
        self.focused_row = False

    def render(self) -> str:
        return submit_action_row(self._title, hint=self._hint, selected=self.focused_row, width=max(self.size.width - 2, 40))

    def on_key(self, event: events.Key) -> None:
        if event.key in ("enter", "space"):
            self.post_message(SubmitPressed())
            event.prevent_default()
            event.stop()


def bind_label_tip(
    parent,
    label_id: str,
    field_id: str,
    label: str,
    tip: str,
) -> None:
    from textual.widgets import Input, Label

    try:
        lbl = parent.query_one(f"#{label_id}", Label)
        lbl.update(field_caption_markup(label, tip))
        lbl.tooltip = tip
        lbl.display = True
        lbl.can_focus = False
        if hasattr(lbl, "markup"):
            lbl.markup = True
    except Exception:
        pass
    try:
        inp = parent.query_one(f"#{field_id}", Input)
        inp.tooltip = tip
    except Exception:
        pass


def bind_choice_title(parent, choice_id: str, label: str, tip: str) -> None:
    try:
        choice = parent.query_one(f"#{choice_id}", RetroChoiceList)
        choice.set_title(label, tip=tip)
        choice.tooltip = tip
    except Exception:
        pass