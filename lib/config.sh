#!/usr/bin/env bash

CONFIG_KEYS=(preferred_adapter_id baud timeout protocol log_dir python_bin probe_path)
declare -gA F150_CONFIG=()

config_init() {
  local repo_root="${F150_REPO_ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}"
  export F150_CONFIG_HOME="${XDG_CONFIG_HOME:-$HOME/.config}/f150-obd"
  export F150_CONFIG_FILE="$F150_CONFIG_HOME/config"
  export F150_STATE_ROOT="${XDG_STATE_HOME:-$HOME/.local/state}/f150-obd"
  mkdir -p "$F150_CONFIG_HOME" "$F150_STATE_ROOT"
  F150_CONFIG=(
    [preferred_adapter_id]=""
    [baud]="auto"
    [timeout]="2.5"
    [protocol]="auto"
    [log_dir]="$F150_STATE_ROOT"
    [python_bin]="python3"
    [probe_path]="$repo_root/elm327_probe.py"
  )
}

_config_key_allowed() {
  local key="$1" k
  for k in "${CONFIG_KEYS[@]}"; do [[ "$key" == "$k" ]] && return 0; done
  return 1
}

config_load() {
  [[ -f "$F150_CONFIG_FILE" ]] || return 0
  local key value
  while IFS='=' read -r key value; do
    [[ -z "$key" || "$key" == \#* ]] && continue
    _config_key_allowed "$key" || continue
    F150_CONFIG["$key"]="$value"
  done < "$F150_CONFIG_FILE"
}

config_get() { printf '%s\n' "${F150_CONFIG[$1]-}"; }

config_set() {
  local key="$1" value="$2"
  _config_key_allowed "$key" || return 2
  F150_CONFIG["$key"]="$value"
  : > "$F150_CONFIG_FILE"
  local k
  for k in "${CONFIG_KEYS[@]}"; do printf '%s=%s\n' "$k" "${F150_CONFIG[$k]}" >> "$F150_CONFIG_FILE"; done
}
