"""Buffer de logs, etapas y filtros para la consola TUI (sin dependencia de terminal)."""
from __future__ import annotations

import logging
import re
import time
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import IntEnum
from typing import Literal

CAPACITY = 10_000

STAGE_TAG_RE = re.compile(r"\[([a-zA-Z_]+)\]")

RUN_STAGES: tuple[str, ...] = ("ingest", "extract", "label", "persist", "pipeline")
PREPROCESS_STAGES: tuple[str, ...] = (
    "preprocess",
    "split",
    "validate",
    "benchmark",
    "qa",
    "pipeline",
)

StageStatus = Literal["pending", "running", "done", "error"]


class UiLogLevel(IntEnum):
    INFO = logging.INFO
    WARNING = logging.WARNING
    ERROR = logging.ERROR


@dataclass(frozen=True)
class LogLine:
    stage: str
    level: UiLogLevel
    text: str
    raw: str
    at: datetime


@dataclass
class LogFilter:
    stages_on: dict[str, bool] = field(default_factory=dict)
    solo_stage: str | None = None
    level_mode: int = 0
    query: str = ""

    def clone(self) -> LogFilter:
        return LogFilter(
            stages_on=dict(self.stages_on),
            solo_stage=self.solo_stage,
            level_mode=self.level_mode,
            query=self.query,
        )


def level_from_logging(levelno: int) -> UiLogLevel:
    if levelno >= logging.ERROR:
        return UiLogLevel.ERROR
    if levelno >= logging.WARNING:
        return UiLogLevel.WARNING
    return UiLogLevel.INFO


def parse_stage(message: str) -> str:
    match = STAGE_TAG_RE.search(message)
    if match:
        return match.group(1).lower()
    return "pipeline"


def cycle_level_filter(current: int) -> int:
    if current == 0:
        return 1
    if current == 1:
        return 2
    return 0


def level_filter_label(mode: int) -> str:
    if mode == 1:
        return "ERR"
    if mode == 2:
        return "ERR+WRN"
    return "ALL"


def default_stages_on(stages: Sequence[str]) -> dict[str, bool]:
    return {s: True for s in stages}


class LogBuffer:
    def __init__(self, capacity: int = CAPACITY) -> None:
        self._capacity = capacity
        self._lines: list[LogLine] = []
        self._paused = False
        self._pending: list[LogLine] = []

    def push(
        self,
        *,
        levelno: int,
        message: str,
        raw: str | None = None,
        at: datetime | None = None,
    ) -> bool:
        stage = parse_stage(message)
        text = message.strip()
        line = LogLine(
            stage=stage,
            level=level_from_logging(levelno),
            text=text,
            raw=raw or text,
            at=at or datetime.now(timezone.utc),
        )
        if self._paused:
            self._pending.append(line)
            return False
        return self._append(line)

    def _append(self, line: LogLine) -> bool:
        evicted = False
        if len(self._lines) >= self._capacity:
            self._lines = self._lines[1:]
            evicted = True
        self._lines.append(line)
        return evicted

    def pause(self) -> None:
        self._paused = True

    def resume(self) -> int:
        self._paused = False
        n = len(self._pending)
        for line in self._pending:
            self._append(line)
        self._pending.clear()
        return n

    @property
    def paused(self) -> bool:
        return self._paused

    @property
    def pending_count(self) -> int:
        return len(self._pending)

    @property
    def lines(self) -> list[LogLine]:
        return self._lines

    def clear(self) -> None:
        self._lines.clear()
        self._pending.clear()


def filtered_lines(lines: Iterable[LogLine], filt: LogFilter) -> list[LogLine]:
    query = filt.query.strip().lower()
    out: list[LogLine] = []
    for line in lines:
        if filt.solo_stage:
            if line.stage != filt.solo_stage:
                continue
        elif not filt.stages_on.get(line.stage, True):
            continue

        if filt.level_mode == 1 and line.level != UiLogLevel.ERROR:
            continue
        if filt.level_mode == 2 and line.level not in (UiLogLevel.ERROR, UiLogLevel.WARNING):
            continue

        if query:
            haystack = f"{line.stage} {line.text}".lower()
            if query not in haystack:
                continue
        out.append(line)
    return out


