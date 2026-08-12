#!/usr/bin/env bash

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
  log_event STARTUP "session=$F150_SESSION_ID"
}

log_event() {
  [[ -n "${F150_SESSION_DIR:-}" ]] || return 0
  printf '%s\t%s\t%s\n' "$(date -Is)" "$1" "${2:-}" >> "$F150_SESSION_DIR/session.log"
}

log_command() {
  [[ -n "${F150_SESSION_DIR:-}" ]] || return 0
  printf '%s\tmode=%s\tcommand=%s\tstatus=%s\ttransmitted=%s\n' \
    "$(date -Is)" "$1" "$2" "$3" "$4" >> "$F150_SESSION_DIR/commands.log"
}
