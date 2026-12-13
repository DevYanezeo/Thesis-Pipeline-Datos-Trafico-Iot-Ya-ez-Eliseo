"""Helpers de formulario (markup y recorte de tips) sin montar Textual."""
from __future__ import annotations

from pipeline.ui.widgets.form_fields import field_caption_markup, short_tip


def test_short_tip_unchanged_when_short():
    text = "Ruta al PCAP de entrada."
    assert short_tip(text) == text


def test_short_tip_truncates_long_text():
    text = " ".join(["word"] * 40)
    out = short_tip(text, max_len=32)
    assert len(out) <= 32
    assert out.endswith("…")


def test_field_caption_escapes_brackets():
    tip = "Usa rutas con [corchetes] literales."
    markup = field_caption_markup("PCAP", tip)
    assert "\\[" in markup
    assert "PCAP" in markup