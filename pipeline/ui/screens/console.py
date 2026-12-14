"""Consola en vivo: etapas, logs filtrables y ejecución en segundo plano."""
from __future__ import annotations

import shutil
import subprocess
import webbrowser
from pathlib import Path
from typing import Any, Literal

from textual import on, work
from textual.app import ComposeResult
from textual.containers import Vertical
from textual.message import Message
from textual.screen import ModalScreen, Screen
from textual.widgets import Input, RichLog, Static

from pipeline.report_html import REPORT_NAME
from pipeline.ui.logs import (
    PREPROCESS_STAGES,
    RUN_STAGES,
    LogBuffer,
    LogFilter,
    StageTracker,
    UiLogLevel,
    cycle_level_filter,
    default_stages_on,
    filtered_lines,
    level_filter_label,
)
from pipeline.ui.i18n import t
from pipeline.ui.runner import list_output_artifacts, run_full_pipeline, run_preprocess
from pipeline.ui.screens.retro_screen_mixin import RetroScreenMixin, _app_locale, install_locale_bindings
from pipeline.ui.widgets.retro_chrome import RetroFooter, TopBar
from pipeline.ui.screens.screen_paths import ScreenPath
from pipeline.ui.theme import ACCENT, ERROR, FG_MID, apply_scanlines, escape_rich, section_title
from pipeline.ui.stage_view import (
    count_lines_by_stage,
    last_line_for_stage,
    render_pipeline_stage_grid,
    render_stage_detail,
)

Mode = Literal["run", "preprocess"]


class RunFinished(Message):
    def __init__(self, exit_code: int) -> None:
        self.exit_code = exit_code
        super().__init__()


class HelpOverlay(ModalScreen):
    DEFAULT_CSS = """
    HelpOverlay {
        align: center middle;
    }
    """

    BINDINGS = [("escape", "dismiss", "Cerrar"), ("question_mark", "dismiss", "Cerrar")]

    def compose(self) -> ComposeResult:
        loc = _app_locale(self)
        yield Static(
            "\n".join(
                [
                    f"[bold {ACCENT}]{t(loc, 'help_stages')}[/bold {ACCENT}]",
                    t(loc, "help_stages_body"),
                    "",
                    f"[bold {ACCENT}]{t(loc, 'help_logs')}[/bold {ACCENT}]",
                    t(loc, "help_logs_body"),
                    "",
                    t(loc, "help_misc_body"),
                    "",
                    f"[bold {ACCENT}]{t(loc, 'help_pipeline')}[/bold {ACCENT}]",
                    t(loc, "help_pipeline_body"),
                ]
            ),
            id="help_overlay",
            markup=True,
        )

    def action_dismiss(self) -> None:
        self.dismiss()


