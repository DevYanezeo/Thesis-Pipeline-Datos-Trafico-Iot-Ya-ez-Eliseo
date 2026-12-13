# Registro de decisiones y su efecto en la memoria

Cada decisión indica qué cambió, por qué y qué parte de la memoria queda desactualizada. La numeración sigue a DEC-001…DEC-007, ya usadas antes.

- Las líneas citadas corresponden a los `.tex` de `tesis_usach_Eliseo_Yañez/chapters/` al **11-12-2026**; pueden moverse al editar.
- `[ ]` = falta corregir en la memoria. Marcar `[x]` al hacerlo.
- Los cambios de DEC-008 a DEC-013 quedaron en commit el 13-12-2026.

## Resumen

| ID | Fecha | Decisión | Efecto en la memoria |
|---|---|---|---|
| DEC-008 | 10-12-2026 | Informe `report.html` y `dataset_profile.json` | Agregar |
| DEC-009 | 11-12-2026 | Evidencia por flujo y `--ip-match` | **Alto** |
| DEC-010 | 11-12-2026 | Validación exige al menos dos clases | Menor |
| DEC-011 | 11-12-2026 | Eliminar `mitre_label` y `event_kind` del Parquet | Menor |
| DEC-012 | 11-12-2026 | Contadores del pipeline fuera de las features (spec 1.1) | Medio |
| DEC-013 | 11-12-2026 | Horizonte N medido por NFStream | **Alto** |

---

## DEC-008 — Informe legible y perfil del dataset (10-12-2026)

**Contexto.** Los resultados solo estaban en JSON, difíciles de revisar.

**Decisión.** `run` y `preprocess-ml` generan `report.html`; `run` genera además `dataset_profile.json`. Subcomando nuevo `report --dir`. El manifiesto guarda SHA-256 de las entradas y versiones de software. El benchmark de QA agrega métricas por clase, matriz de confusión e importancia de features.

**Memoria.**
- [ ] Cap. 3: agregar módulos `report_html`, `report_charts` y `dataset_profile` a la tabla de módulos (cerca de la línea 620).
- [ ] Cap. 4: documentar los dos artefactos nuevos (cerca de la línea 289) y el subcomando `report`.

## DEC-009 — Evidencia por flujo y modo `--ip-match` (11-12-2026)

**Contexto.** Si solo una IP declarada aparecía en la captura, la etiqueta se asignaba igual y no quedaba registrado.

**Decisión.** Columnas `label_evidence` y `candidate_event_id`. `--ip-match lenient|strict` (por defecto `lenient`). `preprocess-ml --evidence all|verified`. Un `background` con evidencia parcial nunca entra al ML. Detalle en [`ETIQUETADO.md`](ETIQUETADO.md).

**Hallazgo en el piloto 00.** Ningún flujo etiquetado tiene comprobado el par origen–destino: 9.439 `attack` y 986 `benign` son todos `one_ip`. Los 986 `benign` tienen patrón de escaneo de puertos (causa sin confirmar).

**Memoria.**
- [ ] Cap. 3, líneas 306–323: la regla de IP sigue vigente como `lenient`; agregar niveles de evidencia y `strict`.
- [ ] Cap. 5, líneas 107–152 y 297: «100 % de eventos con flujo» y RNF-03 no demuestran que las etiquetas sean correctas.
- [ ] Cap. 5, líneas 120–121 y 142: cifras 9.439 / 986 / 10.425 deben ir con su nivel de evidencia.
- [ ] Cap. 6, líneas 25 y 61: revisar «cumplido» y «sin huérfanos».
- [ ] Consultar a quien generó la captura 00 antes de cerrar estas correcciones.

**Pendiente de decidir.** Si `strict` pasa a ser el valor por defecto.

## DEC-010 — La validación exige dos clases (11-12-2026)

**Contexto.** Un paquete con solo `background` aprobaba la validación.

**Decisión.** Chequeo crítico `at_least_two_classes`.

**Memoria.**
- [ ] Actualizar donde se enumeren los chequeos del paquete ML.

