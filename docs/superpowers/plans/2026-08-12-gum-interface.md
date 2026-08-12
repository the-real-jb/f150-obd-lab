# F150 OBD Gum Interface Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the v0.1 Gum/Bash dashboard around `elm327_probe.py`, with dynamic adapter discovery, read-only-by-default ELM shell behavior, unrestricted mode confirmation, configuration, and session logging.

**Architecture:** Keep serial/ELM transport logic in Python and make Bash/Gum responsible for orchestration and presentation. Bash libraries are split by responsibility (`ui`, `config`, `logging`, `safety`, `adapter`), while the Python backend gains machine-readable adapter discovery and a command-mode suitable for the interactive shells.

**Tech Stack:** Bash 5+, Charmbracelet Gum, Python 3, PySerial, pytest, Bats-core.

## Global Constraints

- Ubuntu/Linux target.
- Read-only is the default and fail-safe runtime state.
- Unrestricted state is never persisted.
- Prompt only is green in read-only mode and red in unrestricted mode; normal ELM output retains terminal defaults.
- Adapter identity must be dynamic; prefer stable `/dev/serial/by-id/*` identity over `/dev/ttyUSB*` or `/dev/ttyACM*` names.
- A read-only command that is not explicitly allowlisted must be blocked before serial transmission.
- Adapter change, reconnect, config reload, unrestricted-shell exit, and unexpected shell failure reset runtime mode to read-only.
- Bash must not reimplement ELM serial transport already owned by Python.

---

## File Map

- `bin/f150-obd` — executable entrypoint, runtime state, dashboard loop, action dispatch.
- `lib/ui.sh` — Gum rendering, menus, prompt styling, messages.
- `lib/config.sh` — safe key/value XDG config parser and writer; never sources config as shell code.
- `lib/logging.sh` — session directory creation, event log, command audit log.
- `lib/safety.sh` — read-only/unrestricted runtime state and allowlist validation.
- `lib/adapter.sh` — invokes Python discovery/probe actions and translates JSON into shell runtime state.
- `config/readonly.allowlist` — exact AT commands/pattern families approved for read-only mode.
- `elm327_probe.py` — extend existing serial backend with JSON adapter discovery and single-command modes.
- `tests/shell/*.bats` — Bats tests for config, safety, logging, and selection logic.
- `tests/python/test_elm327_probe.py` — pytest coverage for response normalization, discovery ranking, and command invocation helpers.
- `README.md` — install/run instructions and safety model.

---

### Task 1: Runtime configuration, logging, and safety primitives

**Files:**
- Create: `lib/config.sh`
- Create: `lib/logging.sh`
- Create: `lib/safety.sh`
- Create: `config/readonly.allowlist`
- Create: `tests/shell/config.bats`
- Create: `tests/shell/safety.bats`
- Create: `tests/shell/logging.bats`

**Interfaces:**
- Produces `config_init`, `config_load`, `config_get`, `config_set`.
- Produces `session_init`, `log_event`, `log_command`.
- Produces `safety_reset`, `safety_enter_unrestricted`, `safety_mode`, `readonly_command_allowed`.

- [ ] **Step 1: Add failing Bats tests for XDG config defaults and safe parsing**

```bash
@test "config defaults to XDG paths" {
  export XDG_CONFIG_HOME="$BATS_TEST_TMPDIR/config"
  export XDG_STATE_HOME="$BATS_TEST_TMPDIR/state"
  source "$PROJECT_ROOT/lib/config.sh"
  config_init
  [ "$F150_CONFIG_FILE" = "$XDG_CONFIG_HOME/f150-obd/config" ]
  [ "$F150_STATE_ROOT" = "$XDG_STATE_HOME/f150-obd" ]
}

@test "config parser ignores unknown keys and does not execute shell" {
  export XDG_CONFIG_HOME="$BATS_TEST_TMPDIR/config"
  mkdir -p "$XDG_CONFIG_HOME/f150-obd"
  printf '%s\n' 'baud=38400' 'evil=$(touch /tmp/f150-obd-should-not-exist)' > "$XDG_CONFIG_HOME/f150-obd/config"
  source "$PROJECT_ROOT/lib/config.sh"
  config_init
  config_load
  [ "$(config_get baud)" = "38400" ]
  [ ! -e /tmp/f150-obd-should-not-exist ]
}
```