class ConsoleScreen(RetroScreenMixin, Screen):
    _screen_path = ScreenPath.CONSOLE_RUN
    _footer_key = "console"
    _top_right = "esc menú"

    BINDINGS = install_locale_bindings(
        [
        ("question_mark", "help", "Ayuda"),
        ("q", "go_home", "Menú"),
        ("l", "cycle_level", "Nivel"),
        ("slash", "search", "Buscar"),
        ("up", "stage_up", "Etapa arriba"),
        ("down", "stage_down", "Etapa abajo"),
        ("space", "toggle_stage", "Etapa on/off"),
        ("a", "toggle_all_stages", "Todas/ninguna"),
        ("enter", "solo_stage", "Solo etapa"),
        ("pageup", "scroll_up", "Subir"),
        ("pagedown", "scroll_down", "Bajar"),
        ("end", "scroll_live", "LIVE"),
        ("escape", "escape_key", "Esc"),
        ("o", "dump_logs", "Exportar log"),
        ("r", "open_report", "Reporte"),
        ("c", "toggle_copy_mode", "Copiar"),
        ]
    )

    def __init__(
        self,
        *,
        mode: Mode,
        verbose: bool,
        run_opts: dict[str, Any],
        output_dir: Path,
    ) -> None:
        super().__init__()
        self.mode = mode
        self.verbose = verbose
        self.run_opts = run_opts
        self.output_dir = output_dir
        self.buffer = LogBuffer()
        stage_order = {
            "run": RUN_STAGES,
            "preprocess": PREPROCESS_STAGES,
        }[mode]
        self.stage_tracker = StageTracker(stage_order)
        self.log_filter = LogFilter(stages_on=default_stages_on(stage_order))
        self.stage_names = list(stage_order)
        self.selected_stage = 0
        self.log_scroll = 0
        self.searching = False
        self.running = True
        self.exit_code: int | None = None
        self._last_rendered = -1
        self._spinner_frame = 0
        self._follow_running = True
        self.copy_mode = False
        self._copy_dirty = False
        paths = {
            "run": ScreenPath.CONSOLE_RUN,
            "preprocess": ScreenPath.CONSOLE_PREPROCESS,
        }
        self._screen_path = paths.get(mode, ScreenPath.CONSOLE_RUN)

    def refresh_form_texts(self) -> None:
        loc = _app_locale(self)
        self.query_one("#jenkins_title", Static).update(section_title(t(loc, "section_pipeline"), width=max(self.size.width - 4, 40)))
        self.query_one("#logs_title", Static).update(section_title(t(loc, "section_logs"), width=max(self.size.width - 4, 40)))
        self.query_one("#search_input", Input).placeholder = t(loc, "search_placeholder")
        from pipeline.ui.widgets.retro_chrome import top_action_hint

        self._top_right = top_action_hint(loc, kind="back")

    def compose(self) -> ComposeResult:
        yield from self.compose_chrome()
        with Vertical(id="jenkins_panel"):
            yield Static("", id="jenkins_title", markup=True)
            yield Static("", id="pipeline_rail")
            yield Static("", id="stage_detail", markup=True)
        yield Static("", id="logs_title", markup=True)
        yield RichLog(id="log_view", highlight=False, markup=True, auto_scroll=False)
        yield Input(placeholder="buscar…", id="search_input")
        yield Static("", id="status_bar")

    def on_mount(self) -> None:
        self.apply_locale()
        self.query_one("#search_input", Input).display = False
        loc = _app_locale(self)
        self.query_one("#log_view", RichLog).write(t(loc, "console_starting"))
        self._refresh_stages()
        self._refresh_status()
        self._run_job()
        self.set_interval(0.15, self._tick)
        self.set_interval(0.12, self._spin_tick)

    @work(thread=True, exclusive=True)
    def _run_job(self) -> None:
        if self.mode == "run":
            code = run_full_pipeline(self.buffer, verbose=self.verbose, **self.run_opts)
        else:
            code = run_preprocess(self.buffer, verbose=self.verbose, **self.run_opts)
        self.app.call_from_thread(self._post_finished, code)

    def _post_finished(self, code: int) -> None:
        # Drenar líneas pendientes antes de cerrar, o _tick las observaría después
        # y dejaría la última etapa en "running".
        for line in self.buffer.lines[self._last_rendered :]:
            self.stage_tracker.observe(line)
        self._last_rendered = len(self.buffer.lines)
        self.running = False
        self.exit_code = code
        if code != 0:
            err_stage = None
            for line in reversed(self.buffer.lines):
                if line.level == UiLogLevel.ERROR:
                    err_stage = line.stage
                    break
            self.stage_tracker.mark_complete(error_stage=err_stage)
        else:
            self.stage_tracker.mark_complete()
        self.post_message(RunFinished(code))

    @on(RunFinished)
    def _on_run_finished(self, _event: RunFinished) -> None:
        self._refresh_all()

    def _spin_tick(self) -> None:
        if self.copy_mode or not self.running:
            return
        self._spinner_frame += 1
        self._refresh_stages()

    def _tick(self) -> None:
        if self.copy_mode:
            if len(self.buffer.lines) != self._last_rendered:
                self._copy_dirty = True
            return
        if not self.running and self._last_rendered == len(self.buffer.lines):
            return
        grew = False
        for line in self.buffer.lines[self._last_rendered :]:
            self.stage_tracker.observe(line)
            grew = True
        self._last_rendered = len(self.buffer.lines)
        if grew and self._follow_running:
            self._select_running_stage()
        self._refresh_all()

    def _select_running_stage(self) -> None:
        statuses = self.stage_tracker.statuses()
        for i, name in enumerate(self.stage_names):
            if statuses.get(name) == "running":
                self.selected_stage = i
                return

    def _visible_lines(self) -> list:
        return filtered_lines(self.buffer.lines, self.log_filter)

    def _refresh_all(self) -> None:
        if self.copy_mode:
            return
        self._refresh_stages()
        self._refresh_log()
        self._refresh_status()

    def _driver_mouse_off(self) -> None:
        driver = getattr(self.app, "_driver", None)
        if driver is not None and hasattr(driver, "_disable_mouse_support"):
            driver._disable_mouse_support()

    def _driver_mouse_on(self) -> None:
        driver = getattr(self.app, "_driver", None)
        if driver is not None and hasattr(driver, "_enable_mouse_support"):
            driver._enable_mouse_support()

    def _apply_copy_chrome(self) -> None:
        loc = _app_locale(self)
        bar = self.query_one("#top_bar", TopBar)
        bar.set_path(t(loc, "console_copy_mode_bar"), right="c · esc", locale=loc)
        self.query_one("#retro_footer", RetroFooter).set_hint(t(loc, "footer_copy_mode"))

    def action_toggle_copy_mode(self) -> None:
        if self.searching:
            return
        if self.copy_mode:
            self._exit_copy_mode()
        else:
            self._enter_copy_mode()

    def _enter_copy_mode(self) -> None:
        self.copy_mode = True
        self._copy_dirty = False
        self._driver_mouse_off()
        self._apply_copy_chrome()
        loc = _app_locale(self)
        self.notify(t(loc, "console_copy_hint"), timeout=3)

    def _exit_copy_mode(self) -> None:
        self.copy_mode = False
        self._driver_mouse_on()
        self.apply_locale()
        if self._copy_dirty or self.running:
            for line in self.buffer.lines[self._last_rendered :]:
                self.stage_tracker.observe(line)
            self._last_rendered = len(self.buffer.lines)
        self._copy_dirty = False
        self._refresh_all()

    def _refresh_stages(self) -> None:
        statuses = self.stage_tracker.statuses()
        counts = count_lines_by_stage(self.buffer.lines)
        selected = self.stage_names[self.selected_stage]
        rail_w = max(self.size.width - 4, 40) if self.size.width else 80
        rail = render_pipeline_stage_grid(
            self.stage_tracker,
            self.stage_names,
            statuses,
            counts,
            selected=selected,
            spinner_frame=self._spinner_frame,
            width=rail_w,
            total_elapsed=self.stage_tracker.total_elapsed(),
            locale=_app_locale(self),
        )
        self.query_one("#pipeline_rail", Static).update(rail)
        last = last_line_for_stage(self.buffer.lines, selected)
        detail = render_stage_detail(selected, statuses.get(selected, "pending"), counts, last)
        if self.log_filter.solo_stage:
            detail += f" · [bold {ACCENT}]SOLO logs: {self.log_filter.solo_stage}[/bold {ACCENT}]"
        self.query_one("#stage_detail", Static).update(detail)

    def _refresh_log(self) -> None:
        visible = self._visible_lines()
        log = self.query_one("#log_view", RichLog)
        log.clear()
        if self.log_scroll == 0:
            window = visible
        else:
            rows = max(len(visible) - self.log_scroll, 0)
            start = max(0, len(visible) - rows - 200)
            window = visible[start:]
        styled: list[str] = []
        for line in window:
            safe = escape_rich(line.raw)
            if line.level == UiLogLevel.ERROR:
                styled.append(f"[bold {ERROR}]{safe}[/bold {ERROR}]")
            elif line.level == UiLogLevel.WARNING:
                styled.append(f"[bold {ACCENT}]{safe}[/bold {ACCENT}]")
            else:
                styled.append(f"[{FG_MID}]{safe}[/]")
        for row in apply_scanlines(styled):
            log.write(row)
        if not self.buffer.paused and self.log_scroll == 0:
            log.scroll_end(animate=False)

    def _refresh_status(self) -> None:
        visible = len(self._visible_lines())
        loc = _app_locale(self)
        live = (
            "● LIVE"
            if self.log_scroll == 0 and not self.buffer.paused
            else t(loc, "status_history", n=self.log_scroll)
        )
        level = level_filter_label(self.log_filter.level_mode)
        query = f" · «{self.log_filter.query}»" if self.log_filter.query else ""
        run_state = (
            t(loc, "status_running") if self.running else t(loc, "status_finished", code=self.exit_code)
        )
        artifacts = ""
        if not self.running and self.exit_code == 0:
            names = list_output_artifacts(self.output_dir)
            if names:
                artifacts = " · " + ", ".join(names[:8])
                if len(names) > 8:
                    artifacts += f" (+{len(names) - 8})"
        self.query_one("#status_bar", Static).update(
            f"{run_state} · {t(loc, 'status_lines', n=visible)} · "
            f"{t(loc, 'status_level', level=level)}{query} · {live}{artifacts}"
        )

    def action_help(self) -> None:
        self.app.push_screen(HelpOverlay())

    def action_dump_logs(self) -> None:
        loc = _app_locale(self)
        lines = self.buffer.lines
        if not lines:
            self.notify(t(loc, "console_export_empty"), severity="warning")
            return
        self.output_dir.mkdir(parents=True, exist_ok=True)
        path = self.output_dir / "tui-console.log"
        body = "\n".join(line.raw for line in lines)
        path.write_text(body + "\n", encoding="utf-8")
        visible = self.output_dir / "tui-console-visible.log"
        vis = self._visible_lines()
        visible.write_text("\n".join(line.raw for line in vis) + "\n", encoding="utf-8")
        self.notify(t(loc, "console_export_ok", path=str(path)), timeout=4)

    def action_open_report(self) -> None:
        loc = _app_locale(self)
        if self.running:
            self.notify(t(loc, "console_run_in_progress"), severity="warning")
            return
        path = self.output_dir / REPORT_NAME
        if not path.is_file():
            self.notify(t(loc, "console_report_missing"), severity="warning")
            return
        uri = path.resolve().as_uri()
        opener = shutil.which("xdg-open")
        if opener:
            # Sin salida: los mensajes del navegador romperían la pantalla de la TUI.
            subprocess.Popen([opener, uri], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        else:
            webbrowser.open(uri)
        self.notify(t(loc, "console_report_opened", path=str(path)), timeout=6)

    def action_go_home(self) -> None:
        loc = _app_locale(self)
        if self.running:
            self.notify(t(loc, "console_run_in_progress"), severity="warning")
            return
        from pipeline.ui.screens.home import HomeScreen

        while len(self.app.screen_stack) > 1 and not isinstance(self.app.screen, HomeScreen):
            self.app.pop_screen()

    def action_escape_key(self) -> None:
        if self.copy_mode:
            self._exit_copy_mode()
            return
        if self.searching:
            self.log_filter.query = ""
            self.searching = False
            inp = self.query_one("#search_input", Input)
            inp.value = ""
            inp.display = False
            self._refresh_all()
            return
        loc = _app_locale(self)
        if self.running:
            self.notify(t(loc, "console_run_in_progress"), severity="warning")
            return
        if len(self.app.screen_stack) > 1:
            self.app.pop_screen()

    def action_cycle_level(self) -> None:
        if self.searching:
            return
        self.log_filter.level_mode = cycle_level_filter(self.log_filter.level_mode)
        self._refresh_all()

    def action_search(self) -> None:
        inp = self.query_one("#search_input", Input)
        inp.display = True
        self.searching = True
        inp.focus()

    def on_input_submitted(self, event: Input.Submitted) -> None:
        if event.input.id != "search_input":
            return
        self.log_filter.query = event.value.strip()
        self.searching = False
        event.input.display = False
        self._refresh_all()

    def on_key(self, event) -> None:
        if self.copy_mode:
            if event.key in ("c", "question_mark"):
                return
            if event.key == "escape":
                self._exit_copy_mode()
                event.prevent_default()
                event.stop()
                return
            event.prevent_default()
            event.stop()
            return
        if self.searching and event.key == "escape":
            self.log_filter.query = ""
            self.searching = False
            inp = self.query_one("#search_input", Input)
            inp.value = ""
            inp.display = False
            self._refresh_all()
            event.prevent_default()
            event.stop()

    def action_stage_up(self) -> None:
        if self.selected_stage > 0:
            self._follow_running = False
            self.selected_stage -= 1
            self._refresh_stages()

    def action_stage_down(self) -> None:
        if self.selected_stage < len(self.stage_names) - 1:
            self._follow_running = False
            self.selected_stage += 1
            self._refresh_stages()

    def action_toggle_stage(self) -> None:
        name = self.stage_names[self.selected_stage]
        cur = self.log_filter.stages_on.get(name, True)
        self.log_filter.stages_on[name] = not cur
        self._refresh_all()

    def action_toggle_all_stages(self) -> None:
        any_off = any(not v for v in self.log_filter.stages_on.values())
        for name in self.stage_names:
            self.log_filter.stages_on[name] = any_off
        self._refresh_all()

    def action_solo_stage(self) -> None:
        name = self.stage_names[self.selected_stage]
        if self.log_filter.solo_stage == name:
            self.log_filter.solo_stage = None
        else:
            self.log_filter.solo_stage = name
        self._refresh_all()

    def action_scroll_up(self) -> None:
        self.buffer.pause()
        self.log_scroll += 5
        self._refresh_all()

    def action_scroll_down(self) -> None:
        self.log_scroll = max(0, self.log_scroll - 5)
        if self.log_scroll == 0:
            self.buffer.resume()
        self._refresh_all()

    def action_scroll_live(self) -> None:
        self.log_scroll = 0
        self.buffer.resume()
        self._refresh_all()