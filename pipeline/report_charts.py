"""Figuras SVG del reporte HTML, sin dependencias ni red."""
from __future__ import annotations

import math
from datetime import datetime, timezone
from html import escape
from typing import Any

#: Pareja validada para daltonismo; ``background`` es gris por ser el contexto.
COLORS = {"attack": "#c2410c", "benign": "#1d6fb8", "background": "#8b929b"}


def fmt(value: Any, decimals: int = 0) -> str:
    """Número en formato chileno; ``—`` si no hay dato."""
    if not isinstance(value, (int, float)) or isinstance(value, bool) or not math.isfinite(value):
        return "—"
    return f"{value:,.{decimals}f}".translate(str.maketrans(",.", ".,"))


def _svg(width: int, height: int, body: str, title: str) -> str:
    return (
        f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="{escape(title)}" '
        f'xmlns="http://www.w3.org/2000/svg">{body}</svg>'
    )


def _text(x: float, y: float, content: str, *, anchor: str = "start", cls: str = "") -> str:
    return f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="{anchor}" class="{cls}">{escape(content)}</text>'


def _bar(x: float, y: float, width: float, height: float, color: str, tip: str) -> str:
    return (
        f'<rect x="{x:.2f}" y="{y:.2f}" width="{max(width, 0):.2f}" height="{max(height, 0):.2f}" '
        f'fill="{color}"><title>{escape(tip)}</title></rect>'
    )


def _clock(ms: float) -> str:
    return datetime.fromtimestamp(ms / 1000.0, tz=timezone.utc).strftime("%H:%M:%S")


def timeline(data: dict[str, Any]) -> str:
    """Un panel por clase con escala propia; las ventanas de evento van sombreadas."""
    counts = data.get("counts") or {}
    labels = [name for name in COLORS if sum(counts.get(name, []))]
    if not labels:
        return ""
    width, left, right, panel, gap = 960, 62, 12, 78, 30
    bins = len(counts[labels[0]])
    span = data["bin_ms"] * bins
    start = data["start_ms"]
    plot = width - left - right
    height = len(labels) * (panel + gap) + 22

    def x_of(ms: float) -> float:
        return left + plot * min(max((ms - start) / span, 0.0), 1.0)

    body = ""
    for row, label in enumerate(labels):
        top = row * (panel + gap) + 18
        peak = max(counts[label]) or 1
        for number, event in enumerate(data.get("events") or [], start=1):
            x0, x1 = x_of(event["start_ms"]), x_of(event["end_ms"])
            body += (
                f'<rect x="{x0:.2f}" y="{top}" width="{max(x1 - x0, 2):.2f}" height="{panel}" class="window">'
                f"<title>{escape(f'E{number} · {event['action']} ({event['kind']})')}</title></rect>"
            )
            if row == 0:
                body += _text(x0, top - 5, f"E{number}", cls="tick")
        for index, value in enumerate(counts[label]):
            if not value:
                continue
            bar_h = max(panel * value / peak, 1.5)
            body += _bar(
                left + plot * index / bins + 1, top + panel - bar_h, plot / bins - 2, bar_h, COLORS[label],
                f"{_clock(start + index * data['bin_ms'])} UTC · {label}: {fmt(value)} flujos",
            )
        body += f'<line x1="{left}" x2="{width - right}" y1="{top + panel}" y2="{top + panel}" class="axis"/>'
        body += _text(left - 6, top + 10, fmt(peak), anchor="end", cls="tick")
        body += _text(left - 6, top + panel, "0", anchor="end", cls="tick")
        body += _text(left, top + panel + 14, label, cls="series")
    for fraction, anchor in ((0.25, "middle"), (0.5, "middle"), (0.75, "middle"), (1.0, "end")):
        body += _text(left + plot * fraction, height - 6, f"{_clock(start + span * fraction)} UTC",
                      anchor=anchor, cls="tick")
    return _svg(width, height, body, "Flujos iniciados por intervalo y clase")


def histogram(data: dict[str, Any], title: str) -> str:
    """Barras agrupadas: porcentaje de los flujos de cada clase por intervalo."""
    series = data.get("pct") or {}
    if not series:
        return ""
    width, height, left, bottom, top = 470, 210, 38, 26, 24
    plot_w, plot_h = width - left - 6, height - top - bottom
    bins = data["bins"]
    peak = max(max(values) for values in series.values()) or 1
    group = plot_w / len(bins)
    bar_w = (group - 8) / len(series)
    body = _text(0, 12, title, cls="series")
    for fraction in (0, 0.5, 1):
        y = top + plot_h * (1 - fraction)
        body += f'<line x1="{left}" x2="{width - 6}" y1="{y:.1f}" y2="{y:.1f}" class="grid"/>'
        body += _text(left - 5, y + 3, f"{fmt(peak * fraction)}%", anchor="end", cls="tick")
    for position, (label, values) in enumerate(series.items()):
        for index, value in enumerate(values):
            bar_h = plot_h * value / peak
            body += _bar(left + group * index + 4 + bar_w * position, top + plot_h - bar_h, bar_w - 1, bar_h,
                         COLORS[label], f"{label} · {bins[index]}: {fmt(value, 2)} %")
    for index, name in enumerate(bins):
        body += _text(left + group * (index + 0.5), height - 9, name, anchor="middle", cls="tick")
    return _svg(width, height, body, title)


def ranking(items: list[tuple[str, float]], title: str, *, decimals: int = 3) -> str:
    """Barras horizontales de una sola serie, de mayor a menor."""
    if not items:
        return ""
    width, left, row = 960, 340, 22
    peak = max(value for _, value in items) or 1
    body = ""
    for index, (name, value) in enumerate(items):
        y = index * row + 4
        length = (width - left - 70) * value / peak
        body += _text(left - 8, y + 12, name, anchor="end", cls="tick")
        body += _bar(left, y + 2, length, row - 8, "#3d4a5c", f"{name}: {fmt(value, decimals)}")
        body += _text(left + length + 6, y + 12, fmt(value, decimals), cls="tick")
    return _svg(width, len(items) * row + 8, body, title)


def legend() -> str:
    keys = "".join(f'<span><i style="background:{color}"></i>{label}</span>' for label, color in COLORS.items())
    return f'<div class="legend">{keys}</div>'