class StageTracker:
    """Estado de etapas inferido desde los prefijos [etapa] del logging existente."""

    def __init__(self, stage_order: Sequence[str]) -> None:
        self._order = tuple(stage_order)
        self._status: dict[str, StageStatus] = {s: "pending" for s in self._order}
        self._furthest_idx = 0
        self._t0 = time.monotonic()
        self._started: dict[str, float] = {}
        self._ended: dict[str, float] = {}
        if self._order:
            self._status[self._order[0]] = "running"
            self._started[self._order[0]] = self._t0

    @property
    def order(self) -> tuple[str, ...]:
        return self._order

    def status(self, stage: str) -> StageStatus:
        return self._status.get(stage, "pending")

    def statuses(self) -> dict[str, StageStatus]:
        return dict(self._status)

    def _resolve_stage(self, stage: str) -> str | None:
        # "pipeline" es la etiqueta por defecto de líneas sin ``[etapa]``: no son un
        # avance a la última etapa, sino continuación de la que está corriendo.
        # Si no, un log suelto marcaba Label/Persist como terminadas antes de tiempo.
        if stage != "pipeline":
            return stage if stage in self._status else None
        if not self._order:
            return None
        for name in self._order:
            if self._status.get(name) == "running":
                return name
        for name in self._order:
            if self._status.get(name) == "pending":
                return name
        return self._order[-1]

    def _stamp_start(self, stage: str) -> None:
        if stage not in self._started:
            self._started[stage] = time.monotonic()

    def _stamp_end(self, stage: str) -> None:
        if stage not in self._ended and stage in self._started:
            self._ended[stage] = time.monotonic()

    def elapsed_seconds(self, stage: str, *, now: float | None = None) -> float | None:
        if stage not in self._started:
            return None
        now = now if now is not None else time.monotonic()
        if stage in self._ended:
            return max(0.0, self._ended[stage] - self._started[stage])
        return max(0.0, now - self._started[stage])

    def total_elapsed(self, *, now: float | None = None) -> float:
        now = now if now is not None else time.monotonic()
        return max(0.0, now - self._t0)

    def observe(self, line: LogLine) -> None:
        stage = self._resolve_stage(line.stage)
        if stage is None:
            return
        if line.level == UiLogLevel.ERROR:
            self._status[stage] = "error"
            return
        idx = self._order.index(stage)
        # No retroceder el índice (p. ej. un [preprocess] final tras [validate]).
        idx = max(idx, self._furthest_idx)
        self._furthest_idx = idx
        self._status[stage] = "running"
        self._stamp_start(stage)
        for i in range(idx):
            prev = self._order[i]
            if self._status.get(prev) not in ("error",):
                if self._status.get(prev) == "running":
                    self._stamp_end(prev)
                self._status[prev] = "done"

    def mark_complete(self, *, error_stage: str | None = None) -> None:
        if error_stage and error_stage in self._status:
            err_idx = self._order.index(error_stage)
            for i, name in enumerate(self._order):
                if i < err_idx and self._status.get(name) != "error":
                    self._stamp_end(name)
                    self._status[name] = "done"
                elif i == err_idx:
                    self._stamp_end(name)
                    self._status[name] = "error"
                elif self._status.get(name) != "error":
                    self._stamp_end(name)
                    self._status[name] = "done"
            self._furthest_idx = max(self._furthest_idx, err_idx)
            return
        for stage in self._order:
            if self._status.get(stage) != "error":
                self._stamp_end(stage)
                self._status[stage] = "done"
        self._furthest_idx = len(self._order) - 1

    def finished_success(self) -> bool:
        return all(self._status.get(s) == "done" for s in self._order)