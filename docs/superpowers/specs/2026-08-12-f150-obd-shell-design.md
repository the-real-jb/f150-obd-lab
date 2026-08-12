# F150 OBD Lab Shell Utility Design

Date: 2026-08-12
Status: Approved design, pending written-spec review

## 1. Purpose

Build a polished Ubuntu terminal utility around `elm327_probe.py` for working with an ELM327-compatible FORScan adapter on a 2004 Ford F-150. The shell application will use Charmbracelet Gum for menus, prompts, status panels, confirmations, and visual styling while keeping the Python probe responsible for serial communication and ELM327 command execution.

Primary goals:

- Make adapter discovery and interrogation easy from Ubuntu.
- Keep read-only operation as the default and safest mode.
- Provide a clearly distinguished unrestricted ELM shell for deliberate advanced use.
- Persist useful configuration without persisting unsafe runtime state.
- Create structured per-session logs and JSON artifacts.
- Automatically re-use a previously selected adapter when its stable Linux identity is present.
- Fail safely back to read-only behavior on restart, reconnect, adapter changes, invalid state, or unexpected exits.

## 2. Architecture

The initial implementation uses three layers:

1. **Gum/Bash frontend** — menus, prompts, dashboard, configuration workflow, log browsing, and process orchestration.
2. **Python ELM backend** — serial discovery, adapter interrogation, read-only probe actions, interactive ELM command execution, and structured results.
3. **Persistent XDG state** — configuration and session logs stored outside the source tree.

```text
f150-obd-lab/
├── bin/
│   └── f150-obd
├── elm327_probe.py
├── lib/
│   ├── adapter.sh
│   ├── config.sh
│   ├── logging.sh
│   ├── safety.sh
│   └── ui.sh
├── config/
│   └── readonly.allowlist
├── docs/
│   └── superpowers/specs/
└── tests/
```

The Bash layer must not reimplement ELM serial protocol logic that already belongs in Python.

## 3. Dashboard

The main dashboard displays current runtime state and a Gum-driven action menu.

Example:

```text
╭────────────────────────────────────────────╮
│               F150 OBD LAB                 │
│  2004 F-150 • CAN • ELM327 Diagnostics     │
╰────────────────────────────────────────────╯

 Adapter     FORScan ELM327
 Device      /dev/ttyUSB3
 Baud        38400
 Protocol    ISO 15765-4 CAN 11/500
 Vehicle     Connected
 Mode        READ-ONLY
 Session     2026-08-12_001600

 > Quick Diagnostic Probe
   Ford Enhanced PID Probe
   ELM Read-Only Console
   ELM Unrestricted Console
   Adapter Information
   Change Adapter
   Vehicle / Protocol Information
   CAN / OBD Tools
   Previous Sessions & Logs
   Configuration
   System & Dependency Check
   Exit
```

The device path is runtime state and must never be hard-coded.

## 4. Adapter discovery and selection

### 4.1 Discovery sources

At startup, enumerate candidate serial interfaces from:

- `/dev/serial/by-id/*`
- `/dev/ttyUSB*`
- `/dev/ttyACM*`

Prefer `/dev/serial/by-id/*` because it is stable across kernel reassignment of `ttyUSB#` device numbers.

### 4.2 Candidate metadata

Use PySerial/udev-visible information to gather:

- stable device ID/path
- current kernel path
- USB VID/PID when available
- manufacturer/product strings
- description
- probable CH340/CH341 identity

### 4.3 Adapter verification

Candidate verification uses a non-ECU-mutating adapter command such as `ATI`. A candidate is considered responsive when it returns a plausible ELM/vendor response and prompt.

### 4.4 Preferred adapter behavior

Persistent configuration stores a preferred **stable adapter identity**, not a `ttyUSB#` path.

Example:

```text
preferred_adapter_id=usb-1a86_USB_Serial-if00-port0
baud=auto
protocol=auto
```

Startup behavior:

1. If the preferred stable adapter exists, reuse it automatically.
2. If no preferred adapter exists and exactly one valid adapter is found, select it automatically.
3. If multiple valid adapters are found, show a Gum selector.
4. If no valid adapter is found, dashboard status becomes disconnected.
5. `Change Adapter` always allows explicit reselection.

