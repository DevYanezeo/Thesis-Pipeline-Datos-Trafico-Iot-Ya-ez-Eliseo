"""Vista tipo Jenkins: pipeline de etapas y progreso (solo presentación)."""
from __future__ import annotations

import time
from collections import Counter
from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING

from pipeline.ui.i18n import t
from pipeline.ui.logs import LogLine, StageStatus

if TYPE_CHECKING:
    from pipeline.ui.logs import StageTracker
from pipeline.ui.theme import (
    ACCENT,
    ERROR,
    FG,
    FG_DIM,
    FG_FAINT,
    FG_MID,
    escape_rich,
    stage_status_color,
)

_SPINNER = "⠋⠙⠹⠸"


def count_lines_by_stage(lines: Sequence[LogLine]) -> Counter[str]:
    return Counter(line.stage for line in lines)


def completed_stages(statuses: Mapping[str, StageStatus], order: Sequence[str]) -> int:
    """Etapas ya terminadas (dato real: no se estima avance dentro de una etapa)."""
    return sum(1 for name in order if statuses.get(name) == "done")


def _box_label(name: str, width: int) -> str:
    label = name.capitalize()[: max(width - 2, 3)]
    return label.center(max(width, len(label) + 2))


def render_stage_box(
    name: str,
    status: StageStatus,
    *,
    selected: bool,
    log_count: int,
    spinner_frame: int,
    width: int = 14,
) -> str:
    label = _box_label(name, width)
    inner = f"{label}"
    if status == "running":
        spin = _SPINNER[spinner_frame % len(_SPINNER)]
        inner = f"{spin} {name.capitalize()[: width - 4]}"
    if log_count and status != "pending":
        inner = f"{inner} ({log_count})"

    color = stage_status_color(status, selected=selected)
    icon = {"pending": "○", "running": "▶", "done": "✓", "error": "✗"}[status]
    bold = status == "running" or selected
    if bold:
        return f"[bold {color}]{icon} {inner}[/bold {color}]"
    return f"[{color}]{icon} {inner}[/]"


def format_duration(seconds: float | None) -> str:
    if seconds is None:
        return "  —  "
    if seconds < 1.0:
        return f"{seconds * 1000:.0f}ms"
    if seconds < 60.0:
        return f"{seconds:.1f}s"
    minutes, secs = divmod(int(seconds), 60)
    if minutes < 60:
        return f"{minutes}m{secs:02d}s"
    hours, minutes = divmod(minutes, 60)
    return f"{hours}h{minutes:02d}m"


def _square_border_color(status: StageStatus, *, selected: bool) -> str:
    if selected:
        return ACCENT
    if status == "running":
        return FG
    if status == "done":
        return FG_MID
    if status == "error":
        return ERROR
    return FG_FAINT


def render_stage_square(
    name: str,
    status: StageStatus,
    *,
    selected: bool,
    elapsed: float | None,
    inner_w: int,
    spinner_frame: int = 0,
    locale: str = "es",
) -> list[str]:
    """Cuadrado ASCII (5 líneas) con nombre, estado real y tiempo transcurrido.

    No muestra porcentaje: NFStream no informa progreso, y estimarlo por tiempo
    daría al usuario una cifra que parece medida y no lo es.
    """
    inner_w = max(8, inner_w)
    label = name.capitalize()[:inner_w].center(inner_w)
    state_text = t(locale, f"stage_state_{status}")
    if status == "running":
        state_text = f"{_SPINNER[spinner_frame % len(_SPINNER)]} {state_text}"
    pct_line = state_text.center(inner_w)[:inner_w]
    time_line = format_duration(elapsed).center(inner_w)[:inner_w]
    bar = "─" * inner_w
    color = _square_border_color(status, selected=selected)
    wrap = lambda text: f"[{color}]{text}[/{color}]"
    return [
        wrap(f"┌{bar}┐"),
        wrap(f"│{label}│"),
        wrap(f"│{pct_line}│"),
        wrap(f"│{time_line}│"),
        wrap(f"└{bar}┘"),
    ]


def render_pipeline_stage_grid(
    tracker: StageTracker,
    order: Sequence[str],
    statuses: Mapping[str, StageStatus],
    counts: Mapping[str, int],
    *,
    selected: str,
    spinner_frame: int,
    width: int,
    total_elapsed: float,
    locale: str = "es",
) -> str:
    """Cuadrados por etapa en fila, con estado y tiempo; cabecera con etapa N de M."""
    if not order:
        return ""
    now = time.monotonic()
    n = len(order)
    gap = 2
    inner_w = max(8, min(14, (width - gap * (n - 1)) // max(n, 1)))
    squares = [
        render_stage_square(
            name,
            statuses.get(name, "pending"),
            selected=(name == selected),
            elapsed=tracker.elapsed_seconds(name, now=now),
            inner_w=inner_w,
            spinner_frame=spinner_frame,
            locale=locale,
        )
        for name in order
    ]
    header = (
        f"[{FG_DIM}]{t(locale, 'stage_header', done=completed_stages(statuses, order), total=n)} · "
        f"{format_duration(total_elapsed)} · "
        f"{t(locale, 'stage_logs', n=sum(counts.values()))}[/]"
    )
    rows: list[str] = [header]
    for line_idx in range(5):
        chunk = f"[{FG_FAINT}]  [/]".join(sq[line_idx] for sq in squares)
        rows.append(chunk)
    return "\n".join(rows)


def render_pipeline_rail(
    order: Sequence[str],
    statuses: Mapping[str, StageStatus],
    counts: Mapping[str, int],
    *,
    selected: str,
    spinner_frame: int,
    width: int,
) -> str:
    """Fila horizontal estilo Jenkins (compat. tests)."""
    if not order:
        return ""
    boxes: list[str] = []
    for name in order:
        boxes.append(
            render_stage_box(
                name,
                statuses.get(name, "pending"),
                selected=(name == selected),
                log_count=counts.get(name, 0),
                spinner_frame=spinner_frame,
                width=min(14, max(10, width // max(len(order), 1) - 4)),
            )
        )
    sep = f"[{FG_FAINT}]──►[/]"
    return f" {sep} ".join(boxes)


def render_stage_detail(
    stage: str,
    status: StageStatus,
    counts: Mapping[str, int],
    last_line: str | None,
) -> str:
    n = counts.get(stage, 0)
    st = {"pending": "en cola", "running": "en ejecución", "done": "completada", "error": "falló"}[status]
    if last_line:
        safe = escape_rich(last_line[:80] + ("…" if len(last_line) > 80 else ""))
        tail = f' · último: "{safe}"'
    else:
        tail = ""
    return (
        f"Etapa seleccionada: [bold {ACCENT}]{stage}[/bold {ACCENT}] ({st}) · {n} líneas de log{tail}"
    )


def last_line_for_stage(lines: Sequence[LogLine], stage: str) -> str | None:
    for line in reversed(lines):
        if line.stage == stage:
            return line.raw
    return None