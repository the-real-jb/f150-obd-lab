#!/usr/bin/env bash

_manifest_python() {
  if declare -F config_get >/dev/null 2>&1; then
    config_get python_bin 2>/dev/null || printf '%s\n' python3
  else
    printf '%s\n' python3
  fi
}

manifest_init() {
  [[ -n "${F150_SESSION_DIR:-}" && -n "${F150_REPO_ROOT:-}" ]] || return 0
  local py
  py="$(_manifest_python)"
  (cd "$F150_REPO_ROOT" && "$py" -m f150_obd.manifest_cli init \
    --session-dir "$F150_SESSION_DIR" \
    --session-id "$F150_SESSION_ID" \
    --repo-root "$F150_REPO_ROOT") >/dev/null 2>&1 || true
}

manifest_update_adapter() {
  [[ -n "${F150_SESSION_DIR:-}" && -n "${F150_REPO_ROOT:-}" ]] || return 0
  local py args=()
  py="$(_manifest_python)"
  [[ -n "${ADAPTER_IDENTITY:-}" ]] && args+=(--adapter-identity "$ADAPTER_IDENTITY")
  [[ -n "${ADAPTER_STABLE_ID:-}" ]] && args+=(--adapter-stable-id "$ADAPTER_STABLE_ID")
  [[ -n "${ADAPTER_DEVICE:-}" ]] && args+=(--adapter-device "$ADAPTER_DEVICE")
  [[ -n "${ADAPTER_BAUD:-}" ]] && args+=(--host-baud "$ADAPTER_BAUD")
  [[ -n "${ADAPTER_PROTOCOL:-}" ]] && args+=(--vehicle-protocol "$ADAPTER_PROTOCOL")
  (cd "$F150_REPO_ROOT" && "$py" -m f150_obd.manifest_cli update \
    --session-dir "$F150_SESSION_DIR" \
    --session-id "$F150_SESSION_ID" \
    --repo-root "$F150_REPO_ROOT" "${args[@]}") >/dev/null 2>&1 || true
}

manifest_finalize() {
  [[ -n "${F150_SESSION_DIR:-}" && -n "${F150_REPO_ROOT:-}" ]] || return 0
  local py
  py="$(_manifest_python)"
  (cd "$F150_REPO_ROOT" && "$py" -m f150_obd.manifest_cli finalize \
    --session-dir "$F150_SESSION_DIR" \
    --session-id "$F150_SESSION_ID" \
    --repo-root "$F150_REPO_ROOT") >/dev/null 2>&1 || true
}

session_init() {
  local root="${1:-${F150_STATE_ROOT:-${XDG_STATE_HOME:-$HOME/.local/state}/f150-obd}}"
  local base sessions candidate n=0
  sessions="$root/sessions"; mkdir -p "$sessions"
  base="$(date +%Y-%m-%d_%H%M%S)"; candidate="$sessions/$base"
  while [[ -e "$candidate" ]]; do n=$((n+1)); candidate="$sessions/${base}_$n"; done
  mkdir -p "$candidate"
  export F150_SESSION_DIR="$candidate"
  export F150_SESSION_ID="$(basename "$candidate")"
  : > "$candidate/session.log"; : > "$candidate/commands.log"
  manifest_init
  log_event STARTUP "session=$F150_SESSION_ID"
}

log_event() {
  [[ -n "${F150_SESSION_DIR:-}" ]] || return 0
  printf '%s\t%s\t%s\n' "$(date -Is)" "$1" "${2:-}" >> "$F150_SESSION_DIR/session.log"
  [[ "$1" == SHUTDOWN ]] && manifest_finalize
}

log_command() {
  [[ -n "${F150_SESSION_DIR:-}" ]] || return 0
  printf '%s\tmode=%s\tcommand=%s\tstatus=%s\ttransmitted=%s\n' \
    "$(date -Is)" "$1" "$2" "$3" "$4" >> "$F150_SESSION_DIR/commands.log"
}
