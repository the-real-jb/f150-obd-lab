#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
export F150_REPO_ROOT="$ROOT"
export XDG_CONFIG_HOME="$(mktemp -d)"
export XDG_STATE_HOME="$(mktemp -d)"
trap 'rm -rf "$XDG_CONFIG_HOME" "$XDG_STATE_HOME"' EXIT
source "$ROOT/lib/config.sh"; source "$ROOT/lib/logging.sh"; source "$ROOT/lib/safety.sh"
config_init; config_load; safety_reset
[[ "$(safety_mode)" == "READ-ONLY" ]]
readonly_command_allowed 010C
readonly_command_allowed 22114E
! readonly_command_allowed 04
! readonly_command_allowed 2F1234
config_set baud 38400
[[ "$(config_get baud)" == 38400 ]]
session_init
[[ -f "$F150_SESSION_DIR/session.log" && -f "$F150_SESSION_DIR/commands.log" ]]
log_command READ-ONLY 04 BLOCKED false
grep -q 'transmitted=false' "$F150_SESSION_DIR/commands.log"
echo "shell smoke tests: PASS"
