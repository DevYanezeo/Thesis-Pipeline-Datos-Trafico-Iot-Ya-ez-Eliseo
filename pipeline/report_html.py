"""Informe HTML autocontenido a partir de los JSON de una carpeta de salida.

Los JSON siguen siendo la fuente de verdad; ``report.html`` es solo su vista legible, con
secciones, tablas y figuras numeradas. No requiere red y se puede imprimir a PDF.
"""
from __future__ import annotations

import json
import logging
from datetime import datetime
from html import escape
from pathlib import Path
from typing import Any, Iterable

from pipeline import report_charts as charts
from pipeline.privacy import pseudonymize_ip
from pipeline.report_charts import fmt

logger = logging.getLogger(__name__)

REPORT_NAME = "report.html"

_IP_STATUS = {
    "both_visible": ("ok", "Ambas visibles"),
    "partial_visible": ("warn", "Solo una visible"),
    "none_visible": ("bad", "Ninguna visible"),
    "no_ips": ("warn", "No declaradas"),
}

_CHECK_NAMES = {
    "no_group_overlap": "Episodios no repartidos entre train y test",
    "split_ratio": "Proporción del split",
    "class_distribution_preserved": "Distribución de clases",
    "no_extra_test_columns": "Test sin columnas extra",
    "no_identifier_features": "Sin identificadores en las features",
    "no_absolute_time_features": "Sin tiempo absoluto en las features",
    "target_present": "Columna objetivo presente",
    "at_least_two_classes": "Al menos dos clases",
    "no_pipeline_count_features": "Sin contadores del flujo completo",
}


def _load(path: Path) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        logger.warning("[report] no se pudo leer %s: %s", path.name, exc)
        return None
    return data if isinstance(data, dict) else None


def _cell(value: Any) -> str:
    return "—" if value is None or value == "" else escape(str(value))


def _flag(kind: str, text: str) -> str:
    mark = {"ok": "✓", "warn": "△", "bad": "✗"}.get(kind, "")
    return f'<span class="flag {kind}">{mark} {escape(text)}</span>'


def _pct(value: Any, decimals: int = 2) -> str:
    return "—" if value is None else f"{fmt(value, decimals)} %"


def _mask_ips(trace: dict[str, Any], mode: str) -> dict[str, Any]:
    """El reporte de trazabilidad guarda IP reales; la vista respeta ``--privacy``."""
    if mode == "none" or not trace.get("event_ip_status"):
        return trace

    def mask(ip: str) -> str:
        if not ip:
            return ""
        return pseudonymize_ip(ip) if mode == "pseudonymize" else "(oculta)"

    events = [
        {
            **ev,
            "source_ip": mask(ev.get("source_ip", "")),
            "target_ip": mask(ev.get("target_ip", "")),
            "missing_ips": [mask(ip) for ip in ev.get("missing_ips", [])],
        }
        for ev in trace["event_ip_status"]
    ]
    return {**trace, "event_ip_status": events}


class _Document:
    """Acumula secciones y numera tablas y figuras."""

    def __init__(self) -> None:
        self.sections: list[tuple[str, str, list[str]]] = []
        self.findings: list[tuple[str, str]] = []
        self.summary: list[tuple[str, str, str]] = []
        self.sources: list[str] = []
        self._tables = 0
        self._figures = 0

    def section(self, anchor: str, title: str) -> None:
        self.sections.append((anchor, title, []))

    def add(self, html: str) -> None:
        self.sections[-1][2].append(html)

    def note(self, text: str) -> None:
        self.add(f"<p>{escape(text)}</p>")

    def table(self, caption: str, head: list[str], rows: Iterable[list[str]], *, text_cols: int = 1) -> None:
        """Las celdas llegan ya escapadas; las columnas numéricas se alinean a la derecha."""
        self._tables += 1
        classes = ["" if i < text_cols else ' class="n"' for i in range(len(head))]
        header = "".join(f"<th{c}>{escape(h)}</th>" for c, h in zip(classes, head))
        body = "".join(
            "<tr>" + "".join(f"<td{c}>{v}</td>" for c, v in zip(classes, row)) + "</tr>" for row in rows
        )
        self.add(
            f'<figure class="table"><figcaption><b>Tabla {self._tables}.</b> {escape(caption)}</figcaption>'
            f"<div class=\"scroll\"><table><thead><tr>{header}</tr></thead><tbody>{body}</tbody></table></div></figure>"
        )

    def figure(self, caption: str, svg: str, *, legend: bool = True) -> None:
        if not svg:
            return
        self._figures += 1
        self.add(
            f"<figure>{charts.legend() if legend else ''}{svg}"
            f"<figcaption><b>Figura {self._figures}.</b> {escape(caption)}</figcaption></figure>"
        )


