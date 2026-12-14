"""Formulario para `preprocess-ml`."""
from __future__ import annotations

from pathlib import Path

from textual import on
from textual.app import ComposeResult
from textual.containers import VerticalScroll
from textual.screen import Screen
from textual.widgets import Input, Label

from pipeline.ui.i18n import t
from pipeline.ui.screens.retro_screen_mixin import RetroScreenMixin, _app_locale, install_locale_bindings
from pipeline.ui.screens.screen_paths import ScreenPath
from pipeline.ui.manifest_form import (
    parse_feature_manifest,
    parse_run_manifest,
    parquet_from_run_manifest,
    preprocess_output_beside_run,
)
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


class FormPreprocessScreen(RetroScreenMixin, Screen):
    _screen_path = ScreenPath.PREPROCESS
    _footer_key = "form_preprocess"
    _top_right = "esc menú"

    BINDINGS = install_locale_bindings(
        [
            ("escape", "back", "Volver"),
            ("ctrl+s", "submit", "Ejecutar"),
            ("ctrl+o", "load_manifest", "Cargar manifest"),
        ]
    )

    def compose(self) -> ComposeResult:
        yield from self.compose_chrome()
        with VerticalScroll():
            yield SectionHeader("FILES", id="sec_files")
            yield Label("", id="lbl_load_manifest", **_FIELD_LABEL)
            yield Input(placeholder="output/.../manifest.json", id="load_manifest")
            yield Label("", id="lbl_input", **_FIELD_LABEL)
            yield Input(placeholder="output/run01/flows.parquet", id="input")
            yield Label("", id="lbl_output", **_FIELD_LABEL)
            yield Input(placeholder="output/run01/ml-handoff/", id="output")
            yield Label("", id="lbl_test", **_FIELD_LABEL)
            yield Input(value="0.2", id="test_size")
            yield Label("", id="lbl_seed", **_FIELD_LABEL)
            yield Input(value="42", id="seed")

            yield SectionHeader("OPTIONS", id="sec_options")
            yield RetroChoiceList(
                [
                    ChoiceOption("episode", "episode"),
                    ChoiceOption("temporal", "temporal"),
                    ChoiceOption("flow", "flow"),
                ],
                initial="episode",
                id="split_by",
            )
            yield RetroToggleRow("stratify", value=True, id="stratify")
            yield RetroChoiceList(
                [
                    ChoiceOption("three-class", "three-class"),
                    ChoiceOption("attack-benign", "attack-benign"),
                    ChoiceOption("attack-vs-all", "attack-vs-all"),
                ],
                initial="three-class",
                id="classes",
            )
            yield RetroChoiceList(
                [
                    ChoiceOption("robust", "robust"),
                    ChoiceOption("standard", "standard"),
                ],
                initial="robust",
                id="scaler",
            )
            yield RetroToggleRow("verified", value=False, id="verified")
            yield RetroToggleRow("benchmark", value=False, id="benchmark")
            yield RetroToggleRow("verbose", value=False, id="verbose")
            yield RetroSubmitBar(id="submit_bar")

    @on(SubmitPressed)
    def _on_submit_bar(self, _event: SubmitPressed) -> None:
        self.action_submit()

    def on_mount(self) -> None:
        RetroScreenMixin.on_mount(self)
        self.query_one("#input", Input).focus()

    def refresh_form_texts(self) -> None:
        loc = _app_locale(self)
        self.query_one("#sec_files", SectionHeader).set_title(
            t(loc, "section_files"), desc=t(loc, "section_files_desc")
        )
        self.query_one("#sec_options", SectionHeader).set_title(
            t(loc, "section_options"), desc=t(loc, "section_options_desc")
        )

        bind_label_tip(
            self,
            "lbl_load_manifest",
            "load_manifest",
            t(loc, "prep_load_manifest_label"),
            t(loc, "prep_load_manifest_tip"),
        )
        bind_label_tip(self, "lbl_input", "input", t(loc, "prep_input_label"), t(loc, "prep_input_tip"))
        bind_label_tip(self, "lbl_output", "output", t(loc, "prep_output_label"), t(loc, "prep_output_tip"))
        bind_label_tip(self, "lbl_test", "test_size", t(loc, "prep_test_label"), t(loc, "prep_test_tip"))
        bind_label_tip(self, "lbl_seed", "seed", t(loc, "prep_seed_label"), t(loc, "prep_seed_tip"))

        self.query_one("#split_by", RetroChoiceList).set_options(
            [
                ChoiceOption("episode", t(loc, "prep_split_episode")),
                ChoiceOption("temporal", t(loc, "prep_split_temporal")),
                ChoiceOption("flow", t(loc, "prep_split_flow")),
            ]
        )
        bind_choice_title(self, "split_by", t(loc, "prep_split_label"), t(loc, "prep_split_tip"))

        self.query_one("#classes", RetroChoiceList).set_options(
            [
                ChoiceOption("three-class", t(loc, "prep_classes_three")),
                ChoiceOption("attack-benign", t(loc, "prep_classes_ab")),
                ChoiceOption("attack-vs-all", t(loc, "prep_classes_ava")),
            ]
        )
        bind_choice_title(self, "classes", t(loc, "prep_classes_label"), t(loc, "prep_classes_tip"))

        self.query_one("#scaler", RetroChoiceList).set_options(
            [
                ChoiceOption("robust", t(loc, "prep_scaler_robust")),
                ChoiceOption("standard", t(loc, "prep_scaler_standard")),
            ]
        )
        bind_choice_title(self, "scaler", t(loc, "prep_scaler_label"), t(loc, "prep_scaler_tip"))

        self.query_one("#stratify", RetroToggleRow).set_label(t(loc, "prep_stratify_label"), tip=t(loc, "prep_stratify_tip"))
        self.query_one("#verified", RetroToggleRow).set_label(t(loc, "prep_verified_label"), tip=t(loc, "prep_verified_tip"))
        self.query_one("#benchmark", RetroToggleRow).set_label(t(loc, "prep_benchmark_label"), tip=t(loc, "prep_benchmark_tip"))
        self.query_one("#verbose", RetroToggleRow).set_label(t(loc, "prep_verbose_label"), tip=t(loc, "prep_verbose_tip"))
        self.query_one("#submit_bar", RetroSubmitBar).set_labels(
            t(loc, "submit_bar_preprocess"),
            hint=t(loc, "submit_bar_hint"),
        )
        self._top_right = top_action_hint(loc, kind="back")

    def action_back(self) -> None:
        self.app.pop_screen()

    def action_load_manifest(self) -> None:
        loc = _app_locale(self)
        manual = self.query_one("#load_manifest", Input).value.strip()
        candidates: list[Path] = []
        if manual:
            candidates.append(Path(manual))
        out = self.query_one("#output", Input).value.strip()
        if out:
            candidates.append(Path(out).parent / "manifest.json")
        path: Path | None = None
        for c in candidates:
            if c.is_file():
                path = c
                break
        if path is None:
            self.notify(t(loc, "err_manifest_not_found"), severity="warning")
            return
        try:
            parquet = parquet_from_run_manifest(path)
            if parquet:
                self.query_one("#input", Input).value = parquet
            self.query_one("#output", Input).value = preprocess_output_beside_run(path)
            feat = path.parent / "feature_manifest.json"
            if feat.is_file():
                state = parse_feature_manifest(feat)
                if state.test_size is not None:
                    self.query_one("#test_size", Input).value = str(state.test_size)
                if state.seed is not None:
                    self.query_one("#seed", Input).value = str(state.seed)
                if state.split_by:
                    self.query_one("#split_by", RetroChoiceList).value = state.split_by
                if state.stratify is not None:
                    self.query_one("#stratify", RetroToggleRow).checked = state.stratify
                if state.classes:
                    self.query_one("#classes", RetroChoiceList).value = state.classes
                if state.scaler:
                    self.query_one("#scaler", RetroChoiceList).value = state.scaler
                self.query_one("#verified", RetroToggleRow).checked = state.evidence == "verified"
                if state.benchmark is not None:
                    self.query_one("#benchmark", RetroToggleRow).checked = state.benchmark
            else:
                _ = parse_run_manifest(path)
            self.query_one("#load_manifest", Input).value = str(path)
            self.notify(t(loc, "prep_manifest_loaded", path=str(path)))
        except (OSError, ValueError) as exc:
            self.notify(t(loc, "err_manifest_load", err=str(exc)), severity="error")

    def action_submit(self) -> None:
        loc = _app_locale(self)
        inp = self.query_one("#input", Input).value.strip()
        out = self.query_one("#output", Input).value.strip()
        if not inp or not out:
            self.notify(t(loc, "err_input_output"), severity="error")
            return
        opts = {
            "input": inp,
            "output": out,
            "evidence": "verified" if self.query_one("#verified", RetroToggleRow).checked else "all",
            "test_size": float(self.query_one("#test_size", Input).value.strip() or "0.2"),
            "split_by": str(self.query_one("#split_by", RetroChoiceList).value),
            "stratify": self.query_one("#stratify", RetroToggleRow).checked,
            "seed": int(self.query_one("#seed", Input).value.strip() or "42"),
            "classes": str(self.query_one("#classes", RetroChoiceList).value),
            "scaler": str(self.query_one("#scaler", RetroChoiceList).value),
            "benchmark": self.query_one("#benchmark", RetroToggleRow).checked,
        }
        verbose = self.query_one("#verbose", RetroToggleRow).checked
        from pipeline.ui.screens.console import ConsoleScreen

        self.app.push_screen(
            ConsoleScreen(
                mode="preprocess",
                verbose=verbose,
                run_opts=opts,
                output_dir=Path(out),
            )
        )