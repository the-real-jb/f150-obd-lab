#!/usr/bin/env bash

ADAPTER_STABLE_ID=""; ADAPTER_DEVICE=""; ADAPTER_BAUD=""; ADAPTER_IDENTITY=""; ADAPTER_PROTOCOL=""; ADAPTER_STATUS="DISCONNECTED"; ADAPTER_DISCOVERY_MENU=""

adapter_reset_state() {
  ADAPTER_STABLE_ID=""; ADAPTER_DEVICE=""; ADAPTER_BAUD=""; ADAPTER_IDENTITY=""; ADAPTER_PROTOCOL=""; ADAPTER_STATUS="DISCONNECTED"; ADAPTER_DISCOVERY_MENU=""
  safety_reset
}

adapter_discover() {
  local py backend
  py="$(config_get python_bin)"; backend="$F150_REPO_ROOT/elm327_backend.py"
  "$py" "$backend" --discover-json 2>/dev/null
}

_adapter_extract() {
  local json="$1" preferred="$2"
  "$(config_get python_bin)" -c 'import json,sys
items=json.load(sys.stdin)
pref=sys.argv[1]
valid=[x for x in items if x.get("responsive")]
sel=next((x for x in valid if pref and x.get("stable_id")==pref), None)
if sel is None and len(valid)==1: sel=valid[0]
if sel:
 print("SELECT\t%s\t%s\t%s\t%s"%(sel.get("stable_id", ""),sel.get("device", ""),sel.get("detected_baud") or "",sel.get("identity") or sel.get("description") or "ELM327"))
elif len(valid)>1:
 print("MULTI")
 for x in valid: print("ITEM\t%s\t%s\t%s\t%s"%(x.get("stable_id", ""),x.get("device", ""),x.get("detected_baud") or "",x.get("identity") or x.get("description") or "ELM327"))
else: print("NONE")' "$preferred" <<< "$json"
}

adapter_refresh_state() {
  local json parsed first
  json="$(adapter_discover)" || { adapter_reset_state; return 1; }
  parsed="$(_adapter_extract "$json" "$(config_get preferred_adapter_id)")"
  first="$(head -n1 <<< "$parsed")"
  case "$first" in
    SELECT$'\t'*)
      IFS=$'\t' read -r _ ADAPTER_STABLE_ID ADAPTER_DEVICE ADAPTER_BAUD ADAPTER_IDENTITY <<< "$first"
      local baud_cfg; baud_cfg="$(config_get baud)"
      [[ "$baud_cfg" =~ ^[0-9]+$ ]] && ADAPTER_BAUD="$baud_cfg"
      ADAPTER_STATUS="CONNECTED"
      if [[ "$(config_get preferred_adapter_id)" != "$ADAPTER_STABLE_ID" ]]; then
        config_set preferred_adapter_id "$ADAPTER_STABLE_ID"
      fi
      return 0 ;;
    MULTI) ADAPTER_DISCOVERY_MENU="$parsed"; return 2 ;;
    *) adapter_reset_state; return 1 ;;
  esac
}

adapter_choose_from_discovery() {
  local parsed="$1" choice line
  local -a labels=()
  while IFS=$'\t' read -r tag sid dev baud ident; do
    [[ "$tag" == ITEM ]] || continue
    labels+=("$ident | $dev | $sid")
  done <<< "$parsed"
  ((${#labels[@]})) || return 1
  choice="$(gum choose "${labels[@]}")" || return 1
  line="$(grep -F "ITEM" <<< "$parsed" | while IFS=$'\t' read -r tag sid dev baud ident; do [[ "$choice" == "$ident | $dev | $sid" ]] && printf '%s\t%s\t%s\t%s\n' "$sid" "$dev" "$baud" "$ident"; done)"
  IFS=$'\t' read -r ADAPTER_STABLE_ID ADAPTER_DEVICE ADAPTER_BAUD ADAPTER_IDENTITY <<< "$line"
  [[ -n "$ADAPTER_DEVICE" ]] || return 1
  ADAPTER_STATUS="CONNECTED"; safety_reset; config_set preferred_adapter_id "$ADAPTER_STABLE_ID"; log_event ADAPTER_CHANGED "device=$ADAPTER_DEVICE stable_id=$ADAPTER_STABLE_ID"
}

adapter_detect_protocol() {
  [[ "$ADAPTER_STATUS" == CONNECTED ]] || return 1
  local py backend out
  py="$(config_get python_bin)"; backend="$F150_REPO_ROOT/elm327_backend.py"
  out="$($py "$backend" --port "$ADAPTER_DEVICE" --baud "$ADAPTER_BAUD" --command ATDP 2>/dev/null)" || return 1
  ADAPTER_PROTOCOL="$($py -c 'import json,sys; print(json.load(sys.stdin).get("response", ""))' <<< "$out")"
}