def _composition(doc: _Document, profile: dict[str, Any]) -> None:
    by_label = profile.get("by_label") or {}
    overview = profile.get("overview") or {}
    doc.section("composicion", "Composición del dataset")
    doc.table(
        "Volumen y forma de los flujos por clase (p50 = mediana, p95 = percentil 95).",
        ["Clase", "Flujos", "% flujos", "Paquetes", "Bytes", "Duración p50 (ms)", "Duración p95 (ms)",
         "Paq./flujo p50", "Bytes/paq.", "Sin respuesta"],
        (
            [
                _cell(label),
                fmt(d.get("flows")),
                _pct(d.get("flows_pct")),
                fmt(d.get("packets")),
                fmt(d.get("bytes")),
                fmt((d.get("duration_ms") or {}).get("p50"), 1),
                fmt((d.get("duration_ms") or {}).get("p95"), 1),
                fmt((d.get("packets_per_flow") or {}).get("p50"), 1),
                fmt(d.get("mean_packet_bytes"), 1),
                _pct(d.get("one_way_pct"), 1),
            ]
            for label, d in [*by_label.items(), ("total", overview)]
        ),
    )

    data = profile.get("timeline") or {}
    if data:
        doc.section("tiempo", "Distribución temporal")
        doc.figure(
            "Flujos iniciados por intervalo. Cada panel tiene escala propia; las franjas marcan las "
            f"ventanas de evento (E1, E2…). Intervalo: {fmt(data['bin_ms'] / 1000.0, 1)} s.",
            charts.timeline(data),
        )


def _evidence(doc: _Document, profile: dict[str, Any]) -> None:
    evidence = profile.get("evidence") or {}
    if not evidence:
        return
    doc.section("respaldo", "Respaldo de las etiquetas")
    doc.note(
        "«Par»: el flujo une el origen y destino declarados. «Una IP»: solo se comprobó un extremo. "
        "«Solo tiempo»: el evento no declara IP. Un background con evidencia parcial es un candidato sin "
        "prueba y el paquete ML lo excluye."
    )
    doc.table(
        "Flujos por clase y nivel de evidencia.",
        ["Clase", "Par", "Una IP", "Solo tiempo", "Sin evento"],
        (
            [_cell(label)] + [fmt(counts.get(k)) for k in ("pair", "one_ip", "time_only", "none")]
            for label, counts in evidence.items()
        ),
    )
    weak = sum(c.get("one_ip", 0) + c.get("time_only", 0) for label, c in evidence.items() if label != "background")
    excluded = sum(c for k, c in (evidence.get("background") or {}).items() if k != "none")
    if weak:
        doc.findings.append((
            "bad", f"{fmt(weak)} flujos attack/benign no tienen comprobado el par origen–destino declarado.",
        ))
    if excluded:
        doc.findings.append((
            "warn", f"{fmt(excluded)} flujos quedaron como background sin ser fiables como tráfico normal.",
        ))


