#!/usr/bin/env bash

ui_require_gum() { command -v gum >/dev/null 2>&1; }
ui_title() { gum style --border rounded --padding "0 2" --bold "F150 OBD LAB" "2004 F-150 • CAN • ELM327 Diagnostics"; }
readonly_prompt_text() { printf 'F150-OBD [READ-ONLY] > '; }
unrestricted_prompt_text() { printf 'F150-OBD [UNRESTRICTED] > '; }
ui_pause() { gum input --placeholder "Press Enter to return" >/dev/null || true; }

ui_dashboard() {
  clear; ui_title; printf '\n'
  printf '%s\n' \
    "Adapter,${ADAPTER_IDENTITY:-—}" \
    "Device,${ADAPTER_DEVICE:-—}" \
    "Host Baud,${ADAPTER_BAUD:-—}" \
    "Vehicle Protocol,${ADAPTER_PROTOCOL:-—}" \
    "Vehicle,$([[ "$ADAPTER_STATUS" == CONNECTED ]] && echo Connected || echo Disconnected)" \
    "Mode,$(safety_mode)" \
    "Session,${F150_SESSION_ID:-—}" |
    gum table --columns "Field,Value" --separator ','
}

ui_blocked() { gum style --foreground 9 --bold "BLOCKED"; printf '%s\n' "Command was NOT sent to the adapter."; }

run_backend_command() {
  local cmd="$1" py backend
  py="$(config_get python_bin)"; backend="$F150_REPO_ROOT/elm327_backend.py"
  "$py" "$backend" --port "$ADAPTER_DEVICE" --baud "$ADAPTER_BAUD" --timeout "$(config_get timeout)" --command "$cmd"
}

run_readonly_shell() {
  [[ "$ADAPTER_STATUS" == CONNECTED ]] || { gum style --foreground 9 "No verified adapter connected."; ui_pause; return; }
  safety_reset
  while true; do
    local cmd norm
    cmd="$(gum input --prompt "$(readonly_prompt_text)" --prompt.foreground 10)" || break
    [[ "$cmd" =~ ^(q|quit|exit)$ ]] && break
    [[ -z "$cmd" ]] && continue
    norm="$(normalize_elm_command "$cmd")"
    if readonly_command_allowed "$norm"; then
      log_command READ-ONLY "$norm" SENT true
      run_backend_command "$norm" || { log_event SERIAL_FAILURE "command=$norm"; adapter_reset_state; break; }
    else
      log_command READ-ONLY "$norm" BLOCKED false; ui_blocked
    fi
  done
  safety_reset
}

run_unrestricted_shell() {
  [[ "$ADAPTER_STATUS" == CONNECTED ]] || { gum style --foreground 9 "No verified adapter connected."; ui_pause; return; }
  gum confirm "Unrestricted mode can transmit state-changing commands to vehicle modules. Continue?" || return
  safety_enter_unrestricted; log_event UNRESTRICTED_SESSION_ENTER
  while true; do
    local cmd norm
    cmd="$(gum input --prompt "$(unrestricted_prompt_text)" --prompt.foreground 9)" || break
    [[ "$cmd" =~ ^(q|quit|exit)$ ]] && break
    [[ -z "$cmd" ]] && continue
    norm="$(normalize_elm_command "$cmd")"; log_command UNRESTRICTED "$norm" SENT true
    run_backend_command "$norm" || { log_event SERIAL_FAILURE "command=$norm"; adapter_reset_state; break; }
  done
  log_event UNRESTRICTED_SESSION_EXIT; safety_reset
}
