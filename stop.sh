#!/usr/bin/env bash
# Stop Streamlit dashboard processes for this project (including orphans after Ctrl+C).
set -eu

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=stop_lib.sh
source "$ROOT/stop_lib.sh"

QUIET=0
if [[ "${1:-}" == "-q" ]]; then
  QUIET=1
fi

stop_dashboard "$QUIET"