- [ ] **Step 2: Run config tests and verify they fail**

Run: `bats tests/shell/config.bats`
Expected: FAIL because `lib/config.sh` does not exist.

- [ ] **Step 3: Implement safe config parsing**

Allowed keys: `preferred_adapter_id`, `baud`, `timeout`, `protocol`, `log_dir`, `python_bin`, `probe_path`. Parse line-by-line with `IFS='=' read -r key value`; never `source` the file. Defaults: `baud=auto`, `timeout=2.5`, `protocol=auto`, `python_bin=python3`, `probe_path=<repo>/elm327_probe.py`.

- [ ] **Step 4: Add failing safety tests**

```bash
@test "safety always starts read-only" {
  source "$PROJECT_ROOT/lib/safety.sh"
  safety_reset
  [ "$(safety_mode)" = "READ-ONLY" ]
}

@test "service 04 is blocked in read-only" {
  source "$PROJECT_ROOT/lib/safety.sh"
  readonly_command_allowed "04"
  [ "$status" -ne 0 ]
}

@test "service 01 and 22 reads are allowed" {
  source "$PROJECT_ROOT/lib/safety.sh"
  readonly_command_allowed "010C"
  readonly_command_allowed "22114E"
}
```

- [ ] **Step 5: Implement read-only allowlist and runtime mode**

`config/readonly.allowlist` must document the supported families and `readonly_command_allowed` must accept normalized no-space uppercase forms for: `ATI`, `ATDP`, `ATDPN`, `ATH0`, `ATH1`, `ATSP0`, `ATSP6`, `ATCAF0`, `ATCAF1`, `ATCFC0`, `ATCFC1`, Service `01` with exactly two PID hex digits, exact `03`, Service `09` with exactly two PID hex digits, and Service `22` with exactly four identifier hex digits. Everything else returns non-zero.

- [ ] **Step 6: Add and implement session logging tests**

Verify `session_init` creates a unique `sessions/YYYY-MM-DD_HHMMSS[_N]/` directory containing `session.log` and `commands.log`. Verify `log_command READ-ONLY 04 BLOCKED false` records mode, command, result, and transmission flag.

- [ ] **Step 7: Run shell primitive tests**

Run: `bats tests/shell/config.bats tests/shell/safety.bats tests/shell/logging.bats`
Expected: PASS.

- [ ] **Step 8: Commit**

```bash
git add lib config tests/shell
git commit -m "feat: add config logging and safety primitives"
```

---

### Task 2: Extend the Python backend for dashboard integration

**Files:**
- Modify: `elm327_probe.py`
- Create: `tests/python/test_elm327_probe.py`

**Interfaces:**
- Produces CLI `--discover-json` that prints only JSON to stdout.
- Produces CLI `--command <ELM_OR_OBD_COMMAND>` for one command against a selected adapter.
- Produces CLI `--port`, `--baud`, and existing probe modes unchanged.
- Discovery JSON fields: `stable_id`, `device`, `description`, `manufacturer`, `vid`, `pid`, `responsive`, `detected_baud`, `identity`.

- [ ] **Step 1: Write pytest coverage for port metadata normalization**

Create fake PySerial port objects and verify stable IDs prefer `/dev/serial/by-id` mappings when available while preserving the active device path.

- [ ] **Step 2: Run pytest and verify failure**

Run: `pytest -q tests/python/test_elm327_probe.py`
Expected: FAIL because discovery JSON helpers are absent.

- [ ] **Step 3: Add `AdapterInfo` dataclass and discovery serializer**

Implement a pure helper that converts PySerial metadata plus optional stable-path resolution into dictionaries matching the interface above. Keep hardware probing in existing `probe_identity`/`open_adapter` paths.

- [ ] **Step 4: Add a single-command executor**

