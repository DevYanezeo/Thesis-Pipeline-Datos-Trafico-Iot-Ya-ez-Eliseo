"""Cadenas ES/EN para la TUI y tooltips de parámetros."""
from __future__ import annotations

import os
from typing import Literal

Locale = Literal["es", "en"]
DEFAULT_LOCALE: Locale = "es"
LOCALES: tuple[tuple[str, str], ...] = (("es", "Español"), ("en", "English"))


def _pack(**entries: str) -> dict[str, str]:
    return entries


ES = _pack(
    lang_label="Idioma",
    submit="Ejecutar ⏎",
    submit_bar_action="Ejecutar pipeline",
    submit_bar_preprocess="Ejecutar handoff ML",
    submit_bar_hint="⏎ aquí · ctrl+s",
    hint_escape="esc · volver al menú",
    back="Volver",
    quit="Salir",
    err_metadata_output="metadata y output son obligatorios",
    err_pcap_or_dir="Indique PCAP o artifact-pcap-dir",
    err_input_output="input y output son obligatorios",
    warn_pcap_missing="PCAP no encontrado: {path}",
    warn_meta_missing="Metadatos no encontrados: {path}",
    err_pcap_missing_block="PCAP no existe — corrija la ruta antes de ejecutar: {path}",
    err_meta_missing_block="Metadatos no encontrados: {path}",
    console_starting="[ingest] Iniciando pipeline…",
    console_run_in_progress="Corrida en curso. Espere o pulse ctrl+c en la terminal del SO.",
    console_esc_back="esc · volver al formulario (corrida terminada)",
    console_export_ok="Logs guardados en: {path}",
    console_export_empty="No hay logs para exportar todavía",
    console_report_missing="Aún no hay report.html en la carpeta de salida",
    console_report_opened="Reporte: {path}",
    console_copy_hint="c congela la vista y suelta el mouse al terminal",
    console_copy_mode_bar="✂ Copiar",
    footer_copy_mode="mouse · Ctrl+Shift+C copiar · c o esc salir",
    home_run="Ejecutar pipeline (run)",
    home_run_desc="Toma la captura PCAP y el JSON de eventos del orquestador. Extrae los flujos de red con NFStream y etiqueta cada flujo según el JSON: ataque o benigno si coincide en tiempo y en el par de IPs del evento, y fondo si no. Guarda el dataset etiquetado en Parquet, con manifiesto y reporte de trazabilidad.",
    home_preprocess="Handoff ML",
    home_preprocess_desc="Convierte el Parquet etiquetado en un paquete listo para entrenar un modelo. Separa train y test sin repartir un mismo episodio entre ambos, ajusta el escalado y el one-hot solo con train, y valida que no haya fuga de datos. Opcionalmente mide si el dataset es aprendible con modelos ligeros.",
    home_section_menu="Menú principal",
    home_tagline="NFStream → etiquetas → Parquet",
    home_lang="Idioma",
    home_lang_desc="Alterna la interfaz entre español e inglés. También con la tecla l o con un clic en ES·EN de la barra superior.",
    home_footer="Mismos parámetros y lógica que python -m pipeline",
    top_quit="q salir",
    top_back="esc volver",
    lang_switched_es="Idioma: Español",
    lang_switched_en="Language: English",
    footer_editing="✎ escribiendo aquí  ·  tab siguiente  ·  ctrl+s ejecutar",
    footer_home="↑↓  ⏎ elegir  1-3  l idioma",
    footer_form_run="tab campos  ␣ toggle  ctrl+s ejecutar  ctrl+o cargar",
    footer_form_preprocess="tab  ␣  ctrl+s ejecutar  ctrl+o cargar",
    footer_console="↑↓  ␣  r reporte  c copiar  o archivo  esc  q",
    path_menu="Menú",
    path_run="Menú ▸ Run",
    path_preprocess="Menú ▸ Preprocess",
    path_console_run="Menú ▸ Consola",
    path_console_preprocess="Menú ▸ Consola",
    stage_state_pending="espera",
    stage_state_running="en curso",
    stage_state_done="listo ✓",
    stage_state_error="falló ✗",
    stage_header="{done} de {total} etapas completadas",
    stage_logs="{n} logs",
    help_stages="Etapas",
    help_stages_body="  ↑ ↓ · seleccionar etapa\n  ␣ · mostrar/ocultar logs de la etapa\n  a · todas / ninguna\n  ⏎ · solo esta etapa (⏎ otra vez restaura)",
    help_logs="Logs",
    help_logs_body="  l · nivel: ALL → ERR → ERR+WRN\n  / · buscar (esc limpia)\n  PgUp/PgDn · historial\n  End · modo LIVE",
    help_misc_body="  ? · esta ayuda\n  r · abrir reporte HTML en el navegador\n  o · guardar logs a archivo (.txt)\n  c · modo copiar (congela vista, mouse al terminal)\n  q · menú (corrida terminada)\n\n  Sin c: el panel se redibuja y pierde la selección.\n  En copiar: Ctrl+Shift+C (Konsole) o botón derecho.",
    help_pipeline="Pipeline (vista Jenkins)",
    help_pipeline_body="  Arriba: barra de progreso + etapas ──►\n  Seleccione etapa (↑↓) y ⏎ para ver solo sus logs abajo",
    status_running="en curso…",
    status_finished="terminado (código {code})",
    status_lines="{n} líneas",
    status_level="nivel {level}",
    status_history="↑ HISTORIAL −{n}",
    search_placeholder="buscar…",
    section_files="Archivos",
    section_files_desc="PCAP, metadatos y carpeta de salida del run",
    section_nfstream="NFStream",
    section_nfstream_desc="Timeouts y privacidad de IP en la extracción",
    section_options="Opciones",
    section_options_desc="Parquet completo, métricas y verbosidad",
    section_output="Salida",
    section_pipeline="Pipeline",
    section_logs="Logs",
    home_bind_run="Run",
    home_bind_preprocess="Preprocess",
    run_title="Ejecutar pipeline — parámetros",
    run_pcap_label="Ruta PCAP (vacío si usa directorio artifacts)",
    run_pcap_tip=(
        "Archivo .pcap o .pcapng con el tráfico a analizar. "
        "Equivalente a --pcap. Deje vacío si usará varios segmentos en --artifact-pcap-dir."
    ),
    run_artifact_label="Directorio PCAP multi-segmento (--artifact-pcap-dir)",
    run_artifact_tip=(
        "No se lista la carpeta entera. Los nombres salen de artifacts[] con type PCAP en el JSON; "
        "cada archivo debe estar suelto en esta carpeta (sin subcarpetas). "
        "Orden de lectura por nombre: primero el que no lleva _part, luego _part1, _part2… "
        "Ej.: 00_20260612_214421.pcap, 00_20260612_214421_part1.pcap, 00_20260612_214421_part2.pcap. "
        "Si hay carpeta y PCAP único, gana la carpeta."
    ),
    run_load_manifest_label="Cargar corrida (manifest.json)",
    run_load_manifest_tip="Ruta al manifest.json de una salida previa. Atajo: ctrl+o (usa directorio de salida si está vacío).",
    run_metadata_label="Metadatos JSON *",
    run_metadata_tip=(
        "Eventos upstream (ataques, ventanas) para etiquetar flujos. "
        "Equivalente a --metadata. Obligatorio."
    ),
    run_output_label="Directorio de salida *",
    run_output_tip=(
        "Carpeta donde se escriben flows.parquet, manifest.json y reportes. "
        "Equivalente a --output. Se crea si no existe."
    ),
    run_horizons_label="Horizontes N (5 o 5,10,20)",
    run_horizons_tip=(
        "Un valor o lista separada por comas. Genera flows_nN.parquet. "
        "Vacío = solo flujo completo si activa «full». Misma validación que --packet-horizons."
    ),
    run_chunks_preview_ok="Orden resuelto:\n{list}",
    run_chunks_preview_err="No se resolvieron PCAPs: {err}",
    run_chunks_preview_empty="Sin vista previa (faltan metadatos o carpeta).",
    run_manifest_loaded="Formulario cargado desde {path}",
    err_horizons="Horizontes inválidos",
    err_stat_columns_empty="Modo personalizado: no hay columnas NFStream disponibles",
    err_manifest_not_found="No se encontró manifest.json",
    err_manifest_load="No se pudo cargar manifest: {err}",
    run_full_label="Incluir full_flow (--full)",
    run_full_tip="Persiste el flujo completo además de features agregadas. Equivalente a --full.",
    run_evaluate_label="Métricas I/O (--evaluate)",
    run_evaluate_tip="Mide tiempos de lectura/escritura y NFStream. Equivalente a --evaluate.",
    run_stats_label="Análisis estadístico NFStream",
    run_stats_tip="↑↓ cambia modo al instante. Defecto / No / Personalizado visibles. En Personalizado: ⏎ abre la pantalla de columnas.",
    run_stats_default="Defecto — todas las columnas",
    run_stats_off="No — statistical_analysis desactivado",
    run_stats_custom="Personalizado — elegir columnas",
    stat_cols_title="Columnas NFStream",
    stat_cols_desc="Marcadas se conservan en el Parquet. Las obligatorias (IP, tiempos, etiquetado) no se apagan.",
    stat_cols_empty="NFStream no disponible: no hay lista de columnas.",
    run_strict_label="ip-match strict",
    run_strict_tip="Etiquetar solo si aparecen el origen y destino declarados. Sin marcar: lenient, basta la IP visible.",
    prep_verified_label="evidence verified",
    prep_verified_tip="Usar solo etiquetas attack/benign con par origen-destino comprobado.",
    run_privacy_label="Privacidad IP",
    run_privacy_tip="none: IPs tal cual; pseudonymize: SHA-256 truncado (12 hex, prefijo psn-), no reversible; anonymize: 10.255.x.x estable por archivo.",
    run_privacy_none="none — sin cambio",
    run_privacy_pseudo="pseudonymize — SHA-256 truncado",
    run_privacy_anon="anonymize — 10.255.x.x",
    run_idle_label="idle-timeout (default {default})",
    run_idle_tip="Segundos sin paquetes para cerrar un flujo inactivo. Equivalente a --idle-timeout.",
    run_active_label="active-timeout (default {default})",
    run_active_tip="Duración máxima de un flujo activo. Equivalente a --active-timeout.",
    run_ndis_label="n-dissections (default {default})",
    run_ndis_tip="Profundidad de disector por paquete en NFStream. Equivalente a --n-dissections.",
    run_verbose_label="Log verbose (-v)",
    run_verbose_tip="Más detalle en los logs de la consola (no cambia la lógica del pipeline).",
    prep_title="Handoff ML — preprocess-ml",
    prep_load_manifest_label="Cargar corrida / handoff previo",
    prep_load_manifest_tip="manifest.json del run (ctrl+o). Opcionalmente feature_manifest.json en la misma carpeta de salida.",
    prep_manifest_loaded="Preprocess cargado desde {path}",
    prep_input_label="flows.parquet de entrada *",
    prep_input_tip="Parquet producido por run (features por flujo). Equivalente a --input.",
    prep_output_label="Directorio de salida *",
    prep_output_tip="Train/test, scaler y metadatos ML. Equivalente a --output.",
    prep_test_label="test-size (0.2 = 80/20)",
    prep_test_tip="Fracción para test (0–1). Equivalente a --test-size.",
    prep_split_label="split-by",
    prep_split_tip="episode: por episodio IoT; temporal: por tiempo; flow: por flujo.",
    prep_split_episode="episode",
    prep_split_temporal="temporal",
    prep_split_flow="flow",
    prep_stratify_label="Estratificar clases",
    prep_stratify_tip="Mantiene proporción de clases en train/test cuando hay suficientes muestras.",
    prep_seed_label="seed",
    prep_seed_tip="Semilla del split aleatorio. Equivalente a --seed.",
    prep_classes_label="classes",
    prep_classes_tip="Esquema de etiquetas para clasificación.",
    prep_classes_three="three-class",
    prep_classes_ab="attack-benign",
    prep_classes_ava="attack-vs-all",
    prep_scaler_label="scaler",
    prep_scaler_tip="robust: robust scaler; standard: estandarización clásica.",
    prep_scaler_robust="robust",
    prep_scaler_standard="standard",
    prep_benchmark_label="Benchmark QA (--benchmark)",
    prep_benchmark_tip="Corre chequeos extra de calidad del handoff.",
    prep_verbose_label="Log verbose (-v)",
    prep_verbose_tip="Más detalle en logs de preprocess.",
    tip_hover="Pase el mouse o enfocar el campo para ver ayuda",
)