def _events(doc: _Document, profile: dict[str, Any]) -> None:
    events = profile.get("events") or []
    if not events:
        return
    doc.section("eventos", "Evidencia por evento")
    doc.note(
        "Qué tráfico respalda cada etiqueta. «En ventana» cuenta todos los flujos activos durante el evento; "
        "«Par exacto», los asignados que usan el origen y destino declarados."
    )
    doc.table(
        "Flujos asignados a cada evento.",
        ["Evento", "Acción", "Clase", "Ventana (s)", "En ventana", "Asignados", "Par exacto",
         "Puertos destino", "Sin respuesta", "IP declaradas"],
        (
            [
                f"E{i} <code>{_cell(e.get('event_id'))}</code>",
                _cell(e.get("action")),
                _cell(e.get("kind")),
                fmt(e.get("window_s")),
                fmt(e.get("flows_in_window")),
                fmt(e.get("flows")),
                fmt(e.get("exact_pair_flows")),
                fmt(e.get("unique_dst_ports")),
                _pct(e.get("one_way_pct"), 1),
                _flag(*_IP_STATUS.get(e.get("ip_status", ""), ("warn", str(e.get("ip_status"))))),
            ]
            for i, e in enumerate(events, start=1)
        ),
        text_cols=3,
    )
    doc.table(
        "Conversaciones dominantes de cada evento, contrastadas con lo declarado.",
        ["Evento", "Declarado (origen → destino)", "Observado (origen → destino:puerto)", "Flujos"],
        (
            [
                f"E{i} {_cell(e.get('action'))}",
                f"{_cell(e.get('declared_source'))} → {_cell(e.get('declared_target'))}",
                f"{_cell(p.get('src'))} → {_cell(p.get('dst'))}:{_cell(p.get('dst_port'))}",
                fmt(p.get("flows")),
            ]
            for i, e in enumerate(events, start=1)
            for p in e.get("top_pairs") or []
        ),
        text_cols=3,
    )
    for i, event in enumerate(events, start=1):
        for note in event.get("notes") or []:
            doc.findings.append(("warn", f"E{i} ({event.get('action')}): {note}"))


def _characterisation(doc: _Document, profile: dict[str, Any]) -> None:
    doc.section("flujos", "Caracterización de los flujos")
    panels = (
        charts.histogram(profile.get("duration_histogram") or {}, "Duración del flujo")
        + charts.histogram(profile.get("packets_histogram") or {}, "Paquetes por flujo")
    )
    if panels:
        doc.figure("Distribución dentro de cada clase (cada clase suma 100 %).", f'<div class="pair">{panels}</div>')
    for key, title, head in (
        ("applications", "Aplicaciones más frecuentes según NFStream.", "Aplicación"),
        ("dst_ports", "Puertos de destino más frecuentes.", "Puerto"),
    ):
        rows = profile.get(key) or []
        if rows:
            doc.table(
                title,
                [head, "attack", "benign", "background", "Total"],
                (
                    [_cell(r.get("value"))] + [fmt(r.get(c)) for c in ("attack", "benign", "background", "total")]
                    for r in rows
                ),
            )


def _quality(doc: _Document, profile: dict[str, Any]) -> None:
    quality = profile.get("quality") or {}
    if not quality:
        return
    doc.section("calidad", "Calidad de los datos")
    by_label = ", ".join(f"{k}: {_pct(v, 1)}" for k, v in (quality.get("duplicate_pct_by_label") or {}).items())
    constant = quality.get("constant_features") or []
    doc.table(
        "Indicadores sobre las features que verá un modelo (sin identificadores ni tiempos absolutos).",
        ["Indicador", "Valor", "Lectura"],
        [
            ["Features evaluadas", fmt(quality.get("n_features")), ""],
            ["Flujos con vector de features repetido", _pct(quality.get("duplicate_pct")), escape(by_label)],
            ["Vectores presentes en más de una clase", fmt(quality.get("cross_label_vectors")),
             f"{fmt(quality.get('cross_label_flows'))} flujos que un modelo no puede separar"],
            ["Features constantes", fmt(len(constant)), _cell(", ".join(constant))],
            ["Celdas nulas", _pct(quality.get("null_cells_pct"), 3), ""],
        ],
        text_cols=3,
    )
    if quality.get("cross_label_vectors"):
        doc.findings.append((
            "warn",
            f"{fmt(quality['cross_label_flows'])} flujos tienen features idénticas a flujos de otra clase.",
        ))


