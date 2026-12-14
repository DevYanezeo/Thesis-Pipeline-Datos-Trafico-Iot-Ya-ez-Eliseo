"""Breadcrumbs del chrome retro (como local-architecture topBar)."""
from __future__ import annotations

from enum import Enum


class ScreenPath(Enum):
    MENU = "Menú"
    RUN = "Menú ▸ Run"
    PREPROCESS = "Menú ▸ Preprocess"
    CONSOLE_RUN = "Menú ▸ Consola"
    CONSOLE_PREPROCESS = "Menú ▸ Consola"
