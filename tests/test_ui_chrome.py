"""Footer y hints de chrome (sin App Textual)."""
from __future__ import annotations

from pipeline.ui.widgets.retro_chrome import footer_hint_for, top_action_hint


def test_footer_hint_all_screen_keys_non_empty():
    keys = ("home", "form_run", "form_preprocess", "console", "unknown")
    for loc in ("es", "en"):
        for key in keys:
            hint = footer_hint_for(key, loc)
            assert hint.strip()
            assert hint != key


def test_top_action_hint_kinds():
    for kind in ("quit", "back"):
        assert top_action_hint("es", kind=kind).strip()
        assert top_action_hint("en", kind=kind).strip()