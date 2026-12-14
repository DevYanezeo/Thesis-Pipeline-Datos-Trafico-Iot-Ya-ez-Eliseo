# Etiquetado de flujos: regla, evidencia y límites

Este documento explica por qué un flujo recibe su etiqueta y qué se puede afirmar con ella.

## 1. Qué se compara

El JSON de la orquestación declara eventos: hora de inicio, duración, tipo (`attack` o `benign`), IP de origen e IP de destino. El PCAP muestra flujos. Un flujo coincide con un evento si sus tiempos se solapan **y** sus IP son compatibles.

## 2. Niveles de evidencia (`label_evidence`)

| Valor | Significado | Qué se puede afirmar |
|---|---|---|
| `pair` | El flujo une el origen y el destino declarados | El tráfico entre esas dos máquinas ocurrió en la ventana declarada |
| `one_ip` | Solo se comprobó una IP | Una de las máquinas tuvo tráfico en la ventana, **no** que fuera el del evento |
| `time_only` | El evento no declara IP | Solo coincide la hora |
| `none` | Ningún evento coincide | No hay episodio documentado |

`pair` tampoco prueba por sí solo que el flujo sea la acción declarada: prueba quiénes y cuándo.

## 3. Modos de etiquetado (`run --ip-match`)

| Modo | Se etiqueta `attack` o `benign` si la evidencia es | El resto de las coincidencias |
|---|---|---|
| `lenient` (defecto) | `pair`, `one_ip` o `time_only` | No aplica |
| `strict` | `pair` | `flow_label = background`, con `candidate_event_id` |

`lenient` existe porque la captura puede ver una IP distinta de la declarada (NAT, VPN, otra interfaz). Su costo es que puede atribuir a un evento tráfico de un tercero. `strict` no corrige etiquetas: se niega a ponerlas sin prueba.

El ground truth conserva tres clases. No se crea una clase `unknown`; la duda se registra en `label_evidence`.

## 4. Qué llega al modelo (`preprocess-ml --evidence`)

- Un `background` con evidencia distinta de `none` **se excluye siempre**. Puede ser el ataque que no se pudo probar; usarlo como tráfico normal enseñaría a ignorarlo.
- `--evidence all` (defecto) mantiene las etiquetas `attack` y `benign` de cualquier nivel.
- `--evidence verified` mantiene solo las de nivel `pair`.
- Un paquete con una sola clase no pasa la validación.

En la TUI: casillas `ip-match strict` (formulario de corrida) y `evidence verified` (preprocesamiento).

## 5. Caso observado: corrida piloto 00

Entrada: `fixtures/upstream-run-00/metadata.json` y su PCAP (60.497 flujos).

| | `lenient` | `strict` |
|---|---|---|
| `attack` | 9.439 | 0 |
| `benign` | 986 | 0 |
| `background` | 50.072 | 60.497 (10.425 candidatos) |
| Eventos con flujo | 100 % | 0 % |
| Flujos con evidencia `pair` | 0 | 0 |

Los tres eventos declaran una IP que no aparece en ningún flujo (`192.168.1.84`, `172.19.103.156`, `192.168.1.82`). Por lo tanto **ninguna etiqueta del piloto tiene el par comprobado**.

El evento benigno `take_snapshot` merece revisión aparte. Sus 986 flujos van de `192.168.1.89` a `192.168.1.81`, a 986 puertos distintos, casi todos de 2 paquetes y con RST. Ese patrón corresponde a un escaneo de puertos, no a la toma de una imagen. La causa no está confirmada: se debe consultar a quien generó la captura qué equipo es `.89`, si la acción se ejecutó y si los horarios del JSON son correctos.

## 6. Preguntas esperables

**¿Por qué etiquetó como benigno algo que no sabe si lo es?**
En `lenient` la etiqueta significa «coincide en tiempo y en una IP con un evento benigno», y queda marcada `one_ip`. Para entrenar se usa `--evidence verified`, que la descarta.

**¿Por qué no dejar esos flujos como background?**
Porque background se usa como tráfico normal. En `strict` quedan así en el Parquet, pero marcados y excluidos del paquete ML.

**¿Qué pasa si no queda ninguna etiqueta verificada?**
Que la captura no sirve para entrenar un clasificador, y la validación lo declara. Se corrige el origen (IP y horarios del JSON o punto de captura), no la regla.

**¿La métrica «eventos con flujo asociado» mide que el etiquetado es correcto?**
No. Mide que cada evento encontró al menos un flujo según la regla usada. Se debe reportar junto con el nivel de evidencia.