def _run_report(doc: _Document, out: Path, manifest: dict[str, Any], trace: dict[str, Any]) -> None:
    stats = manifest.get("labeling_stats") or {}
    metrics = trace or manifest.get("traceability_metrics") or {}
    privacy = manifest.get("privacy_mode", "none")
    doc.sources.append("manifest.json")
    if trace:
        doc.sources.append("traceability_report.json")

    orphans = metrics.get("orphan_events_count", 0)
    conflicts = metrics.get("label_conflict_count", 0)
    total = stats.get("total_flows") or 0
    doc.summary += [
        ("Flujos extraídos", fmt(total), ""),
        ("attack / benign / background",
         " / ".join(fmt(stats.get(f"{k}_flows")) for k in ("attack", "benign", "background")), ""),
        ("Eventos con al menos un flujo", _pct(metrics.get("events_with_flow_pct"), 1),
         f"{fmt(orphans)} huérfanos de {fmt(metrics.get('total_events'))}"),
    ]
    if orphans:
        doc.findings.append(("bad", f"{orphans} evento(s) sin ningún flujo asociado."))
    if not stats.get("attack_flows"):
        doc.findings.append(("warn", "Ningún flujo quedó etiquetado como attack."))
    if conflicts:
        doc.findings.append(("warn", f"{conflicts} flujo(s) coinciden con eventos de etiqueta distinta."))
    if privacy == "none":
        doc.findings.append(("info", "Sin privacidad aplicada: la salida contiene IP reales."))

    profile = _load(out / "dataset_profile.json")
    if profile:
        doc.sources.append("dataset_profile.json")
        overview = profile.get("overview") or {}
        doc.summary += [
            ("Duración observada", f"{fmt(overview.get('span_s'), 1)} s",
             f"{fmt(overview.get('unique_ips'))} direcciones IP distintas"),
            ("Desbalance (clase mayor / menor)", f"{fmt(overview.get('imbalance_ratio'), 1)} : 1", ""),
        ]
        _composition(doc, profile)
        _evidence(doc, profile)
        _events(doc, profile)
        _characterisation(doc, profile)
        _quality(doc, profile)

    doc.section("trazabilidad", "Trazabilidad evento–flujo")
    doc.table(
        "Métricas de calidad del ground truth.",
        ["Métrica", "Valor"],
        [
            ["Flujos etiquetados", _pct(metrics.get("flows_labeled_pct"))],
            ["Flujos background", _pct(metrics.get("background_pct"))],
            ["Trazabilidad de flujos attack", _pct(metrics.get("attack_traceability_pct"))],
            ["Flujos con solape de varios eventos", fmt(metrics.get("ambiguous_overlap_count"))],
            ["Conflictos de etiqueta", fmt(conflicts)],
        ],
    )

    # Solo los io_metrics que cita el manifiesto: en la carpeta puede haber otros antiguos.
    datasets = manifest.get("datasets") or []
    measured = [(d, _load(out / d["io_metrics"])) for d in datasets if d.get("io_metrics")]
    measured = [(d, io) for d, io in measured if io]
    if measured:
        doc.section("rendimiento", "Eficiencia de almacenamiento y lectura")
        doc.note("Una sola medición por consulta: los tiempos varían entre ejecuciones y con la caché del sistema.")
        for entry, io in measured:
            doc.sources.append(entry["io_metrics"])
            doc.table(
                f"CSV frente a Parquet, {entry.get('parquet')}.",
                ["Operación", "Filas", "CSV", "Parquet", "Factor"],
                [
                    ["Tamaño en disco (MB)", "—", fmt(io.get("csv_size_mb"), 2), fmt(io.get("parquet_size_mb"), 2),
                     f"{fmt(io.get('compression_ratio'), 2)}×"],
                    ["Lectura de columnas (s)", "—", fmt(io.get("csv_read_seconds"), 4),
                     fmt(io.get("parquet_read_seconds"), 4), f"{fmt(io.get('read_speedup'), 2)}×"],
                ]
                + [
                    [_cell(q.get("description")), fmt(q.get("result_rows")), fmt(q.get("csv_seconds"), 4),
                     fmt(q.get("parquet_seconds"), 4), f"{fmt(q.get('speedup'), 2)}×"]
                    for q in io.get("analytical_queries") or []
                ],
            )
        first = measured[0][1]
        doc.summary.append((
            "Compresión / lectura (Parquet vs CSV)",
            f"{fmt(first.get('compression_ratio'), 2)}× / {fmt(first.get('read_speedup'), 2)}×", "",
        ))

    doc.section("reproducibilidad", "Reproducibilidad")
    timeouts = manifest.get("nfstream_timeouts") or {}
    doc.table(
        "Parámetros de la corrida.",
        ["Parámetro", "Valor"],
        [
            ["idle_timeout / active_timeout (s)",
             f"{_cell(timeouts.get('idle_timeout_s'))} / {_cell(timeouts.get('active_timeout_s'))}"],
            ["n_dissections", _cell(timeouts.get("n_dissections"))],
            ["Estadísticas", _cell(manifest.get("statistical_mode") or manifest.get("statistical_analysis"))],
            ["Regla de IP (--ip-match)", _cell(manifest.get("ip_match"))],
            ["Privacidad", _cell(privacy)],
            ["Datasets", _cell(", ".join(f"{d.get('parquet')} ({fmt(d.get('flow_count'))} flujos)" for d in datasets))],
        ],
    )
    hashes = manifest.get("input_sha256") or {}
    if hashes:
        doc.table(
            "Huella de los archivos de entrada.",
            ["Archivo", "SHA-256"],
            ([_cell(name), f"<code>{_cell(digest)}</code>"] for name, digest in hashes.items()),
            text_cols=2,
        )
    software = manifest.get("software") or {}
    if software:
        doc.table(
            "Entorno de ejecución.", ["Componente", "Versión"],
            ([_cell(k), _cell(v)] for k, v in software.items()),
        )


