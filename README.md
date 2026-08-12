# F150 OBD Lab

Terminal tooling for safely interrogating an ELM327-compatible FORScan adapter on the 2004 F-150 diagnostic network.

> **New here? Start with [`START_HERE.md`](START_HERE.md).** It points to the correct first-run, Ford-specific, and command-reference workflows.

## Documentation map

- [`START_HERE.md`](START_HERE.md) — orientation and recommended order of operations
- [`FIRSTRUN.md`](FIRSTRUN.md) — first real truck session, commands, expected results, and failure scenarios
- [`FORDRUN.md`](FORDRUN.md) — Ford-specific read-only Service `0x22` experiments and header research
- [`COMMAND_REFERENCE.md`](COMMAND_REFERENCE.md) — ELM327 AT commands, OBD-II services/PIDs, response formats, formulas, and safety classifications
- [`QUICKSTART.md`](QUICKSTART.md) — compact Ubuntu setup and field-test runbook

## v0.1 architecture

- **Gum + Bash** dashboard and interactive menus.
- **Python + PySerial** owns ELM327 serial communication.
- **READ-ONLY mode is always the default.** Unknown commands are blocked locally.
- **UNRESTRICTED mode** requires explicit confirmation, uses a red prompt, is audited, and always falls back to READ-ONLY on exit.
- Adapter discovery is dynamic and prefers `/dev/serial/by-id/*` identities over transient `/dev/ttyUSB*` names.

## First field test

The recommended first test is deliberately conservative:

1. Set the manual FORScan adapter to **HS-CAN**.
2. Plug the adapter into the truck and Ubuntu laptop.
3. Turn ignition to **RUN**, engine **OFF**.
4. Launch `./bin/f150-obd`.
5. Run **System & Dependency Check**.
6. Confirm **Adapter Information** reports `CONNECTED`.
7. Run **Vehicle / Protocol Information**.
8. Run **Quick Diagnostic Probe**.
9. Preserve the generated session logs/JSON.
10. After that succeeds, start the engine and repeat the quick probe for live RPM/sensor data.

For full expected outputs and manual verification commands, use [`FIRSTRUN.md`](FIRSTRUN.md).

## Ubuntu dependencies

```bash
sudo apt install python3 python3-serial
```

Install Charmbracelet **Gum** using the current instructions from the Gum project, then verify:

```bash
gum --version
python3 -c 'import serial; print(serial.__version__)'
```

If the serial device is not accessible:

```bash
sudo usermod -aG dialout "$USER"
```

Log out and back in after changing group membership.

## Run

```bash
chmod +x bin/f150-obd
./bin/f150-obd
```

For PCM work with the manual-switch FORScan adapter, use the **HS-CAN** position.

## Shell safety

The green read-only console initially permits these command families:

- `ATI`, `ATDP`, `ATDPN`
- `ATH0/1`, `ATSP0/6`, `ATCAF0/1`, `ATCFC0/1`
- Service `01xx` current data
- Service `03` read DTCs
- Service `09xx` vehicle information
- Service `22xxxx` manufacturer enhanced reads

For example, `04` (clear DTCs) is rejected before reaching the adapter.

The red unrestricted console passes commands through intentionally. Every unrestricted command is logged and the mode is never persisted.

See [`COMMAND_REFERENCE.md`](COMMAND_REFERENCE.md) for command meanings and expected response patterns.

## Logs and config

Defaults:

```text
~/.config/f150-obd/config
~/.local/state/f150-obd/sessions/<session-id>/
```

Each session records application events, command audit data, and probe JSON artifacts.

## Development smoke checks

```bash
bash -n bin/f150-obd lib/*.sh
python3 -m py_compile elm327_probe.py elm327_backend.py
bash tests/shell/smoke.sh
```
