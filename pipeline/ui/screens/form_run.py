"""Formulario para `pipeline run`."""
from __future__ import annotations

from pathlib import Path

from textual import on
from textual.app import ComposeResult
from textual.containers import VerticalScroll
from textual.screen import Screen
from textual.widgets import Input, Label, Static

from pipeline.extract import (
    DEFAULT_ACTIVE_TIMEOUT,
    DEFAULT_IDLE_TIMEOUT,
    DEFAULT_N_DISSECTIONS,
)
from pipeline.nfstream_columns import nfstream_flow_columns
from pipeline.ui.horizon_parse import horizons_field_error
from pipeline.ui.i18n import t
from pipeline.ui.manifest_form import RunFormState, parse_run_manifest, preview_pcap_chunks
from pipeline.ui.screens.form_stat_columns import StatColumnsScreen
from pipeline.ui.screens.retro_screen_mixin import RetroScreenMixin, _app_locale, install_locale_bindings
from pipeline.ui.screens.screen_paths import ScreenPath
from pipeline.ui.paths import default_metadata_json, default_output_dir, discover_pcap
from pipeline.ui.widgets.retro_chrome import top_action_hint
from pipeline.ui.widgets.form_fields import (
    ChoiceOption,
    RetroChoiceList,
    RetroSubmitBar,
    RetroToggleRow,
    SectionHeader,
    SubmitPressed,
    bind_choice_title,
    bind_label_tip,
)

_FIELD_LABEL = {"markup": True, "classes": "field-caption"}