EN = _pack(
    lang_label="Language",
    submit="Run ⏎",
    submit_bar_action="Run pipeline",
    submit_bar_preprocess="Run ML handoff",
    submit_bar_hint="⏎ here · ctrl+s",
    hint_escape="esc · back to menu",
    back="Back",
    quit="Quit",
    err_metadata_output="metadata and output are required",
    err_pcap_or_dir="Provide PCAP or artifact-pcap-dir",
    err_input_output="input and output are required",
    warn_pcap_missing="PCAP not found: {path}",
    warn_meta_missing="Metadata not found: {path}",
    err_pcap_missing_block="PCAP missing — fix the path before run: {path}",
    err_meta_missing_block="Metadata not found: {path}",
    console_starting="[ingest] Starting pipeline…",
    console_run_in_progress="Run in progress. Wait or use ctrl+c in the OS terminal.",
    console_esc_back="esc · back to form (when finished)",
    console_export_ok="Logs saved to: {path}",
    console_export_empty="No logs to export yet",
    console_report_missing="No report.html in the output folder yet",
    console_report_opened="Report: {path}",
    console_copy_hint="c freezes the view and releases the mouse to the terminal",
    console_copy_mode_bar="✂ Copy",
    footer_copy_mode="mouse · Ctrl+Shift+C copy · c or esc exit",
    home_run="Run pipeline (run)",
    home_run_desc="Takes the PCAP capture and the orchestrator's JSON events. Extracts network flows with NFStream and labels each flow from the JSON: attack or benign when it matches an event in time and IP pair, background otherwise. Saves the labeled dataset as Parquet, with a manifest and a traceability report.",
    home_preprocess="ML handoff",
    home_preprocess_desc="Turns the labeled Parquet into a package ready to train a model. Splits train and test without spreading one episode across both, fits scaling and one-hot on train only, and validates that there is no data leakage. Optionally checks whether the dataset is learnable with lightweight models.",
    home_section_menu="Main menu",
    home_tagline="NFStream → labels → Parquet",
    home_lang="Language",
    home_lang_desc="Switches the interface between Spanish and English. Also with the l key or by clicking ES·EN in the top bar.",
    home_footer="Same flags and logic as python -m pipeline",
    top_quit="q quit",
    top_back="esc back",
    lang_switched_es="Idioma: Español",
    lang_switched_en="Language: English",
    footer_editing="✎ typing here  ·  tab next  ·  ctrl+s run",
    footer_home="↑↓  ⏎ choose  1-3  l language",
    footer_form_run="tab  ␣  ctrl+s run  ctrl+o cargar",
    footer_form_preprocess="tab  ␣  ctrl+s run  ctrl+o cargar",
    footer_console="↑↓  ␣  r report  c copy  o file  esc  q",
    path_menu="Menu",
    path_run="Menu ▸ Run",
    path_preprocess="Menu ▸ Preprocess",
    path_console_run="Menu ▸ Console",
    path_console_preprocess="Menu ▸ Console",
    stage_state_pending="waiting",
    stage_state_running="running",
    stage_state_done="done ✓",
    stage_state_error="failed ✗",
    stage_header="{done} of {total} stages done",
    stage_logs="{n} logs",
    help_stages="Stages",
    help_stages_body="  ↑ ↓ · select stage\n  ␣ · show/hide stage logs\n  a · all / none\n  ⏎ · only this stage (⏎ again restores)",
    help_logs="Logs",
    help_logs_body="  l · level: ALL → ERR → ERR+WRN\n  / · search (esc clears)\n  PgUp/PgDn · history\n  End · LIVE mode",
    help_misc_body="  ? · this help\n  r · open HTML report in the browser\n  o · save logs to file (.txt)\n  c · copy mode (freezes view, mouse to terminal)\n  q · menu (run finished)\n\n  Without c: the panel redraws and loses the selection.\n  In copy mode: Ctrl+Shift+C (Konsole) or right click.",
    help_pipeline="Pipeline (Jenkins view)",
    help_pipeline_body="  Top: progress bar + stages ──►\n  Select a stage (↑↓) and ⏎ to see only its logs below",
    status_running="running…",
    status_finished="finished (code {code})",
    status_lines="{n} lines",
    status_level="level {level}",
    status_history="↑ HISTORY −{n}",
    search_placeholder="search…",
    section_files="Files",
    section_files_desc="PCAP, metadata and output directory for the run",
    section_nfstream="NFStream",
    section_nfstream_desc="Timeouts and IP privacy during extraction",
    section_options="Options",
    section_options_desc="Full parquet, metrics and verbosity",
    section_output="Output",
    section_pipeline="Pipeline",
    section_logs="Logs",
    home_bind_run="Run",
    home_bind_preprocess="Preprocess",
    run_title="Run pipeline — parameters",
    run_pcap_label="PCAP path (empty if using artifact directory)",
    run_pcap_tip=(
        ".pcap/.pcapng file with traffic to analyze. "
        "CLI: --pcap. Leave empty when using --artifact-pcap-dir."
    ),
    run_artifact_label="Multi-segment PCAP directory (--artifact-pcap-dir)",
    run_artifact_tip=(
        "The folder is not scanned. Filenames come from artifacts[] with type PCAP in the JSON; "
        "each file must sit directly in this folder (no subfolders). "
        "Read order by name: file without _part first, then _part1, _part2… "
        "E.g. 00_20260612_214421.pcap, 00_20260612_214421_part1.pcap, 00_20260612_214421_part2.pcap. "
        "If both directory and single PCAP are set, the directory wins."
    ),
    run_load_manifest_label="Load prior run (manifest.json)",
    run_load_manifest_tip="Path to a previous manifest.json. Shortcut: ctrl+o (uses output dir when empty).",
    run_metadata_label="Metadata JSON *",
    run_metadata_tip="Upstream events for labeling flows. CLI: --metadata. Required.",
    run_output_label="Output directory *",
    run_output_tip="Writes flows.parquet, manifest.json, reports. CLI: --output.",
    run_horizons_label="Horizons N (5 or 5,10,20)",
    run_horizons_tip="One value or comma-separated list. Emits flows_nN.parquet. Empty = full flow only if «full» is on.",
    run_chunks_preview_ok="Resolved order:\n{list}",
    run_chunks_preview_err="Could not resolve PCAPs: {err}",
    run_chunks_preview_empty="No preview (need metadata and directory).",
    run_manifest_loaded="Form loaded from {path}",
    err_horizons="Invalid horizons",
    err_stat_columns_empty="Custom mode: no NFStream columns available",
    err_manifest_not_found="manifest.json not found",
    err_manifest_load="Could not load manifest: {err}",
    run_full_label="Include full_flow (--full)",
    run_full_tip="Persist full flow plus aggregates. CLI: --full.",
    run_evaluate_label="I/O metrics (--evaluate)",
    run_evaluate_tip="Times read/write and NFStream. CLI: --evaluate.",
    run_stats_label="NFStream statistical analysis",
    run_stats_tip="↑↓ changes mode immediately. All three options visible. On Custom: ⏎ opens the column screen.",
    run_stats_default="Default — all columns",
    run_stats_off="Off — statistical_analysis disabled",
    run_stats_custom="Custom — pick columns",
    stat_cols_title="NFStream columns",
    stat_cols_desc="Checked columns are kept in Parquet. Required ones (IP, times, labels) cannot be turned off.",
    stat_cols_empty="NFStream unavailable: no column list.",
    run_strict_label="ip-match strict",
    run_strict_tip="Label only if both declared source and target appear. Unchecked: lenient, the visible IP is enough.",
    prep_verified_label="evidence verified",
    prep_verified_tip="Use only attack/benign labels with a proven source-target pair.",
    run_privacy_label="IP privacy",
    run_privacy_tip="none: raw IPs; pseudonymize: truncated SHA-256 (12 hex, psn- prefix), not reversible; anonymize: stable 10.255.x.x per file.",
    run_privacy_none="none — unchanged",
    run_privacy_pseudo="pseudonymize — truncated SHA-256",
    run_privacy_anon="anonymize — 10.255.x.x",
    run_idle_label="idle-timeout (default {default})",
    run_idle_tip="Seconds without packets before idle flow ends. CLI: --idle-timeout.",
    run_active_label="active-timeout (default {default})",
    run_active_tip="Max active flow duration. CLI: --active-timeout.",
    run_ndis_label="n-dissections (default {default})",
    run_ndis_tip="Dissection depth per packet in NFStream. CLI: --n-dissections.",
    run_verbose_label="Verbose log (-v)",
    run_verbose_tip="More console log detail (does not change pipeline logic).",
    prep_title="ML handoff — preprocess-ml",
    prep_load_manifest_label="Load prior run / handoff",
    prep_load_manifest_tip="Run manifest.json (ctrl+o). Optionally feature_manifest.json in the same output folder.",
    prep_manifest_loaded="Preprocess form loaded from {path}",
    prep_input_label="Input flows.parquet *",
    prep_input_tip="Parquet from run. CLI: --input.",
    prep_output_label="Output directory *",
    prep_output_tip="Train/test split and scaler. CLI: --output.",
    prep_test_label="test-size (0.2 = 80/20)",
    prep_test_tip="Test fraction (0–1). CLI: --test-size.",
    prep_split_label="split-by",
    prep_split_tip="episode, temporal, or flow grouping for the split.",
    prep_split_episode="episode",
    prep_split_temporal="temporal",
    prep_split_flow="flow",
    prep_stratify_label="Stratify classes",
    prep_stratify_tip="Keep class balance in train/test when enough samples.",
    prep_seed_label="seed",
    prep_seed_tip="Random split seed. CLI: --seed.",
    prep_classes_label="classes",
    prep_classes_tip="Label scheme for classification.",
    prep_classes_three="three-class",
    prep_classes_ab="attack-benign",
    prep_classes_ava="attack-vs-all",
    prep_scaler_label="scaler",
    prep_scaler_tip="robust or standard feature scaling.",
    prep_scaler_robust="robust",
    prep_scaler_standard="standard",
    prep_benchmark_label="QA benchmark (--benchmark)",
    prep_benchmark_tip="Extra handoff quality checks.",
    prep_verbose_label="Verbose log (-v)",
    prep_verbose_tip="More preprocess log detail.",
    tip_hover="Hover or focus the field for help",
)

CATALOG: dict[Locale, dict[str, str]] = {"es": ES, "en": EN}


def normalize_locale(locale: str | None) -> Locale:
    if locale == "en":
        return "en"
    return "es"


def resolve_initial_locale(*, cli: str | None = None) -> Locale:
    """Idioma al arrancar la TUI: flag ``--lang``, luego ``PIPELINE_UI_LANG``, luego español."""
    if cli and str(cli).strip():
        return normalize_locale(str(cli).strip().lower())
    raw = os.environ.get("PIPELINE_UI_LANG", "").strip().lower()
    if raw in ("en", "english", "eng"):
        return "en"
    if raw in ("es", "spanish", "esp", "español", "espanol"):
        return "es"
    return DEFAULT_LOCALE


def t(locale: str | None, key: str, **fmt: object) -> str:
    loc = normalize_locale(locale)
    text = CATALOG[loc].get(key) or CATALOG["es"].get(key, key)
    if fmt:
        try:
            return text.format(**fmt)
        except (KeyError, ValueError):
            return text
    return text


def keys_for_locale(loc: Locale) -> set[str]:
    return set(CATALOG[loc].keys())