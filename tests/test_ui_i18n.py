"""Traducciones de la TUI."""
from __future__ import annotations

from pipeline.ui.i18n import CATALOG, t


def test_es_and_en_share_keys():
    es_keys = set(CATALOG["es"])
    en_keys = set(CATALOG["en"])
    assert es_keys == en_keys


def test_t_returns_translations():
    assert "pipeline" in t("es", "home_footer").lower() or "python" in t("es", "home_footer")
    assert t("en", "run_pcap_tip").startswith(".pcap")


def test_t_format_defaults():
    text = t("en", "run_idle_label", default=120)
    assert "120" in text