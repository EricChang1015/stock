#!/usr/bin/env bash
# Shared helpers to force-stop Streamlit on Windows (Git Bash / WSL).

stop_pid_force() {
  local pid="${1//$'\r'/}"
  [[ -z "$pid" || "$pid" == "0" ]] && return 1

  if command -v taskkill >/dev/null 2>&1; then
    taskkill //F //T //PID "$pid" >/dev/null 2>&1 && return 0
  fi
  for taskkill_bin in /c/Windows/System32/taskkill.exe /mnt/c/Windows/System32/taskkill.exe; do
    if [[ -x "$taskkill_bin" ]]; then
      "$taskkill_bin" /F /T /PID "$pid" >/dev/null 2>&1 && return 0
    fi
  done
  if command -v cmd.exe >/dev/null 2>&1; then
    cmd.exe /c "taskkill /F /T /PID $pid" >/dev/null 2>&1 && return 0
  fi
  if kill -0 "$pid" 2>/dev/null; then
    kill -KILL "$pid" 2>/dev/null || true
    return 0
  fi
  return 1
}

dashboard_listener_pids() {
  local port="${1:-8501}"
  local netstat_bin=""
  for candidate in /c/Windows/System32/netstat.exe /mnt/c/Windows/System32/netstat.exe; do
    if [[ -x "$candidate" ]]; then
      netstat_bin="$candidate"
      break
    fi
  done

  if [[ -n "$netstat_bin" ]]; then
    "$netstat_bin" -ano 2>/dev/null | tr -d '\r' | awk -v port=":$port" '$0 ~ port && /LISTENING/ {print $NF}' | sort -u
  elif command -v cmd.exe >/dev/null 2>&1; then
    cmd.exe /c "netstat -ano" 2>/dev/null | tr -d '\r' | awk -v port=":$port" '$0 ~ port && /LISTENING/ {print $NF}' | sort -u
  fi
}

stop_dashboard() {
  local quiet="${1:-0}"
  local stopped=0
  local pid

  while read -r pid; do
    if stop_pid_force "$pid"; then
      [[ "$quiet" -eq 0 ]] && echo "Stopped PID $pid"
      stopped=1
    fi
  done < <(dashboard_listener_pids 8501)

  if [[ "$stopped" -eq 0 && "$quiet" -eq 0 ]]; then
    echo "No running dashboard found on port 8501."
  fi
}