def _ml_report(doc: _Document, out: Path, features: dict[str, Any]) -> None:
    doc.sources.append("feature_manifest.json")
    split = features.get("split") or {}
    schema = features.get("schema") or {}
    doc.findings += [("warn", f"Split: {w}") for w in split.get("warnings") or []]

    doc.section("paquete-ml", "Paquete de aprendizaje automático")
    handoff = features.get("handoff_params") or {}
    doc.table(
        "Configuración del preprocesamiento (ajuste solo sobre train).",
        ["Parámetro", "Valor"],
        [
            ["Clases", _cell(features.get("classes_mode"))],
            ["Unidad de partición", _cell(split.get("split_by"))],
            ["test_size", _cell(handoff.get("test_size", split.get("test_size_requested")))],
            ["Semilla", _cell(handoff.get("seed", split.get("seed")))],
            ["Escalador", _cell(features.get("scaler"))],
            ["Filtro de evidencia", _cell((features.get("evidence_filter") or {}).get("mode"))],
            ["Flujos excluidos por evidencia",
             fmt(sum(((features.get("evidence_filter") or {}).get("excluded") or {}).values()))],
            ["Features numéricas / categóricas", f"{fmt(schema.get('n_numerical'))} / {fmt(schema.get('n_categorical'))}"],
            ["Columnas tras One-Hot", fmt(features.get("n_features_out"))],
        ],
    )

    validation = _load(out / "validation_report.json")
    if validation:
        doc.sources.append("validation_report.json")
        passed = bool(validation.get("passed"))
        summary = validation.get("summary") or {}
        doc.summary += [
            ("Validación anti-fuga", "Aprobada" if passed else "Fallida",
             f"{fmt(validation.get('n_failed'))} de {fmt(validation.get('n_checks'))} chequeos fallidos"),
            ("Flujos train / test", f"{fmt(summary.get('n_train'))} / {fmt(summary.get('n_test'))}", ""),
        ]
        if not passed:
            doc.findings.append(("bad", "La validación anti-fuga falló: no usar este paquete para entrenar."))
        doc.table(
            "Validación anti-fuga.",
            ["Chequeo", "Resultado", "Detalle"],
            (
                [
                    _cell(_CHECK_NAMES.get(c.get("name"), c.get("name"))),
                    _flag("ok", "Pasa") if c.get("passed")
                    else _flag("bad" if c.get("critical") else "warn", "Falla"),
                    _cell(c.get("detail")),
                ]
                for c in validation.get("checks") or []
            ),
            text_cols=3,
        )

    bench = _load(out / "benchmark_qa.json")
    # Un benchmark anterior al paquete actual quedó de otra corrida.
    if not bench or str(bench.get("generated_at", "")) < str(features.get("generated_at", "")):
        return
    doc.sources.append("benchmark_qa.json")
    models = {}
    for name, result in (bench.get("models") or {}).items():
        if "error" in result:
            doc.findings.append(("warn", f"Benchmark {name}: {result['error']}"))
        else:
            models[name] = result
    if not models:
        return
    doc.section("aprendibilidad", "Control de aprendibilidad")
    doc.note("Modelos ligeros para verificar que el dataset es aprendible. No constituyen un IDS.")
    doc.table(
        "Métricas globales sobre test.",
        ["Modelo", "MCC", "Balanced accuracy", "F1 macro", "ROC AUC"],
        (
            [_cell(n)] + [fmt(m.get(k), 3) for k in ("mcc", "balanced_accuracy", "f1_macro", "roc_auc")]
            for n, m in models.items()
        ),
    )
    per_class = [
        [_cell(n), _cell(label)] + [fmt(v.get(k), 3) for k in ("precision", "recall", "f1", "pr_auc")]
        + [fmt(v.get("support"))]
        for n, m in models.items()
        for label, v in (m.get("per_class") or {}).items()
    ]
    if per_class:
        doc.table("Métricas por clase (soporte = flujos de esa clase en test).",
                  ["Modelo", "Clase", "Precisión", "Recall", "F1", "PR AUC", "Soporte"], per_class, text_cols=2)
        if any(row[-1] == "0" for row in per_class):
            doc.findings.append(("bad", "Hay clases sin muestras en test: sus métricas no son interpretables."))
    for name, result in models.items():
        matrix = result.get("confusion_matrix")
        if matrix:
            doc.table(
                f"Matriz de confusión, {name} (filas: clase real; columnas: predicha).",
                ["Real \\ Predicha", *matrix["labels"]],
                ([_cell(label)] + [fmt(v) for v in row]
                 for label, row in zip(matrix["labels"], matrix["rows_true_cols_pred"])),
            )
        if result.get("top_features"):
            doc.figure(
                f"Quince features con mayor importancia en {name}. Una sola feature dominante puede indicar fuga.",
                charts.ranking([(f["feature"], f["importance"]) for f in result["top_features"]],
                               "Importancia de features"),
                legend=False,
            )


