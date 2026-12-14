#!/usr/bin/env bash
# Entorno virtual del pipeline (Manjaro/Arch: no usar pip en el Python del sistema, PEP 668).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

PYTHON="${PYTHON:-/usr/bin/python3.14}"
if ! command -v "$PYTHON" >/dev/null 2>&1; then
  PYTHON=/usr/bin/python3
fi
if ! command -v "$PYTHON" >/dev/null 2>&1; then
  echo "No se encontró Python del sistema. Exporte PYTHON=/usr/bin/python3.14" >&2
  exit 1
fi

# Si `python` del PATH es Cursor, el venv enlazado hereda el intérprete equivocado.
_bad_venv() {
  [[ ! -d .venv/bin ]] && return 1
  if [[ -L .venv/bin/python ]] && readlink .venv/bin/python 2>/dev/null | grep -qi cursor; then
    return 0
  fi
  if .venv/bin/python -c "import sys; print(sys.executable)" 2>/dev/null | grep -qi cursor; then
    return 0
  fi
  return 1
}

if [[ -d .venv ]] && _bad_venv; then
  echo "Eliminando .venv inválido (intérprete enlazado a Cursor)…"
  rm -rf .venv
fi

echo "==> Creando .venv con $PYTHON (--copies)"
"$PYTHON" -m venv --copies .venv

# En Manjaro + terminal Cursor, `python -m pip` puede resolver pip del SO (PEP 668).
# Priorizamos /usr/bin para que `-m pip` use el del venv.
_venv_python() {
  printf '%s\n' "$ROOT/.venv/bin/python"
}

_venv_pip() {
  local py
  py="$(_venv_python)"
  if [[ ! -x "$py" ]]; then
    echo "No existe $py" >&2
    exit 1
  fi
  env PATH="/usr/bin:/bin:${PATH:-/usr/bin:/bin}" "$py" -m pip "$@"
}

_extras_has_horizon=0
EXTRAS="dev,ui"
for arg in "$@"; do
  case "$arg" in
    --notebook|--all)
      EXTRAS="dev,ui,notebook"
      ;;
    --horizon)
      _extras_has_horizon=1
      ;;
    --help|-h)
      echo "Uso: bash scripts/setup-venv.sh [--notebook|--all] [--horizon]"
      echo "  Por defecto instala [dev,ui]."
      echo "  --notebook / --all : Jupyter Lab para el cuaderno demo."
      echo "  --horizon          : extra scapy (horizontes first-N-packets)."
      exit 0
      ;;
  esac
done

if [[ "$_extras_has_horizon" -eq 1 ]]; then
  EXTRAS="${EXTRAS},horizon"
fi

echo "==> pip install -e \".[$EXTRAS]\" (Python del venv, no del PATH)"
_venv_pip install --upgrade pip
_venv_pip install -e ".[$EXTRAS]"

echo "==> Verificación intérprete"
if ! env PATH="/usr/bin:/bin" "$(_venv_python)" -c "import sys; assert '.venv' in sys.prefix, sys.prefix"; then
  echo "AVISO: el venv no parece aislado. Use siempre: bash scripts/pipeline-ui.sh" >&2
fi
if [[ "$_extras_has_horizon" -eq 1 ]] || [[ "$EXTRAS" == *horizon* ]]; then
  if env PATH="/usr/bin:/bin" "$(_venv_python)" -c "import scapy" 2>/dev/null; then
    env PATH="/usr/bin:/bin" "$(_venv_python)" -c "import scapy; print('scapy', scapy.__version__)"
  else
    echo "AVISO: scapy no importó; reintente: bash scripts/install-horizon.sh" >&2
  fi
fi

echo ""
echo "Listo. Elija interfaz (misma lógica del pipeline en todas):"
echo "  TUI (logs en terminal) : bash scripts/pipeline-ui.sh"
if [[ "$EXTRAS" == *notebook* ]]; then
  echo "  Jupyter (cuaderno demo): bash scripts/jupyter-demo.sh"
else
  echo "  Jupyter              : bash scripts/setup-venv.sh --notebook  # y luego jupyter-demo.sh"
fi
echo "  CLI                  : source .venv/bin/activate && python -m pipeline run ..."