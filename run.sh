#!/usr/bin/env bash
# Setup venv, install deps, refresh market data, start Streamlit dashboard.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"

SKIP_REFRESH=0
for arg in "$@"; do
  case "$arg" in
    --skip-refresh) SKIP_REFRESH=1 ;;
    -h|--help)
      echo "Usage: ./run.sh [--skip-refresh]"
      echo "  --skip-refresh  Skip refresh.py and launch dashboard only"
      exit 0
      ;;
    *)
      echo "Unknown argument: $arg (try --skip-refresh)" >&2
      exit 1
      ;;
  esac
done

if command -v python >/dev/null 2>&1; then
  PY=python
elif command -v python3 >/dev/null 2>&1; then
  PY=python3
else
  echo "Python not found. Install Python 3.10+ first." >&2
  exit 1
fi

VENV_PY="$ROOT/.venv/Scripts/python"
VENV_PIP="$ROOT/.venv/Scripts/pip"
VENV_STREAMLIT="$ROOT/.venv/Scripts/streamlit"

if [[ ! -x "$VENV_PY" && -x "$ROOT/.venv/Scripts/python.exe" ]]; then
  VENV_PY="$ROOT/.venv/Scripts/python.exe"
  VENV_PIP="$ROOT/.venv/Scripts/pip.exe"
  VENV_STREAMLIT="$ROOT/.venv/Scripts/streamlit.exe"
fi

echo "==> Project: $ROOT"

if [[ ! -d "$ROOT/.venv" ]]; then
  echo "==> Creating virtualenv .venv"
  "$PY" -m venv "$ROOT/.venv"
fi

echo "==> Installing dependencies"
"$VENV_PY" -m pip install --upgrade pip -q
"$VENV_PIP" install -r requirements.txt -q

if [[ "$SKIP_REFRESH" -eq 0 ]]; then
  echo "==> Refreshing market data"
  "$VENV_PY" refresh.py
else
  echo "==> Skipping refresh (--skip-refresh)"
fi

echo "==> Dashboard: http://localhost:8501"
echo "    Stop with Ctrl+C (or run ./stop.sh from another terminal)"

# shellcheck source=stop_lib.sh
source "$ROOT/stop_lib.sh"

finish() {
  local code="${1:-0}"
  stop_dashboard 1
  exit "$code"
}

trap 'finish 130' INT TERM

"$VENV_STREAMLIT" run app.py --server.headless true &
wait "$!" || true
finish 0
