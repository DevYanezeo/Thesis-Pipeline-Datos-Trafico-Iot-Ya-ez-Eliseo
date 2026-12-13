"""Claves i18n que deben existir para no romper formularios/consola."""
from __future__ import annotations

from pipeline.ui.i18n import CATALOG, t

_REQUIRED = (
    "footer_home",
    "footer_form_run",
    "footer_form_preprocess",
    "footer_console",
    "home_run",
    "home_preprocess",
    "home_lang",
    "help_stages_body",
    "status_running",
    "status_finished",
    "search_placeholder",
    "home_lang_desc",
    "submit",
    "submit_bar_action",
    "submit_bar_preprocess",
    "submit_bar_hint",
    "console_copy_hint",
    "console_export_ok",
    "top_quit",
    "top_back",
)


def test_required_keys_in_both_locales():
    for key in _REQUIRED:
        for loc in ("es", "en"):
            assert key in CATALOG[loc], f"missing {key} in {loc}"
            assert t(loc, key).strip()