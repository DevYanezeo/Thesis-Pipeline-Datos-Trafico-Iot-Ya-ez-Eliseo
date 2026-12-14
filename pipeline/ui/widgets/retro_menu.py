"""Lista de menú con cursor (local-architecture menu)."""
from __future__ import annotations

from dataclasses import dataclass

from textual import events
from textual.message import Message
from textual.reactive import reactive
from textual.widget import Widget

from pipeline.ui.theme import FG_FAINT, menu_row


@dataclass(frozen=True)
class MenuItem:
    id: str
    title: str
    desc: str
    separated: bool = False


class RetroMenuList(Widget):
    """Menú ↑↓ enter; digits 1-N."""

    can_focus = True
    DEFAULT_CSS = """
    RetroMenuList {
        height: auto;
        padding: 0 1;
    }
    """

    cursor: reactive[int] = reactive(0)

    class Activated(Message):
        def __init__(self, item_id: str) -> None:
            self.item_id = item_id
            super().__init__()

    def __init__(self, items: list[MenuItem], *, id: str | None = "main_menu") -> None:
        super().__init__(id=id)
        self._items = items

    def set_items(self, items: list[MenuItem]) -> None:
        self._items = items
        if self.cursor >= len(items):
            self.cursor = max(0, len(items) - 1)
        self.refresh()

    @property
    def items(self) -> list[MenuItem]:
        return self._items

    def render(self) -> str:
        lines: list[str] = []
        for i, it in enumerate(self._items):
            if it.separated:
                lines.append(f"[{FG_FAINT}]{'─' * max(self.size.width - 4, 10)}[/]")
            lines.append(menu_row(i + 1, it.title, selected=(i == self.cursor), desc=it.desc, show_desc=True, width=self.size.width))
        return "\n".join(lines)

    def action_activate_cursor(self) -> None:
        if not self._items:
            return
        it = self._items[self.cursor]
        self.post_message(self.Activated(it.id))

    def action_cursor_up(self) -> None:
        if self.cursor > 0:
            self.cursor -= 1

    def action_cursor_down(self) -> None:
        if self.cursor < len(self._items) - 1:
            self.cursor += 1

    def on_key(self, event: events.Key) -> None:
        if event.key == "up":
            self.action_cursor_up()
            event.prevent_default()
            event.stop()
        elif event.key == "down":
            self.action_cursor_down()
            event.prevent_default()
            event.stop()
        elif event.key in ("enter", "space"):
            self.action_activate_cursor()
            event.prevent_default()
            event.stop()
        elif len(event.key) == 1 and event.key.isdigit():
            idx = int(event.key) - 1
            if 0 <= idx < len(self._items):
                self.cursor = idx
                self.action_activate_cursor()
                event.prevent_default()
                event.stop()