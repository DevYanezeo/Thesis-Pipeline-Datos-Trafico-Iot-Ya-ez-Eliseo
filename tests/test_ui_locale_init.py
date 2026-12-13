"""Idioma inicial de la TUI (CLI, env, app)."""
from __future__ import annotations

from pipeline.ui.i18n import resolve_initial_locale


def test_resolve_initial_locale_cli_wins():
    assert resolve_initial_locale(cli="en") == "en"
    assert resolve_initial_locale(cli="es") == "es"


def test_resolve_initial_locale_from_env(monkeypatch):
    monkeypatch.delenv("PIPELINE_UI_LANG", raising=False)
    monkeypatch.setenv("PIPELINE_UI_LANG", "en")
    assert resolve_initial_locale(cli=None) == "en"
    monkeypatch.setenv("PIPELINE_UI_LANG", "english")
    assert resolve_initial_locale(cli=None) == "en"


def test_resolve_initial_locale_cli_over_env(monkeypatch):
    monkeypatch.setenv("PIPELINE_UI_LANG", "en")
    assert resolve_initial_locale(cli="es") == "es"


def test_resolve_initial_locale_default_es(monkeypatch):
    monkeypatch.delenv("PIPELINE_UI_LANG", raising=False)
    assert resolve_initial_locale(cli=None) == "es"