### 4.5 Adapter-change safety reset

Any adapter change must:

1. close the current serial session,
2. reset mode to READ-ONLY,
3. clear cached adapter metadata,
4. clear cached protocol/vehicle state,
5. interrogate the newly selected adapter,
6. rebuild dashboard state.

Unrestricted state never transfers across adapters.

## 5. Safety model

Read-only is the fail-safe state.

The utility must reset to READ-ONLY on:

- application start,
- application restart,
- serial reconnect,
- adapter change,
- protocol change,
- configuration reload,
- unrestricted-shell exit,
- invalid/corrupted runtime state,
- unexpected subprocess termination before the next interactive shell.

Unrestricted mode must never be persisted in configuration or state files.

## 6. ELM shell modes

### 6.1 Read-only shell

Default interactive mode.

Prompt only is styled green:

```text
F150-OBD [READ-ONLY] >
```

Normal ELM output retains the user's terminal foreground/background styling.

The read-only shell uses **allowlist-based filtering**. Unknown commands are rejected locally before serial transmission.

Initial permitted command families:

- safe ELM identification/status/configuration commands required for querying and display,
- OBD-II Service `01` current-data requests,
- OBD-II Service `03` read-DTC requests,
- OBD-II Service `09` vehicle-information requests,
- selected manufacturer-enhanced Service `22` read-by-identifier requests.

Initial examples include:

- `ATI`
- `ATDP`
- `ATDPN`
- `ATH0`, `ATH1`
- `ATSP0`, `ATSP6`
- `ATCAF0`, `ATCAF1`
- `ATCFC0`, `ATCFC1`
- `0100`
- `010C`
- `0105`
- `010D`
- `03`
- `0902`
- `22114E`

A rejected command must show that it was **not sent to the adapter**.

Example:

```text
F150-OBD [READ-ONLY] > 04

BLOCKED
Service 04 clears diagnostic trouble codes.
Command was NOT sent to the adapter.
```

The read-only command parser must reject ambiguous or unrecognized forms rather than trying to guess whether they are safe.

### 6.2 Unrestricted shell

Explicit advanced mode.

Prompt only is styled red:

```text
F150-OBD [UNRESTRICTED] >
```

Entering unrestricted mode requires:

1. explicit menu selection,
2. a Gum confirmation describing that state-changing vehicle commands may be transmitted.

The unrestricted shell passes user-entered commands to the adapter without the read-only allowlist. All unrestricted commands are logged with mode metadata.

Exiting unrestricted mode immediately resets runtime mode to READ-ONLY.

## 7. Main menu actions

Version 0.1 includes:

1. Quick Diagnostic Probe
2. Ford Enhanced PID Probe
3. ELM Read-Only Console
4. ELM Unrestricted Console
5. Adapter Information
6. Change Adapter
7. Vehicle / Protocol Information
8. CAN / OBD Tools
9. Previous Sessions & Logs
10. Configuration
11. System & Dependency Check
12. Exit

### 7.1 Quick Diagnostic Probe

Runs the existing safe Python probe with standard read operations such as:

- adapter initialization,
- supported PIDs,
- protocol detection,
- RPM,
- coolant temperature,
- vehicle speed,
- VIN.

### 7.2 Ford Enhanced PID Probe

Runs selected Service `22` reads, starting with Ford DPFEGR candidate `0x114E`, using the configured/requested PCM addressing.

### 7.3 CAN / OBD Tools

Initially contains read-oriented helpers only, such as:

- display known service/PID reference information,
- run supported-PID query,
- display current headers/protocol configuration,
- launch passive/monitoring utilities only when the underlying adapter behavior is known to be safe.

State-changing diagnostics are not included in this menu in v0.1.

## 8. Configuration

Use XDG-compatible locations.

Default config location:

```text
~/.config/f150-obd/config
```

Default state/log root:

```text
~/.local/state/f150-obd/
```

Configurable values:

- preferred adapter stable ID,
- serial baud policy (`auto` or explicit),
- command timeout,
- protocol policy (`auto`, `6`, etc.),
- session/log directory override,
- Python executable,
- Python probe path.

Configuration must not include unrestricted-mode persistence.

## 9. Session logging

