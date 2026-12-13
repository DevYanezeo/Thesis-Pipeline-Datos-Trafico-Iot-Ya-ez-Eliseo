"""Paleta retro CRT (fósforo verde + ámbar), inspirada en local-architecture retroterm."""
from __future__ import annotations

import textwrap

# True-color phosphor ramp (local-architecture ProfileTrueColor).
BG = "#001100"
SURFACE = "#002200"
FG = "#33FF33"
FG_MID = "#24B324"
FG_DIM = "#177317"
FG_FAINT = "#0C3D0C"
ACCENT = "#FFB000"
ACCENT_DIM = "#C77800"
ERROR = "#FF4D4D"
ROW_B = "#141A14"

BANNER_LINES = (
    "╔══════════════════════════════════════════╗",
    "║     PIPELINE  IoT  ·  downstream data    ║",
    "║   NFStream  →  etiquetas  →  Parquet       ║",
    "╚══════════════════════════════════════════╝",
)


def compact_banner_markup() -> str:
    """Una línea; evita scroll en menú."""
    return f"[bold {FG}]◢◤ Pipeline IoT[/]  [{FG_DIM}]NFStream → etiquetas → Parquet[/]"


def escape_rich(text: str) -> str:
    return text.replace("\\", "\\\\").replace("[", "\\[")


def banner_markup() -> str:
    """Banner de arranque con marco fósforo."""
    inner = "\n".join(
        f"[bold {FG}]{line}[/bold {FG}]" for line in BANNER_LINES
    )
    return inner


def apply_scanlines(lines: list[str]) -> list[str]:
    """Alterna fondo BG / Surface por fila (scanlines CRT)."""
    out: list[str] = []
    for i, line in enumerate(lines):
        bg = BG if i % 2 == 0 else SURFACE
        out.append(f"[on {bg}]{line}[/]")
    return out


APP_NAME = "pipeline-iot"


def section_title(title: str, *, width: int = 72) -> str:
    """──┤ TITLE ├──── (local-architecture menu.section)."""
    left = f"──┤ [bold {FG}]{escape_rich(title)}[/bold {FG}] ├"
    pad = max(width - len(title) - 8, 1)
    return f"[{FG_DIM}]{left}{'─' * pad}[/]"


def menu_row(
    index: int,
    title: str,
    *,
    selected: bool,
    desc: str = "",
    show_desc: bool = False,
    width: int = 0,
) -> str:
    """Fila de menú con cursor ▸ y título ámbar si está seleccionada."""
    cursor = f"[bold {ACCENT}]▸ [/bold {ACCENT}]" if selected else "  "
    num = f"[{FG_DIM}]{index}  [/]"
    title_style = f"[bold {ACCENT}]{escape_rich(title)}[/]" if selected else f"[bold {FG}]{escape_rich(title)}[/]"
    row = f"{cursor}{num}{title_style}"
    if selected:
        row = f"[on {FG_FAINT}]{row}[/on {FG_FAINT}]"
    if desc and (selected or show_desc):
        tone = FG_MID if selected else FG_DIM
        indent = " " * 7
        wrap_w = max(width - len(indent) - 2, 30) if width else 90
        body = "\n".join(
            f"[{tone}]{indent}{escape_rich(line)}[/]"
            for line in textwrap.wrap(desc, width=wrap_w)
        )
        return f"{row}\n{body}\n"
    return row


def toggle_row(label: str, *, checked: bool, selected: bool) -> str:
    mark = "[●]" if checked else "[ ]"
    cursor = f"[bold {ACCENT}]▸ [/bold {ACCENT}]" if selected else "  "
    title_style = f"[bold {ACCENT}]{escape_rich(label)}[/]" if selected else f"[{FG_MID}]{escape_rich(label)}[/]"
    box = f"[{FG}]{mark}[/] "
    row = f"{cursor}{box}{title_style}"
    if selected:
        row = f"[on {FG_FAINT}]{row}[/on {FG_FAINT}]"
    return row


def choice_row(label: str, *, picked: bool, selected: bool) -> str:
    mark = "[●]" if picked else "[ ]"
    cursor = f"[bold {ACCENT}]▸ [/bold {ACCENT}]" if selected else "  "
    tier = ACCENT if picked else FG_MID
    title_style = f"[bold {tier}]{escape_rich(label)}[/]" if selected or picked else f"[{FG_MID}]{escape_rich(label)}[/]"
    row = f"{cursor}[{FG}]{mark}[/] {title_style}"
    if selected:
        row = f"[on {FG_FAINT}]{row}[/on {FG_FAINT}]"
    return row


def locale_strip(locale: str) -> str:
    """Indicador ES/EN en la barra (activo en ámbar)."""
    loc = "en" if locale == "en" else "es"
    # La barra tiene fondo FG_DIM: el inactivo va en BG (oscuro) para que se lea.
    es = f"[bold {ACCENT}]ES[/]" if loc == "es" else f"[{BG}]ES[/]"
    en = f"[bold {ACCENT}]EN[/]" if loc == "en" else f"[{BG}]EN[/]"
    return f"{es}[{BG}]·[/]{en}"


_LANG_W = 5  # "ES·EN"


def top_bar_layout(crumb: str, right_hint: str, width: int) -> tuple[int, int]:
    """(espacios de relleno, columna donde empieza ES·EN) con idioma+acción a la derecha."""
    left = len(f" ◢◤ {APP_NAME}  ▸ {crumb}")
    right = _LANG_W + 3 + len(right_hint) + 1
    pad = max(width - left - right, 2) if width else 2
    return pad, left + pad


def top_bar_markup(crumb: str, right_hint: str, *, locale: str = "es", width: int = 0) -> str:
    """Barra superior: marca y ruta a la izquierda; idioma y acción a la derecha."""
    line = escape_rich(f" ◢◤ {APP_NAME}  ▸ {crumb}")
    lang = locale_strip(locale)
    right = escape_rich(right_hint)
    pad, _ = top_bar_layout(crumb, right_hint, width)
    return f"[on {FG_DIM}]{line}{' ' * pad}{lang}   {right} [/]"


def submit_action_row(title: str, *, hint: str, selected: bool, width: int = 52) -> str:
    """Fila de acción principal al pie del formulario."""
    head = section_title(title, width=width)
    cursor = f"[bold {ACCENT}]▸ [/bold {ACCENT}]" if selected else "  "
    key = f"[bold {FG}]⏎[/]"
    body = (
        f"{cursor}{key}  [bold {ACCENT}]{escape_rich(title)}[/]"
        f"  [{FG_DIM}]{escape_rich(hint)}[/]"
    )
    if selected:
        body = f"[on {FG_FAINT}]{body}[/on {FG_FAINT}]"
    return f"{head}\n{body}"


def footer_markup(hint_line: str, *, width: int = 78) -> str:
    rule = f"[{FG_FAINT}]{'─' * max(width, 20)}[/]"
    return f"{rule}\n [{FG_DIM}]{escape_rich(hint_line)}[/]"


def stage_status_color(status: str, *, selected: bool) -> str:
    if selected:
        return ACCENT
    return {
        "pending": FG_FAINT,
        "running": FG,
        "done": FG_MID,
        "error": ERROR,
    }.get(status, FG_MID)