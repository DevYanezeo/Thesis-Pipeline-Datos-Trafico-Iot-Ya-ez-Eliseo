"""Menú por cursor."""
from __future__ import annotations

from pipeline.ui.widgets.retro_menu import MenuItem, RetroMenuList


def test_menu_cursor_bounds():
    items = [MenuItem("a", "A", ""), MenuItem("b", "B", "")]
    m = RetroMenuList(items)
    m.cursor = 1
    m.action_cursor_down()
    assert m.cursor == 1
    m.action_cursor_up()
    assert m.cursor == 0