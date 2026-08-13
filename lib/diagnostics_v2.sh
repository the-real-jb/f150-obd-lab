#!/usr/bin/env bash

source "$F150_REPO_ROOT/lib/diagnostics.sh"

diagnostic_engine_start() {
  [[ "$ADAPTER_STATUS" == CONNECTED ]] || return 1
  diagnostic_engine_stop >/dev/null 2>&1 || true
  manifest_update_adapter >/dev/null 2>&1 || true
  local py protocol
  py="$(_diag_python)"
  protocol="$(config_get protocol)"
  coproc F150_DIAG_ENGINE {
    cd "$F150_REPO_ROOT" || exit 1
    "$py" -m f150_obd.runtime \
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

record_session_marker() {
  local marker="$1" note="${2:-}" py args
  [[ -n "${F150_SESSION_DIR:-}" && -n "$marker" ]] || return 1
  py="$(_diag_python)"
  args=(--session-dir "$F150_SESSION_DIR" --session-id "$F150_SESSION_ID" --name "$marker")
  [[ -n "$note" ]] && args+=(--note "$note")
  (cd "$F150_REPO_ROOT" && "$py" -m f150_obd.marker_cli "${args[@]}")
}