## DEC-011 — Columnas redundantes (11-12-2026)

**Decisión.** Se dejan de generar `event_kind` (repetía `flow_label`) y `mitre_label` (copiaba `event_action`; no contenía información MITRE). `event_kind` sigue existiendo en la entrada JSON y `mitre_ref` se conserva.

**Memoria.** No se encontró mención de estas columnas de salida en los capítulos.
- [ ] Revisar diagramas de clases o tablas de esquema que las listen.

## DEC-012 — Contadores del pipeline fuera del ML (11-12-2026)

**Contexto.** `original_flow_packet_count` y `used_packet_count` entraban como features. En un horizonte N, el primero revelaba el largo total del flujo.

**Decisión.** Se excluyen. `SPEC_VERSION` pasa a 1.1. Chequeo `no_pipeline_count_features`.

**Memoria.**
- [ ] Si se menciona el esquema v1 o la lista de exclusiones, actualizar a 1.1.
- [ ] Toda métrica de modelo obtenida con la versión 1.0 debe repetirse.

## DEC-013 — Horizonte N medido por NFStream (11-12-2026)

**Contexto.** En este repositorio, `flows_nN` solo recalculaba paquetes, bytes, inicio, fin y duración. El resto conservaba el flujo completo (por ejemplo, 806 paquetes entre ambos sentidos con N=4). La memoria describe el recálculo de desviaciones y banderas, que existe en el repositorio anterior (`Thesis-EY`) pero no estaba en este.

**Decisión.** Un plugin de NFStream (`horizon.py`) toma **todas** las estadísticas hasta el paquete N. Se elimina el recálculo con Scapy y la estimación por proporción. `preprocess-ml` rechaza datasets con conteos mayores que N.

**Memoria.**
- [ ] Cap. 3, líneas 331–332: reescribir el recálculo; ya no hay emparejamiento por 5-tupla ni *fallback*.
- [ ] Cap. 3, líneas 620–622: `early_packets` ya no usa Scapy; agregar `horizon`.
- [ ] Cap. 4, líneas 101, 109 y 208: quitar Scapy y *fallback*.
- [ ] Cap. 5, línea 160: reescribir. Línea 230: la suite ya no prueba el método antiguo.
- [ ] Cap. 5, línea 157: regenerar las variantes N = 5, 10, 20.
- [ ] Cap. 6, líneas 44 y 55: la limitación del *fallback* y su trabajo futuro ya no aplican.

---

## Diferencias entre la memoria y el código detectadas en la revisión

No provienen de las decisiones anteriores. Hay que corregir el texto o el código.

| Estado | Memoria dice | El código hace |
|---|---|---|
| [ ] | Cap. 4, línea 124: `--benchmark` entrena Isolation Forest y reporta AUC-PR, F1 y FPR sobre tráfico normal | Entrena Random Forest y regresión logística supervisados. Isolation Forest está solo en el notebook |
| [ ] | Cap. 4, línea 295: partición temporal por defecto | El defecto es `episode` (CLI y TUI) |
| [ ] | Cap. 4, línea 101: el manifiesto reporta el porcentaje de duplicados | El manifiesto no lo reporta. Está en `dataset_profile.json` desde DEC-008, calculado sobre las features |
| [ ] | Cap. 5, línea 237: subcomando `convert-metadata` | No existe; hay `run`, `preprocess-ml`, `report` y `ui` |
| [ ] | Cap. 4 (líneas 174, 209) y Cap. 5 (230, 298): 78 pruebas | 151 pasan al 11-12-2026 |
| [ ] | Cap. 5, líneas 202–203: 10,78× de compresión y 38,15× de lectura (WSL) | En Linux nativo la lectura ha variado entre 2,6× y 12× según la ejecución; compresión cerca de 13×. Medir con repeticiones |

## Cómo agregar una entrada

Número siguiente, fecha, contexto, decisión y lista `[ ]` de lugares de la memoria afectados. Si no afecta a la memoria, decirlo.