Implement `run_single_command(port, baud, timeout_s, command)` using existing `send_command`; output a JSON object with `command`, `response`, `elapsed_ms`, and `ok` when invoked through `--command`.

- [ ] **Step 5: Preserve current CLI behavior**

Existing `--list-ports`, scripted probe, `--force-can6`, `--enhanced-dpfe`, `--interactive`, and `--json` behavior must remain valid.

- [ ] **Step 6: Run Python tests and syntax checks**

Run: `pytest -q tests/python/test_elm327_probe.py && python3 -m py_compile elm327_probe.py`
Expected: PASS.

- [ ] **Step 7: Commit**

```bash
git add elm327_probe.py tests/python/test_elm327_probe.py
git commit -m "feat: expose ELM discovery and command backend"
```

---

### Task 3: Adapter discovery and preferred-device selection

**Files:**
- Create: `lib/adapter.sh`
- Create: `tests/shell/adapter.bats`

**Interfaces:**
- Consumes `config_get preferred_adapter_id`, `python_bin`, and `probe_path`.
- Produces `adapter_discover`, `adapter_choose`, `adapter_refresh_state`, `adapter_reset_state`.
- Runtime vars: `ADAPTER_STABLE_ID`, `ADAPTER_DEVICE`, `ADAPTER_BAUD`, `ADAPTER_IDENTITY`, `ADAPTER_PROTOCOL`, `ADAPTER_STATUS`.

- [ ] **Step 1: Write tests for preferred adapter auto-reuse**

Feed fixture JSON containing two responsive adapters. Verify a matching `preferred_adapter_id` is selected without invoking Gum.

- [ ] **Step 2: Write tests for single and multiple candidate behavior**

One responsive adapter auto-selects. Multiple responsive adapters with no preferred match return a selection-needed status and formatted labels containing identity plus current device path.

- [ ] **Step 3: Implement adapter JSON parsing without `jq` dependency**

Use the configured Python interpreter for JSON extraction so Python remains the only required structured-data parser. `adapter.sh` may call small `python3 -c` snippets but must not implement serial probing itself.

- [ ] **Step 4: Implement safety reset on adapter change**

`adapter_choose` must call `safety_reset`, clear cached protocol/vehicle fields, update preferred stable ID only after a successful selection, and log `ADAPTER_CHANGED`.

- [ ] **Step 5: Run adapter tests**