class FormRunScreen(RetroScreenMixin, Screen):
    _screen_path = ScreenPath.RUN
    _footer_key = "form_run"
    _top_right = "esc menú"

    BINDINGS = install_locale_bindings(
        [
            ("escape", "back", "Volver"),
            ("ctrl+s", "submit", "Ejecutar"),
            ("ctrl+o", "load_manifest", "Cargar manifest"),
        ]
    )

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self._stat_columns: list[str] | None = None

    def compose(self) -> ComposeResult:
        yield from self.compose_chrome()
        with VerticalScroll(id="form_scroll"):
            yield SectionHeader("FILES", id="sec_files")
            yield Label("", id="lbl_load_manifest", **_FIELD_LABEL)
            yield Input(placeholder="output/.../manifest.json", id="load_manifest")
            yield Label("", id="lbl_pcap", **_FIELD_LABEL)
            yield Input(placeholder="fixtures/.../capture.pcap", id="pcap")
            yield Label("", id="lbl_artifact", **_FIELD_LABEL)
            yield Input(placeholder="directorio multi-segmento", id="artifact_pcap_dir")
            yield Static("", id="pcap_chunks_preview", markup=True)
            yield Label("", id="lbl_metadata", **_FIELD_LABEL)
            yield Input(placeholder="fixtures/.../metadata.json", id="metadata")
            yield Label("", id="lbl_output", **_FIELD_LABEL)
            yield Input(placeholder="output/run01/", id="output")
            yield Label("", id="lbl_horizons", **_FIELD_LABEL)
            yield Input(placeholder="5 o 5,10,20 (opcional)", id="packet_horizons")

            yield SectionHeader("NFSTREAM", id="sec_nfstream")
            yield Label("", id="lbl_idle", **_FIELD_LABEL)
            yield Input(value=str(DEFAULT_IDLE_TIMEOUT), id="idle_timeout")
            yield Label("", id="lbl_active", **_FIELD_LABEL)
            yield Input(value=str(DEFAULT_ACTIVE_TIMEOUT), id="active_timeout")
            yield Label("", id="lbl_ndis", **_FIELD_LABEL)
            yield Input(value=str(DEFAULT_N_DISSECTIONS), id="n_dissections")
            yield RetroChoiceList(
                [
                    ChoiceOption("none", "none"),
                    ChoiceOption("pseudonymize", "pseudonymize"),
                    ChoiceOption("anonymize", "anonymize"),
                ],
                initial="none",
                id="privacy",
                expanded=True,
                select_on_navigate=True,
            )
            yield RetroChoiceList(
                [
                    ChoiceOption("default", "default"),
                    ChoiceOption("off", "off"),
                    ChoiceOption("custom", "custom"),
                ],
                initial="default",
                id="statistical_mode",
                expanded=True,
                select_on_navigate=True,
            )

            yield SectionHeader("OPTIONS", id="sec_options")
            yield RetroToggleRow("strict_ip", value=False, id="strict_ip")
            yield RetroToggleRow("full", value=False, id="full")
            yield RetroToggleRow("evaluate", value=False, id="evaluate")
            yield RetroToggleRow("verbose", value=False, id="verbose")
            yield RetroSubmitBar(id="submit_bar")

    @on(SubmitPressed)
    def _on_submit_bar(self, _event: SubmitPressed) -> None:
        self.action_submit()

    @on(Input.Changed)
    def _on_input_changed(self, event: Input.Changed) -> None:
        if event.input.id in ("metadata", "artifact_pcap_dir"):
            self._update_chunk_preview()

    @on(RetroChoiceList.Confirmed)
    def _on_choice_confirmed(self, event: RetroChoiceList.Confirmed) -> None:
        # Solo statistical_mode tiene la opción «custom».
        if event.value == "custom":
            self._open_stat_columns()

    def on_mount(self) -> None:
        RetroScreenMixin.on_mount(self)
        meta = self.query_one("#metadata", Input)
        out = self.query_one("#output", Input)
        pcap_in = self.query_one("#pcap", Input)
        if not meta.value.strip():
            meta.value = str(default_metadata_json())
        if not out.value.strip():
            out.value = str(default_output_dir())
        if not pcap_in.value.strip():
            found = discover_pcap()
            if found:
                pcap_in.value = str(found)
        pcap_in.focus()
        self._update_chunk_preview()

    def _open_stat_columns(self) -> None:
        selected = set(self._stat_columns) if self._stat_columns else None

        def _done(result: list[str] | None) -> None:
            if result is not None:
                self._stat_columns = list(result)

        self.app.push_screen(StatColumnsScreen(selected=selected), _done)

    def _update_chunk_preview(self) -> None:
        loc = _app_locale(self)
        preview = self.query_one("#pcap_chunks_preview", Static)
        meta_s = self.query_one("#metadata", Input).value.strip()
        art_s = self.query_one("#artifact_pcap_dir", Input).value.strip()
        if not meta_s or not art_s:
            preview.update("")
            return
        meta_p, art_p = Path(meta_s), Path(art_s)
        if not meta_p.is_file() or not art_p.is_dir():
            preview.update("")
            return
        names, err = preview_pcap_chunks(meta_p, art_p)
        if err:
            preview.update(f"[red]{t(loc, 'run_chunks_preview_err', err=err)}[/]")
            return
        if not names:
            preview.update(t(loc, "run_chunks_preview_empty"))
            return
        lines = "\n".join(f"  · {n}" for n in names)
        preview.update(t(loc, "run_chunks_preview_ok", list=lines))

    def _apply_run_state(self, state: RunFormState) -> None:
        self.query_one("#pcap", Input).value = state.pcap
        self.query_one("#artifact_pcap_dir", Input).value = state.artifact_pcap_dir
        self.query_one("#metadata", Input).value = state.metadata
        self.query_one("#output", Input).value = state.output
        self.query_one("#packet_horizons", Input).value = state.packet_horizons
        self.query_one("#full", RetroToggleRow).checked = state.include_full
        self.query_one("#strict_ip", RetroToggleRow).checked = state.ip_match == "strict"
        self.query_one("#evaluate", RetroToggleRow).checked = state.evaluate
        self.query_one("#privacy", RetroChoiceList).value = state.privacy_mode
        self.query_one("#statistical_mode", RetroChoiceList).value = state.statistical_mode
        self._stat_columns = list(state.statistical_columns) if state.statistical_columns else None
        if state.idle_timeout is not None:
            self.query_one("#idle_timeout", Input).value = str(state.idle_timeout)
        if state.active_timeout is not None:
            self.query_one("#active_timeout", Input).value = str(state.active_timeout)
        if state.n_dissections is not None:
            self.query_one("#n_dissections", Input).value = str(state.n_dissections)
        self._update_chunk_preview()

    def action_load_manifest(self) -> None:
        loc = _app_locale(self)
        candidates: list[Path] = []
        manual = self.query_one("#load_manifest", Input).value.strip()
        if manual:
            candidates.append(Path(manual))
        out = self.query_one("#output", Input).value.strip()
        if out:
            candidates.append(Path(out) / "manifest.json")
        path: Path | None = None
        for c in candidates:
            if c.is_file():
                path = c
                break
        if path is None:
            self.notify(t(loc, "err_manifest_not_found"), severity="warning")
            return
        try:
            state = parse_run_manifest(path)
            self._apply_run_state(state)
            self.query_one("#load_manifest", Input).value = str(path)
            self.notify(t(loc, "run_manifest_loaded", path=str(path)))
        except (OSError, ValueError) as exc:
            self.notify(t(loc, "err_manifest_load", err=str(exc)), severity="error")

    def refresh_form_texts(self) -> None:
        loc = _app_locale(self)
        self.query_one("#sec_files", SectionHeader).set_title(
            t(loc, "section_files"), desc=t(loc, "section_files_desc")
        )
        self.query_one("#sec_nfstream", SectionHeader).set_title(
            t(loc, "section_nfstream"), desc=t(loc, "section_nfstream_desc")
        )
        self.query_one("#sec_options", SectionHeader).set_title(
            t(loc, "section_options"), desc=t(loc, "section_options_desc")
        )

        for lbl_id, field_id, label_key, tip_key in (
            ("lbl_load_manifest", "load_manifest", "run_load_manifest_label", "run_load_manifest_tip"),
            ("lbl_pcap", "pcap", "run_pcap_label", "run_pcap_tip"),
            ("lbl_artifact", "artifact_pcap_dir", "run_artifact_label", "run_artifact_tip"),
            ("lbl_metadata", "metadata", "run_metadata_label", "run_metadata_tip"),
            ("lbl_output", "output", "run_output_label", "run_output_tip"),
            ("lbl_horizons", "packet_horizons", "run_horizons_label", "run_horizons_tip"),
        ):
            bind_label_tip(self, lbl_id, field_id, t(loc, label_key), t(loc, tip_key))
        bind_label_tip(
            self,
            "lbl_idle",
            "idle_timeout",
            t(loc, "run_idle_label", default=DEFAULT_IDLE_TIMEOUT),
            t(loc, "run_idle_tip"),
        )
        bind_label_tip(
            self,
            "lbl_active",
            "active_timeout",
            t(loc, "run_active_label", default=DEFAULT_ACTIVE_TIMEOUT),
            t(loc, "run_active_tip"),
        )
        bind_label_tip(
            self,
            "lbl_ndis",
            "n_dissections",
            t(loc, "run_ndis_label", default=DEFAULT_N_DISSECTIONS),
            t(loc, "run_ndis_tip"),
        )

        privacy = self.query_one("#privacy", RetroChoiceList)
        privacy.set_options(
            [
                ChoiceOption("none", t(loc, "run_privacy_none")),
                ChoiceOption("pseudonymize", t(loc, "run_privacy_pseudo")),
                ChoiceOption("anonymize", t(loc, "run_privacy_anon")),
            ],
            keep_value=True,
        )
        bind_choice_title(self, "privacy", t(loc, "run_privacy_label"), t(loc, "run_privacy_tip"))

        stat = self.query_one("#statistical_mode", RetroChoiceList)
        stat.set_options(
            [
                ChoiceOption("default", t(loc, "run_stats_default")),
                ChoiceOption("off", t(loc, "run_stats_off")),
                ChoiceOption("custom", t(loc, "run_stats_custom")),
            ],
            keep_value=True,
        )
        bind_choice_title(self, "statistical_mode", t(loc, "run_stats_label"), t(loc, "run_stats_tip"))

        for wid, label_key, tip_key in (
            ("strict_ip", "run_strict_label", "run_strict_tip"),
            ("full", "run_full_label", "run_full_tip"),
            ("evaluate", "run_evaluate_label", "run_evaluate_tip"),
            ("verbose", "run_verbose_label", "run_verbose_tip"),
        ):
            self.query_one(f"#{wid}", RetroToggleRow).set_label(t(loc, label_key), tip=t(loc, tip_key))

        self.query_one("#submit_bar", RetroSubmitBar).set_labels(
            t(loc, "submit_bar_action"),
            hint=t(loc, "submit_bar_hint"),
        )
        self._top_right = top_action_hint(loc, kind="back")
        self._update_chunk_preview()

    def action_back(self) -> None:
        self.app.pop_screen()

    def action_submit(self) -> None:
        loc = _app_locale(self)
        metadata = self.query_one("#metadata", Input).value.strip()
        output = self.query_one("#output", Input).value.strip()
        artifact_dir = self.query_one("#artifact_pcap_dir", Input).value.strip()
        pcap = self.query_one("#pcap", Input).value.strip()
        if artifact_dir:
            pcap = ""
        if not metadata or not output:
            self.notify(t(loc, "err_metadata_output"), severity="error")
            return
        if not pcap and not artifact_dir:
            self.notify(t(loc, "err_pcap_or_dir"), severity="error")
            return
        if pcap and not Path(pcap).exists():
            self.notify(t(loc, "err_pcap_missing_block", path=pcap), severity="error")
            return
        if metadata and not Path(metadata).exists():
            self.notify(t(loc, "err_meta_missing_block", path=metadata), severity="error")
            return
        if artifact_dir and not Path(artifact_dir).is_dir():
            self.notify(t(loc, "err_pcap_missing_block", path=artifact_dir), severity="error")
            return

        include_full = self.query_one("#full", RetroToggleRow).checked
        phs = self.query_one("#packet_horizons", Input).value.strip()
        err = horizons_field_error(phs, include_full=include_full)
        if err:
            self.notify(f"{t(loc, 'err_horizons')}: {err}", severity="error")
            return

        stat_mode = str(self.query_one("#statistical_mode", RetroChoiceList).value)
        statistical_analysis = stat_mode != "off"
        statistical_columns: list[str] | None = None
        if stat_mode == "custom":
            statistical_columns = list(self._stat_columns or nfstream_flow_columns())
            if not statistical_columns:
                self.notify(t(loc, "err_stat_columns_empty"), severity="error")
                return

        opts = {
            "pcap": pcap or None,
            "artifact_pcap_dir": artifact_dir or None,
            "metadata": metadata,
            "output": output,
            "packet_horizon": None,
            "packet_horizons": phs or None,
            "include_full": include_full,
            "ip_match": "strict" if self.query_one("#strict_ip", RetroToggleRow).checked else "lenient",
            "evaluate": self.query_one("#evaluate", RetroToggleRow).checked,
            "statistical_analysis": statistical_analysis,
            "statistical_mode": stat_mode,
            "statistical_columns": statistical_columns,
            "privacy_mode": str(self.query_one("#privacy", RetroChoiceList).value),
            "idle_timeout": int(self.query_one("#idle_timeout", Input).value.strip() or DEFAULT_IDLE_TIMEOUT),
            "active_timeout": int(self.query_one("#active_timeout", Input).value.strip() or DEFAULT_ACTIVE_TIMEOUT),
            "n_dissections": int(self.query_one("#n_dissections", Input).value.strip() or DEFAULT_N_DISSECTIONS),
        }
        verbose = self.query_one("#verbose", RetroToggleRow).checked
        from pipeline.ui.screens.console import ConsoleScreen

        self.app.push_screen(
            ConsoleScreen(
                mode="run",
                verbose=verbose,
                run_opts=opts,
                output_dir=Path(output),
            )
        )