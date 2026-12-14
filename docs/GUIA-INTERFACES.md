# Guía de interfaces — mismo pipeline, dos formas de mirarlo

El **núcleo** es único: `python -m pipeline run | preprocess-ml`.  
Las interfaces solo cambian **cómo se lanzan los comandos** y **cómo se ven los resultados**.

## ¿Quién usa qué?

| Perfil | Preferencia | Herramienta | Qué obtiene |
|--------|-------------|-------------|-------------|
| Seminarista, docente, demostración | Ver paso a paso en navegador, tablas y gráficos | **Jupyter** — `notebooks/pipeline_demo.ipynb` | Celdas con configuración, salida de corrida, lectura de Parquet, manifiesto, trazabilidad, handoff ML y PoC corta |
| Operador técnico, depuración de corridas | Logs en vivo, filtro por etapa/nivel, búsqueda | **TUI** — `python -m pipeline ui` | Formularios + consola (inspirada en local-architecture) |
| Automatización, CI, scripts | Terminal sin UI | **CLI** | Mismos flags que siempre; salida en stdout |

No hay que elegir una sola: **una persona puede usar Jupyter** para revisar el dataset y **otra la TUI** para monitorear una corrida larga con NFStream.

## Instalación (una sola vez)

```bash
bash scripts/setup-venv.sh --all   # dev + TUI + Jupyter
```

Solo TUI (sin Jupyter):

```bash
bash scripts/setup-venv.sh
```

## Arranque rápido

```bash
# Jupyter — cuaderno guiado
bash scripts/jupyter-demo.sh

# TUI — consola con logs (español por defecto)
bash scripts/pipeline-ui.sh

# TUI en inglés al arrancar
bash scripts/pipeline-ui.sh --lang en
# o sin tocar el comando:
PIPELINE_UI_LANG=en bash scripts/pipeline-ui.sh
```

Ambos scripts usan `.venv/bin/python` (importante en Manjaro si `python` del PATH apunta a Cursor).

## Jupyter: qué ver y qué editar

- Abrir `notebooks/pipeline_demo.ipynb`.
- Celda de configuración: rutas PCAP/JSON/salida, `RUN_PIPELINE`, timeouts, split.
- Variables de entorno opcionales: `PIPELINE_PCAP`, `PIPELINE_METADATA`, `PIPELINE_OUTPUT`.
- El cuaderno llama la CLI con `subprocess`; no reimplementa ingesta/etiquetado.

## TUI: qué ver

Interfaz alineada con el **retro TUI** de `local-architecture` (Bubble Tea): barra superior tipo breadcrumb, secciones `──┤ TÍTULO ├`, menú por cursor `▸` y footer con atajos.

- Menú → formulario → consola en vivo.
- **Menú principal:** `↑↓` mover, `⏎` o `1-3` elegir comando; cada fila muestra descripción en dim (como `menu.Render` en Go).
- **Idioma:** al iniciar use `--lang es|en` o `PIPELINE_UI_LANG`; en pantalla, indicador **ES·EN** y **`Ctrl+E`** / **`Ctrl+N`** para cambiar sin reiniciar.
- **Salir / volver:** `q salir` o `esc volver` en la misma barra superior (texto según idioma).
- **Formularios:** rutas/números en `Input`; booleanos con `␣` en fila `[x]`; privacidad/split/scaler con `↑↓` + `⏎` en lista (sin `Select`); `ctrl+s` ejecutar, `esc` menú.
- **Ayuda por campo:** tooltip al enfocar (equivalente CLI `--pcap`, `--full`, etc.).
- **Consola:** top bar `MENU ▸ CONSOLE`, secciones PIPELINE / LOGS, vista Jenkins de etapas y panel de logs.
- Teclas consola: `l` nivel, `/` buscar, `␣`/`a`/`⏎` por etapa, `?` ayuda, `q` menú (corrida terminada).

## Cuándo no usar la interfaz gráfica

- Pipelines en cron, GitHub Actions o WSL sin terminal interactiva → **CLI** directa.
- NFStream en servidor sin pantalla → **CLI**; la TUI no cancela extracción en curso.

## Tests de la TUI (regresión UI)

Sin PCAP ni NFStream: validan buffer de logs, progreso por etapas, tema/markup, i18n, rutas por defecto y (con el extra `ui`) montaje Textual headless.

```bash
# venv con dev + ui (textual)
bash scripts/setup-venv.sh
.venv/bin/python -m pip install -e ".[dev,ui]"

.venv/bin/python -m pytest tests/test_ui_*.py -q
```

Los tests `test_ui_app_smoke.py` se omiten si `textual` no está instalado (`pytest.importorskip`).

## Referencias

- Arquitectura: [`ARCHITECTURE.md`](ARCHITECTURE.md)
- ML handoff: [`GUIA-PRUEBAS-ML.md`](GUIA-PRUEBAS-ML.md)
- README: sección requisitos y problemas de venv en Manjaro