_STYLE = """
:root{color-scheme:light;--ink:#1a1a1a;--muted:#555b63;--rule:#1a1a1a;--hair:#d9d9d9;--accent:#1f3a5f}
*{box-sizing:border-box}
body{margin:0;background:#fff;color:var(--ink);font:16px/1.55 "Libertinus Serif","TeX Gyre Pagella",
"Palatino Linotype",Palatino,Georgia,serif}
main{max-width:1040px;margin:0 auto;padding:44px 32px 80px;counter-reset:section}
header{border-bottom:2px solid var(--rule);padding-bottom:14px}
h1{font-size:28px;line-height:1.25;margin:0 0 6px;font-weight:600}
.meta{color:var(--muted);margin:0;font-size:14.5px}
h2{font-size:20px;color:var(--accent);margin:44px 0 12px;border-bottom:1px solid var(--hair);padding-bottom:4px;
scroll-margin-top:12px}
h2.numbered::before{counter-increment:section;content:counter(section) ". "}
a{color:var(--accent)}
nav{display:flex;flex-wrap:wrap;gap:4px 18px;margin:16px 0;font-size:14.5px;align-items:center}
nav input{margin-left:auto;font:inherit;padding:4px 8px;border:1px solid var(--hair);border-radius:3px}
figure{margin:20px 0}
figcaption{font-size:14.5px;color:var(--muted);margin:6px 0}
figcaption b{color:var(--ink)}
.scroll{overflow-x:auto}
table{width:100%;border-collapse:collapse;font-size:14px;border-top:2px solid var(--rule);
border-bottom:2px solid var(--rule);font-variant-numeric:tabular-nums lining-nums}
th{text-align:left;font-weight:600;border-bottom:1px solid var(--rule);padding:6px 8px;vertical-align:bottom}
td{padding:5px 8px;border-bottom:1px solid var(--hair);vertical-align:top;overflow-wrap:break-word}
th.n,td.n{text-align:right}
code{font-family:"JetBrains Mono","DejaVu Sans Mono",monospace;font-size:.82em;overflow-wrap:anywhere}
.findings{padding:0;list-style:none}
.findings li{border-left:3px solid;padding:4px 12px;margin:6px 0}
.findings .bad{border-color:#a3241d}.findings .warn{border-color:#a66f00}.findings .info{border-color:#8b929b}
.flag{white-space:nowrap}.flag.ok{color:#216540}.flag.warn{color:#7d5a00}.flag.bad{color:#a3241d}
svg{width:100%;height:auto;display:block;font-family:system-ui,sans-serif}
svg text{font-size:11px;fill:var(--muted)}
svg text.series{font-size:12px;fill:var(--ink);font-weight:600}
svg .axis{stroke:#6b7280;stroke-width:1}svg .grid{stroke:#e5e5e5;stroke-width:1}
svg .window{fill:#f3e8c8}
.pair{display:grid;grid-template-columns:repeat(auto-fit,minmax(400px,1fr));gap:24px}
.legend{display:flex;gap:18px;font-size:13.5px;margin-bottom:6px}
.legend i{display:inline-block;width:11px;height:11px;margin-right:6px}
details{border-bottom:1px solid var(--hair);padding:8px 0}summary{cursor:pointer}
pre{overflow:auto;max-height:420px;font-size:12px;background:#f7f7f7;padding:12px}
@media (max-width:520px){.pair{grid-template-columns:1fr}}
@media print{nav,.appendix{display:none}main{max-width:none;padding:0}table{font-size:11px}
figure,tr{break-inside:avoid}h2{break-after:avoid}*{print-color-adjust:exact;-webkit-print-color-adjust:exact}}
"""

