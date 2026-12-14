"""Validación de horizontes para la TUI (misma regla que el CLI)."""
from __future__ import annotations

from pipeline.cli import _parse_horizons, _validate_horizons


def horizons_field_error(text: str, *, include_full: bool) -> str | None:
    """Devuelve mensaje de error o None si el campo es válido (vacío permitido)."""
    raw = text.strip()
    if not raw:
        try:
            _parse_horizons(None, None, include_full=include_full)
        except ValueError as exc:
            return str(exc)
        return None
    try:
        _parse_horizons(None, raw, include_full=include_full)
    except ValueError as exc:
        return str(exc)
    return None