#!/usr/bin/env bash

F150_ENGINE_PID=""
F150_ENGINE_IN=""
F150_ENGINE_OUT=""

_diag_python() { config_get python_bin; }

diagnostic_engine_start() {
  [[ "$ADAPTER_STATUS" == CONNECTED ]] || return 1
  diagnostic_engine_stop >/dev/null 2>&1 || true
  local py protocol
  py="$(_diag_python)"
  protocol="$(config_get protocol)"
  coproc F150_DIAG_ENGINE {
    cd "$F150_REPO_ROOT" || exit 1
    "$py" -m f150_obd.server \
      --serve-jsonl \
      --port "$ADAPTER_DEVICE" \
      --baud "$ADAPTER_BAUD" \
      --timeout "$(config_get timeout)" \
      --protocol "$protocol" \
      --session-dir "$F150_SESSION_DIR" \
      --session-id "$F150_SESSION_ID"
  }
  F150_ENGINE_PID="$F150_DIAG_ENGINE_PID"
  F150_ENGINE_OUT="${F150_DIAG_ENGINE[0]}"
  F150_ENGINE_IN="${F150_DIAG_ENGINE[1]}"
}

diagnostic_engine_stop() {
  if [[ -n "${F150_ENGINE_IN:-}" ]]; then
    printf '%s\n' '{"op":"shutdown"}' >&"$F150_ENGINE_IN" 2>/dev/null || true
  fi
  if [[ -n "${F150_ENGINE_PID:-}" ]]; then
    wait "$F150_ENGINE_PID" 2>/dev/null || true
  fi
  F150_ENGINE_PID=""; F150_ENGINE_IN=""; F150_ENGINE_OUT=""
}

diagnostic_engine_request() {
  local request="$1" response
  [[ -n "${F150_ENGINE_IN:-}" && -n "${F150_ENGINE_OUT:-}" ]] || diagnostic_engine_start || return 1
  printf '%s\n' "$request" >&"$F150_ENGINE_IN" || return 1
  IFS= read -r response <&"$F150_ENGINE_OUT" || return 1
  printf '%s\n' "$response"
}

format_semantic_result() {
  local py
  py="$(_diag_python)"
  (cd "$F150_REPO_ROOT" && "$py" -m f150_obd.ui_bridge result)
}

run_readonly_shell() {
  [[ "$ADAPTER_STATUS" == CONNECTED ]] || { gum style --foreground 9 "No verified adapter connected."; ui_pause; return; }
  safety_reset
  diagnostic_engine_start || { gum style --foreground 9 "Could not start persistent diagnostic engine."; ui_pause; return; }
  local cmd norm request response
  while true; do
    cmd="$(gum input --prompt "$(readonly_prompt_text)" --prompt.foreground 10)" || break
    [[ "$cmd" =~ ^(q|quit|exit)$ ]] && break
    [[ -z "$cmd" ]] && continue
    norm="$(normalize_elm_command "$cmd")"
    if readonly_command_allowed "$norm"; then
      log_command READ-ONLY "$norm" SENT true
      request="$(printf '{"op":"query","command":"%s","interpret":true}' "$norm")"
      if response="$(diagnostic_engine_request "$request")"; then
        printf '%s\n' "$response" | format_semantic_result
      else
        log_event SERIAL_FAILURE "command=$norm"
        adapter_reset_state
        break
      fi
    else
      log_command READ-ONLY "$norm" BLOCKED false
      ui_blocked
    fi
  done
  diagnostic_engine_stop
  safety_reset
}

live_powertrain_dashboard() {
  [[ "$ADAPTER_STATUS" == CONNECTED ]] || { gum style --foreground 9 "No verified adapter connected."; ui_pause; return; }
  diagnostic_engine_start || { gum style --foreground 9 "Could not start diagnostic engine."; ui_pause; return; }
  local discovery snapshot csv key="" py
  py="$(_diag_python)"
  discovery="$(diagnostic_engine_request '{"op":"discover_pids"}')" || { diagnostic_engine_stop; ui_pause; return; }
  trap 'diagnostic_engine_stop; safety_reset' INT TERM
  while [[ "$key" != "q" && "$key" != "Q" ]]; do
    snapshot="$(diagnostic_engine_request '{"op":"snapshot"}')" || break
    csv="$(printf '%s\n' "$snapshot" | (cd "$F150_REPO_ROOT" && "$py" -m f150_obd.ui_bridge snapshot-csv))"
    clear
    ui_title
    printf '\n'
    gum style --bold "POWERTRAIN LIVE" "Press q to return"
    printf '%s\n' "$csv" | gum table --separator ','
    key=""
    IFS= read -rsn1 -t 0.05 key || true
  done
  trap - INT TERM
  diagnostic_engine_stop
  safety_reset
}

clear_emission_dtcs_flow() {
  [[ "$ADAPTER_STATUS" == CONNECTED ]] || { gum style --foreground 9 "No verified adapter connected."; ui_pause; return; }
  diagnostic_engine_start || { gum style --foreground 9 "Could not start diagnostic engine."; ui_pause; return; }

  local dtcs rpm response py
  py="$(_diag_python)"
  dtcs="$(diagnostic_engine_request '{"op":"query","command":"03","interpret":true}')" || { diagnostic_engine_stop; return; }
  rpm="$(diagnostic_engine_request '{"op":"query","command":"010C","interpret":true}')" || { diagnostic_engine_stop; return; }

  clear
  gum style --border rounded --padding "0 2" --bold "CLEAR EMISSION DTCs — GUARDED MAINTENANCE"
  printf '\nCurrent stored-code read:\n'
  printf '%s\n' "$dtcs" | (cd "$F150_REPO_ROOT" && "$py" -m f150_obd.ui_bridge result)
  printf '\nEngine-state interlock:\n'
  printf '%s\n' "$rpm" | (cd "$F150_REPO_ROOT" && "$py" -m f150_obd.ui_bridge result)
  printf '\n'
  gum style --foreground 11 "Before Mode 04 is sent, the tool will preserve stored DTCs, available freeze-frame reads, readiness/monitor status, and fuel trims. Clearing diagnostic information can reset readiness/freeze-frame/adaptive diagnostic data. Engine RPM must be 0."
  printf '\n'
  if ! gum confirm "Capture diagnostic state and clear emission DTC information?"; then
    diagnostic_engine_stop
    safety_reset
    return
  fi

  log_event MAINTENANCE_REQUEST "action=clear_emission_dtcs"
  response="$(diagnostic_engine_request '{"op":"clear_emission_dtcs","confirmed":true}')" || {
    log_event SERIAL_FAILURE "command=guarded_mode04"
    diagnostic_engine_stop
    safety_reset
    ui_pause
    return
  }
  printf '\n%s\n' "$response" | (cd "$F150_REPO_ROOT" && "$py" -m f150_obd.ui_bridge maintenance)
  log_event MAINTENANCE_RESULT "action=clear_emission_dtcs response=$response"
  diagnostic_engine_stop
  safety_reset
  ui_pause
}

maintenance_menu() {
  local choice
  choice="$(gum choose "Read Stored DTCs" "Clear Emission DTCs (Guarded)" "Back")" || return
  case "$choice" in
    "Read Stored DTCs")
      diagnostic_engine_start || return
      diagnostic_engine_request '{"op":"query","command":"03","interpret":true}' | format_semantic_result
      diagnostic_engine_stop
      ui_pause
      ;;
    "Clear Emission DTCs (Guarded)") clear_emission_dtcs_flow ;;
  esac
}