Every application invocation receives a unique session ID.

Example:

```text
~/.local/state/f150-obd/sessions/
└── 2026-08-12_001600/
    ├── session.log
    ├── commands.log
    ├── probe.json
    ├── adapter.json
    └── metadata.json
```

### 9.1 session.log

Human-readable application events:

- startup,
- adapter selection,
- reconnects,
- probe launches,
- mode transitions,
- errors,
- shutdown.

### 9.2 commands.log

Records command activity with:

- timestamp,
- mode,
- command,
- outcome/status,
- whether the command was transmitted or blocked.

Unrestricted-mode events receive explicit markers:

- `UNRESTRICTED_SESSION_ENTER`
- `UNRESTRICTED_COMMAND`
- `UNRESTRICTED_SESSION_EXIT`

### 9.3 JSON artifacts

The Python backend produces machine-readable probe and adapter metadata for later analysis and comparison.

## 10. Dependency and environment checks

The system-check menu validates:

- `gum`
- `python3`
- `pyserial`
- serial-device visibility
- `dialout` group membership / device accessibility
- config/state directory writability
- Python probe availability

Missing optional/required dependencies are reported with actionable Ubuntu installation commands.

## 11. Error handling

### Adapter unavailable

- Set dashboard to disconnected.
- Keep application usable for logs/configuration/system checks.
- Do not enter an interactive ELM shell without a verified adapter.

### Serial failure during a shell session

- terminate the affected shell session,
- log the failure,
- reset runtime mode to READ-ONLY,
- mark adapter disconnected,
- offer rediscovery/reconnect from the main menu.

### Corrupt configuration

- do not source arbitrary malformed configuration as executable shell,
- parse expected keys only,
- fall back to built-in defaults,
- log the parse failure,
- preserve READ-ONLY mode.

### Python backend failure

- show captured stderr/stdout through Gum pager or styled error panel,
- return to the main dashboard,
- do not terminate the entire application unless startup prerequisites are impossible.

## 12. Testing strategy

### Unit-level shell tests

Test isolated functions for:

- config parsing,
- stable adapter selection logic,
- read-only command classification,
- safety reset behavior,
- XDG path calculation,
- session directory creation.

### Python tests

Test:

- command normalization,
- adapter-response parsing,
- safe command allowlist behavior,
- serial port candidate ranking using mocked port metadata,
- JSON result generation.

### Integration tests without vehicle

Use a fake ELM serial responder / pseudo-terminal to simulate:

- `ATI` responses,
- protocol responses,
- prompt handling,
- timeouts,
- disconnects,
- negative/unknown commands.

### Hardware test progression

1. USB adapter connected, no vehicle communication required: adapter identification.
2. Vehicle ignition on: standard read-only OBD probe.
3. Confirm protocol and PCM response behavior.
4. Ford enhanced read probe.
5. Compare results against FORScan where appropriate.

## 13. Scope boundaries for v0.1

Included:

- dynamic adapter discovery,
- auto-reuse of preferred stable adapter,
- Gum dashboard,
- safe/read-only interactive shell,
- unrestricted shell with red prompt and confirmation,
- configuration,
- session logging,
- standard diagnostic probe,
- Ford enhanced read probe,
- system/dependency checks.

Not included yet:

- ECU reflashing,
- calibration editing,
- actuator/bidirectional test menu,
- automatic module configuration writes,
- UBP hardware support,
- ISO-9141 custom hardware implementation,
- custom MCP2515 Arduino integration in this shell utility,
- full-screen Textual/Bubble Tea dashboard.

## 14. Success criteria

Version 0.1 is successful when:

1. the tool launches into a Gum dashboard on Ubuntu,
2. it dynamically finds and verifies a supported ELM adapter,
3. it reuses the preferred stable adapter when available,
4. it falls back to READ-ONLY after every safety-sensitive transition,
5. the read-only shell blocks non-allowlisted commands before serial transmission,
6. the unrestricted shell is visually red at the prompt and requires explicit confirmation,
7. normal output is not recolored by shell mode,
8. probe results and command activity are stored in a unique session directory,
9. the standard probe can call the existing Python backend,
10. failures return cleanly to the dashboard without carrying unsafe state forward.
