# START HERE

This repository is for safe, repeatable diagnostics and protocol research on the 2004 Ford F-150 using a USB ELM327/FORScan-style adapter and the Gum-based `f150-obd` shell.

If this is your first time using the tool on the truck, use this order:

1. Read `FIRSTRUN.md` before connecting the adapter.
2. Run the first read-only adapter and PCM checks.
3. If standard OBD communication works, continue with `FORDRUN.md` for Ford-specific reads.
4. Use `COMMAND_REFERENCE.md` when you want to understand or manually issue ELM327/OBD commands.
5. Preserve the session directory after every useful test.

## Safety model

The application starts in **READ-ONLY** mode and is designed to fail back to READ-ONLY after adapter changes, shell exits, reconnects, and configuration reloads.

For initial vehicle work, stay in READ-ONLY mode. The unrestricted console exists for deliberate advanced work but is not needed for the first diagnostic sessions.

## Host systems

The project is expected to work on Debian/Ubuntu-family Linux systems.

Current workflow:

- **Desktop development machine:** Ubuntu
- **Field laptop used at the truck:** Linux Mint

Because Linux Mint is Ubuntu/Debian based, the `apt`, `dialout`, PySerial, Gum, `/dev/serial/by-id`, and `/dev/ttyUSB*` instructions in these docs apply to both unless a distro-specific exception is called out.

## Hardware setup

Initial PCM testing assumes:

- 2004 Ford F-150, 5.4L V8
- USB ELM327/FORScan-style adapter
- manual switch in **HS-CAN** position
- Linux Mint field laptop (Ubuntu desktop is also supported for bench/development work)

Do not use the MS-CAN switch position for the initial PCM session.

## Pull the current feature branch

Until PR #1 is merged:

```bash
cd ~/projects/f150-obd-lab
git fetch origin
git switch feat/gum-interface
git pull
chmod +x bin/f150-obd
```

After merge:

```bash
cd ~/projects/f150-obd-lab
git switch main
git pull
chmod +x bin/f150-obd
```

## Launch

```bash
./bin/f150-obd
```

The dashboard should start in:

```text
Mode        READ-ONLY
```

## First dashboard sequence

Run these actions in order:

```text
System & Dependency Check
Adapter Information
Vehicle / Protocol Information
Quick Diagnostic Probe
```

A useful first result is not necessarily perfect decoded data. The first milestone is proving:

- Linux sees the adapter
- the adapter answers `ATI`
- the application finds the correct serial port and baud
- the PCM responds to standard OBD requests
- protocol identification succeeds
- session logs and JSON artifacts are produced

## Files to read next

- `FIRSTRUN.md` — first adapter/vehicle session, exact commands, expected results, troubleshooting
- `FORDRUN.md` — Ford-specific PCM reads and Service 0x22 experiments
- `COMMAND_REFERENCE.md` — ELM327 AT commands, OBD services, PIDs, responses, and safety notes
- `QUICKSTART.md` — compact Linux Mint/Ubuntu setup and field-test runbook
- `README.md` — project overview

## Session data

Default session storage:

```text
~/.local/state/f150-obd/sessions/<session-id>/
```

Typical artifacts:

```text
session.log
commands.log
probe.json
enhanced-probe.json
```

After a field test, keep the newest session directory intact. That data is the source of truth for debugging the software and for mapping the truck's real diagnostic behavior.