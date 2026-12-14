#!/usr/bin/env bash
# Instala scapy (extra [horizon]) en el venv sin que el PATH de Cursor mande a PEP 668.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
PY="$ROOT/.venv/bin/python"
if [[ ! -x "$PY" ]]; then
  echo "No existe $PY. Ejecute: PYTHON=/usr/bin/python3.14 bash scripts/setup-venv.sh" >&2
  exit 1
fi
exec env PATH="/usr/bin:/bin:${PATH:-/usr/bin:/bin}" "$PY" -m pip install -e ".[horizon]"