"""Markup retro (local-architecture)."""
from __future__ import annotations

from pipeline.ui.theme import (
    choice_row,
    locale_strip,
    menu_row,
    section_title,
    stage_status_color,
    submit_action_row,
    top_bar_markup,
    toggle_row,
)


def test_section_title_contains_title():
    text = section_title("MAIN MENU", width=40)
    assert "MAIN MENU" in text


def test_menu_row_selected_has_caret():
    row = menu_row(1, "RUN", selected=True, desc="desc")
    assert "▸" in row
    assert "desc" in row


def test_toggle_row_checked():
    row = toggle_row("full", checked=True, selected=False)
    assert "[●]" in row


def test_toggle_row_unchecked():
    row = toggle_row("full", checked=False, selected=False)
    assert "[ ]" in row
    assert "[●]" not in row


def test_choice_row_picked_uses_filled_mark():
    row = choice_row("three-class", picked=True, selected=False)
    assert "[●]" in row
    assert "three-class" in row


def test_submit_action_row_contains_title_and_hint():
    row = submit_action_row("Ejecutar", hint="ctrl+s", selected=True)
    assert "Ejecutar" in row
    assert "ctrl+s" in row
    assert "▸" in row


def test_top_bar_markup_includes_crumb_and_locale():
    row = top_bar_markup("MENU ▸ RUN", "q quit", locale="en")
    assert "pipeline-iot" in row
    assert "EN" in row


def test_locale_strip_highlights_active():
    es = locale_strip("es")
    en = locale_strip("en")
    assert "ES" in es and "EN" in en


def test_stage_status_color_error_is_red_tone():
    assert stage_status_color("error", selected=False) == "#FF4D4D"