_SCRIPT = """
document.getElementById('q').addEventListener('input', e => {
  const q = e.target.value.toLowerCase();
  document.querySelectorAll('tbody tr').forEach(
    tr => tr.hidden = !tr.textContent.toLowerCase().includes(q));
});
"""


def build_report(output_dir: str | Path) -> Path | None:
    """Escribe ``report.html`` en ``output_dir``. Devuelve ``None`` si no hay reportes JSON."""
    out = Path(output_dir)
    manifest = _load(out / "manifest.json")
    features = _load(out / "feature_manifest.json")
    if not manifest and not features:
        return None

    doc = _Document()
    privacy = (manifest or {}).get("privacy_mode", "none")
    trace = _mask_ips(_load(out / "traceability_report.json") or {}, privacy)
    if manifest and manifest.get("traceability_metrics"):
        manifest = {**manifest, "traceability_metrics": _mask_ips(manifest["traceability_metrics"], privacy)}
    if manifest:
        _run_report(doc, out, manifest, trace)
    if features:
        _ml_report(doc, out, features)

    if manifest:
        title = f"Informe de corrida: experimento {manifest.get('experiment_id', '')}"
        subtitle = f"Corrida {manifest.get('run_id', '')} · pipeline de datos de tráfico IoT"
    else:
        title = "Informe del paquete de aprendizaje automático"
        subtitle = "Pipeline de datos de tráfico IoT"
    stamp = datetime.now().astimezone().strftime("%d-%m-%Y %H:%M %Z")
    parent = ""
    if not manifest and (out.parent / REPORT_NAME).is_file():
        parent = f' · <a href="../{REPORT_NAME}">ver informe de la corrida</a>'

    raw = ""
    for name in doc.sources:
        data = _load(out / name)
        if data is None:
            continue
        if name == "traceability_report.json":
            data = trace
        elif name == "manifest.json":
            data = manifest
        link = ""
        if privacy == "none" or name not in ("manifest.json", "traceability_report.json"):
            link = f' <a href="{escape(name)}">abrir archivo</a>'
        raw += (
            f"<details><summary><code>{escape(name)}</code></summary>{link}"
            f"<pre>{escape(json.dumps(data, indent=2, ensure_ascii=False))}</pre></details>"
        )

    summary = "".join(
        f"<tr><td>{escape(k)}</td><td class=\"n\"><b>{escape(v)}</b></td><td>{escape(n)}</td></tr>"
        for k, v, n in doc.summary
    )
    order = {"bad": 0, "warn": 1, "info": 2}
    findings = "".join(
        f'<li class="{k}">{escape(t)}</li>' for k, t in sorted(doc.findings, key=lambda f: order[f[0]])
    ) or '<li class="info">Sin advertencias automáticas.</li>'
    headings = [("resumen", "Resumen"), ("hallazgos", "Hallazgos"), *[(a, t) for a, t, _ in doc.sections]]
    nav = "".join(f'<a href="#{a}">{escape(t)}</a>' for a, t in headings)
    body = "".join(
        f'<section><h2 class="numbered" id="{a}">{escape(t)}</h2>{"".join(parts)}</section>'
        for a, t, parts in doc.sections
    )

    html = (
        '<!doctype html><html lang="es"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        f"<title>{escape(title)}</title><style>{_STYLE}</style></head><body><main>"
        f'<header><h1>{escape(title)}</h1><p class="meta">{escape(subtitle)} · generado el {escape(stamp)}{parent}</p>'
        f'</header><nav>{nav}<input id="q" type="search" placeholder="Filtrar filas" aria-label="Filtrar filas">'
        '</nav><section><h2 class="numbered" id="resumen">Resumen</h2>'
        f'<div class="scroll"><table><tbody>{summary}</tbody></table></div></section>'
        f'<section><h2 class="numbered" id="hallazgos">Hallazgos</h2><ul class="findings">{findings}</ul></section>'
        f'{body}<section class="appendix"><h2>Anexo: JSON de origen</h2>{raw}</section>'
        f"</main><script>{_SCRIPT}</script></body></html>"
    )
    path = out / REPORT_NAME
    path.write_text(html, encoding="utf-8")
    return path


def try_build_report(output_dir: str | Path) -> None:
    """Genera el informe sin hacer fallar una corrida cuyos datos ya están escritos."""
    try:
        path = build_report(output_dir)
    except Exception as exc:  # noqa: BLE001 - la vista no puede tumbar el pipeline
        logger.warning("[report] no se pudo generar %s: %s", REPORT_NAME, exc)
        return
    if path:
        logger.info("[report] %s", path)
