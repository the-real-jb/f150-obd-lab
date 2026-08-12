#!/usr/bin/env bash

F150_MODE="READ-ONLY"
safety_reset() { F150_MODE="READ-ONLY"; export F150_MODE; }
safety_enter_unrestricted() { F150_MODE="UNRESTRICTED"; export F150_MODE; }
safety_mode() { printf '%s\n' "$F150_MODE"; }

normalize_elm_command() { printf '%s' "$1" | tr -d '[:space:]' | tr '[:lower:]' '[:upper:]'; }

readonly_command_allowed() {
  local cmd; cmd="$(normalize_elm_command "$1")"
  case "$cmd" in
    ATI|ATDP|ATDPN|ATH0|ATH1|ATSP0|ATSP6|ATCAF0|ATCAF1|ATCFC0|ATCFC1) return 0 ;;
    03) return 0 ;;
  esac
  [[ "$cmd" =~ ^01[0-9A-F]{2}$ ]] && return 0
  [[ "$cmd" =~ ^09[0-9A-F]{2}$ ]] && return 0
  [[ "$cmd" =~ ^22[0-9A-F]{4}$ ]] && return 0
  return 1
}
