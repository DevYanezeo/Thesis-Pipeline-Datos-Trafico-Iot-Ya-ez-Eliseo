# Plan: integrar los cambios y validar las etiquetas

Fecha: 13-12-2026.

## 1. Integrar el trabajo con gitflow

`main` es lo publicado y `develop` la integración. Cada tema va en su rama y **el autor aprueba cada merge**.

Las ramas están encadenadas y se integran en este orden:

| # | Rama | Contenido |
|---|---|---|
| 1 | `feature/nucleo-etiquetado-horizonte-reportes` | DEC-008 a DEC-013, pruebas y scripts |
| 2 | `feature/tui-retro` | Consola TUI (depende de la 1) |
| 3 | `docs/decisiones-y-plan` | README, guías, decisiones y este plan |

- [x] Aprobar el push de `develop` y las tres ramas (el repositorio es público).
- [x] Aprobar merge 1, 2 y 3 hacia `develop`, con `--no-ff`.
- [ ] Crear `release/1.1.0`, actualizar la versión en `pyproject.toml` y correr las pruebas.
- [ ] Aprobar el merge a `main`, crear el tag `v1.1.0` y devolver el release a `develop`.

Desde ahí, cada cambio sale de `develop` en una rama propia.

## 2. Validar las etiquetas de la corrida 00

### Punto de partida

El PCAP usado coincide en SHA-256 con el declarado en `metadata.json`.

| IP | Rol en el JSON | Flujos donde aparece (de 60.497) |
|---|---|---|
| `192.168.1.89` | No declarada | 60.489 |
| `192.168.1.81` | Objetivo | 60.367 |
| `192.168.1.93` | Atacante | 1 |
| `192.168.1.84` | Atacante | 0 |
| `192.168.1.82` | Objetivo | 0 |
| `172.19.103.156` | Atacante | 0 |

Hipótesis sin confirmar: `.89` es el equipo que ejecutó las acciones y el JSON declara otras IP.

### Pasos

- [ ] 2.1 Preguntar a quien generó la captura: qué equipo es `.89`; desde dónde se lanzó cada uno de los tres eventos; qué son `.84`, `172.19.103.156` y `.82`; desde qué equipo e interfaz se capturó; si `take_snapshot` se ejecutó.
- [ ] 2.2 Contrastar con el PCAP: por cada evento, pares de IP, puertos, banderas TCP y tasa dentro de su ventana. Comprobar también el desfase horario.
- [ ] 2.3 Decidir según el resultado:
  - **Las IP del JSON están mal y hay respaldo de las correctas:** corregir una copia del JSON, conservar el original y registrar el motivo en `DECISIONES.md`.
  - **No hay respaldo:** la corrida 00 queda como prueba de funcionamiento, sin valor como ground truth.
- [ ] 2.4 Repetir `run` con `--ip-match lenient` y `strict`, y `preprocess-ml --evidence verified`.
- [ ] 2.5 Decidir si `strict` pasa a ser el valor por defecto.
- [ ] 2.6 Si no hay etiquetas verificables, capturar una corrida nueva y comprobar antes que las IP declaradas aparezcan en el PCAP.
- [ ] 2.7 Actualizar en la memoria los puntos de DEC-009.

**Regla:** no se ajustan las IP del JSON solo para que las etiquetas calcen. Toda corrección necesita una fuente independiente de la captura.

**Listo cuando:** cada etiqueta usada en la memoria tiene su nivel de evidencia declarado y una fuente que la respalda.