Run: `bats tests/shell/adapter.bats`
Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add lib/adapter.sh tests/shell/adapter.bats
git commit -m "feat: add dynamic ELM adapter selection"
```

---

### Task 4: Gum dashboard and interactive ELM shells

**Files:**
- Create: `lib/ui.sh`
- Create: `bin/f150-obd`
- Create: `tests/shell/ui.bats`

**Interfaces:**
- Consumes config/logging/safety/adapter libraries.
- Produces main menu actions defined in the approved design.
- `run_readonly_shell` validates locally before invoking Python `--command`.
- `run_unrestricted_shell` requires Gum confirmation and resets to read-only on all exits.

- [ ] **Step 1: Add tests for prompt-mode rendering hooks**

Verify read-only prompt text is exactly `F150-OBD [READ-ONLY] >` and unrestricted prompt text is exactly `F150-OBD [UNRESTRICTED] >`. Unit tests should validate text/state functions rather than ANSI escape sequences.

- [ ] **Step 2: Implement Gum UI helpers**

Use `gum style` for title/status panels, `gum choose` for menus, `gum confirm` for unrestricted-mode entry, `gum input` for shell commands, `gum spin` for probes, and `gum pager` for logs/results. Apply green foreground only to the read-only prompt passed to Gum and red foreground only to the unrestricted prompt.

- [ ] **Step 3: Implement the dashboard loop**

`bin/f150-obd` must initialize config, session logging, safety state, adapter discovery, then render live `Adapter`, `Device`, `Baud`, `Protocol`, `Vehicle`, `Mode`, and `Session` fields before presenting the 12 approved menu actions.

- [ ] **Step 4: Implement read-only shell**

Normalize user input, recognize `exit`/`quit`, call `readonly_command_allowed`, log blocked commands with `transmitted=false`, and invoke `elm327_probe.py --command` only for allowed commands. Display `Command was NOT sent to the adapter.` for blocked input.

- [ ] **Step 5: Implement unrestricted shell**

Require explicit Gum confirmation. After confirmation call `safety_enter_unrestricted`; every command is logged as unrestricted. Install a function-local cleanup/trap strategy so normal exit, Ctrl-C, backend error, or serial failure always executes `safety_reset` before returning to the dashboard.

- [ ] **Step 6: Wire probe and information actions**

Quick Probe invokes existing scripted probe using selected runtime device/baud. Enhanced PID Probe adds `--enhanced-dpfe`. Adapter Information displays current adapter state. Vehicle/Protocol Information displays cached protocol and provides a refresh action. Previous Sessions opens session root with Gum file chooser/choose + pager. Configuration and System Check call focused submenus.

- [ ] **Step 7: Run shell tests and static syntax checks**

Run: `bats tests/shell && bash -n bin/f150-obd lib/*.sh`
Expected: PASS.

- [ ] **Step 8: Commit**

```bash
git add bin lib/ui.sh tests/shell/ui.bats
git commit -m "feat: add Gum dashboard and ELM shells"
```

---

### Task 5: Dependency checks, configuration UI, docs, and end-to-end smoke test

**Files:**
- Modify: `bin/f150-obd`
- Modify: `lib/ui.sh`
- Create: `README.md`
- Create: `tests/shell/system_check.bats`

**Interfaces:**
- `system_check` reports `gum`, `python3`, PySerial, serial visibility, dialout/access, XDG path writability, and probe-path availability.
- Configuration UI writes only approved keys through `config_set` and invokes `safety_reset` after reload.

- [ ] **Step 1: Add system-check tests with PATH-controlled fake binaries**

Verify missing Gum and PySerial are reported separately and include Ubuntu install guidance (`sudo mkdir -p /etc/apt/keyrings`, Charm repository instructions or a documented Gum installation method, and `sudo apt install python3-serial`).

- [ ] **Step 2: Implement System & Dependency Check dashboard action**

Render a Gum table or styled list with PASS/WARN/FAIL states. Do not exit the application merely because an adapter is absent; only missing fundamental UI/runtime dependencies prevent relevant actions.

- [ ] **Step 3: Implement Configuration submenu**

Allow preferred adapter reset/change, baud (`auto` or numeric), timeout, protocol (`auto` or `6` initially), state/log directory override, Python executable, and probe path. Any applied config reload calls `safety_reset`.

- [ ] **Step 4: Write README install/run guide**

Document Gum, PySerial, optional Bats/pytest development dependencies, `dialout` permissions, HS-CAN switch position for PCM work, launch command `./bin/f150-obd`, read-only/unrestricted behavior, and log locations.

- [ ] **Step 5: Run complete automated verification**

Run:

```bash
bash -n bin/f150-obd lib/*.sh
python3 -m py_compile elm327_probe.py
pytest -q tests/python
bats tests/shell
```

Expected: all commands exit 0.

- [ ] **Step 6: Perform disconnected smoke test**

Run `./bin/f150-obd` with no ELM adapter attached. Verify the dashboard loads, reports `DISCONNECTED`, allows logs/config/system-check actions, and refuses both interactive ELM shells without a verified adapter.

- [ ] **Step 7: Commit**

```bash
git add bin lib README.md tests/shell/system_check.bats
git commit -m "docs: finish Gum interface v0.1 workflow"
```

---

## Final Verification

- [ ] Run all tests and syntax checks from Task 5.
- [ ] Confirm `grep -R "mode=unrestricted\|UNRESTRICTED.*config" ~/.config/f150-obd 2>/dev/null` finds no persisted unrestricted state after a manual session.
- [ ] Confirm blocked command `04` in read-only mode creates a `commands.log` entry with `transmitted=false` and does not invoke the backend command path.
- [ ] Confirm changing adapter identity resets mode to `READ-ONLY` and clears cached protocol state.
- [ ] Confirm normal stdout from the ELM backend is not globally recolored by either shell mode.
