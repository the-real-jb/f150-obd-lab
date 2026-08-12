# FIRSTRUN — First Vehicle Session

Use this document for the first real test with the ELM327/FORScan adapter connected to the 2004 F-150.

The goal is to establish reliable **read-only** communication before experimenting with Ford-specific requests.

## 1. Pre-flight

On Ubuntu:

```bash
cd ~/projects/f150-obd-lab
git switch feat/gum-interface
git pull
chmod +x bin/f150-obd
```

Check dependencies:

```bash
gum --version
python3 -c 'import serial; print(serial.__version__)'
groups
```

If `dialout` is missing:

```bash
sudo usermod -aG dialout "$USER"
```

Log out and back in after changing group membership.

## 2. Connect to the truck

1. Put the adapter switch in **HS-CAN**.
2. Plug the adapter into the OBD-II connector.
3. Connect USB to the Ubuntu laptop.
4. Turn the key to **RUN** without starting the engine.
5. Wait several seconds.

Linux sanity check:

```bash
ls -l /dev/serial/by-id/ 2>/dev/null || true
ls -l /dev/ttyUSB* 2>/dev/null || true
```

Expected result: a USB serial device appears. Its `ttyUSB#` number may vary.

## 3. Optional backend discovery test

Before launching the Gum interface, you can verify the backend directly:

```bash
python3 elm327_backend.py --discover-json
```

Expected result: JSON containing at least one record resembling:

```json
{
  "stable_id": "/dev/serial/by-id/...",
  "device": "/dev/ttyUSB0",
  "responsive": true,
  "detected_baud": 38400,
  "identity": "ELM327 ..."
}
```

The exact device, baud, and identity string can differ.

If `responsive` is `false`, stop here and troubleshoot USB/serial communication before trying vehicle commands.

## 4. Launch the application

```bash
./bin/f150-obd
```

Expected starting state:

```text
Mode        READ-ONLY
```

A successful adapter connection should eventually show:

```text
Adapter     <ELM/vendor identity>
Device      /dev/ttyUSB#
Baud        <detected baud>
Status      CONNECTED
```

## 5. Run System & Dependency Check

Choose:

```text
System & Dependency Check
```

Expected:

```text
gum            PASS
python         PASS
pyserial       PASS
serial-access  PASS
```

`serial-access` may warn if permissions are incorrect.

## 6. Run Adapter Information

Choose:

```text
Adapter Information
```

Expected useful fields:

```text
Identity: <ELM/vendor response>
Stable ID: /dev/serial/by-id/...
Device: /dev/ttyUSB#
Baud: <detected>
Status: CONNECTED
```

## 7. Run Vehicle / Protocol Information

Choose:

```text
Vehicle / Protocol Information
```

This issues the ELM327 protocol-description query after adapter connection.

Expected on the PCM network for this truck:

```text
ISO 15765-4 CAN
11-bit identifiers
500 kbps
```

ELM adapters often report this in a human-readable string similar to:

```text
ISO 15765-4 (CAN 11/500)
```

The exact wording is adapter-dependent.

## 8. Run Quick Diagnostic Probe

Choose:

```text
Quick Diagnostic Probe
```

The scripted probe initializes the ELM and performs standard read-only OBD requests, including:

```text
0100  Supported PIDs 01-20
010C  Engine RPM
0105  Engine coolant temperature
010D  Vehicle speed
0902  VIN
```

It also asks the ELM for its active protocol.

### Expected engine-OFF behavior

With ignition ON and engine OFF:

```text
RPM            0 or near zero
Vehicle speed  0
Coolant        valid response if supported
VIN            VIN payload or useful multi-frame/raw response
```

The critical result is that the PCM responds at all.

### Typical positive Mode 01 pattern

A request:

```text
010C
```

normally receives a positive response beginning:

```text
41 0C ...
```

The response service `0x41` is the positive-response form of request service `0x01`.

Likewise:

```text
010D
```

normally returns something beginning:

```text
41 0D ...
```

## 9. Manual read-only console verification

Choose:

```text
ELM Read-Only Console
```

Prompt:

```text
F150-OBD [READ-ONLY] >
```

Run these in order:

```text
ATI
ATDP
ATDPN
0100
010C
0105
010D
03
0902
```

Expected meanings:

```text
ATI     adapter identity
ATDP    current protocol description
ATDPN   current protocol number
0100    supported PIDs
010C    RPM
0105    coolant temperature
010D    speed
03      stored emission-related DTCs
0902    VIN
```

## 10. Verify the safety filter

Still in the read-only console, enter:

```text
04
```

Expected result:

```text
BLOCKED
Command was NOT sent to the adapter.
```

OBD Mode/Service 04 clears/reset emission-related diagnostic information, so it must not be transmitted from read-only mode.

## 11. Engine-running capture

After the engine-OFF session works:

1. Return to the dashboard.
2. Start the engine normally.
3. Run **Quick Diagnostic Probe** again.
4. Optionally enter the read-only shell and run:

```text
010C
0105
010D
```

Expected:

- `010C` now reports non-zero RPM.
- `0105` changes as the engine warms.
- `010D` remains 0 while parked.

## 12. Save the results

Sessions are stored under:

```text
~/.local/state/f150-obd/sessions/
```

Find the latest:

```bash
ls -lt ~/.local/state/f150-obd/sessions/
```

Typical useful files:

```text
session.log
commands.log
probe.json
```

Archive the newest session:

```bash
latest="$(find ~/.local/state/f150-obd/sessions -mindepth 1 -maxdepth 1 -type d -printf '%T@ %p\n' \
  | sort -nr | head -n1 | cut -d' ' -f2-)"

tar -czf "$HOME/f150-obd-session-$(basename "$latest").tar.gz" \
  -C "$(dirname "$latest")" "$(basename "$latest")"
```

## Failure scenarios

### No serial device

```bash
lsusb
ls -l /dev/serial/by-id/ 2>/dev/null || true
ls -l /dev/ttyUSB* 2>/dev/null || true
```

If nothing appears, troubleshoot USB/cable/adapter power first.

### Serial device exists but adapter does not answer

```bash
python3 elm327_backend.py --discover-json
```

If the adapter is listed but never becomes `responsive: true`, check permissions and possible baud/clone behavior.

### Adapter works but vehicle does not respond

Check:

- switch is **HS-CAN**
- ignition is **RUN**
- DLC connection is firm
- adapter still reports `CONNECTED`
- `ATI` works
- then retry `0100`

Do not use unrestricted mode as a troubleshooting shortcut.

## First-run success criteria

A first run is successful if most of these are true:

- adapter dynamically detected
- stable adapter identity captured
- baud detected
- READ-ONLY mode retained
- `ATI` succeeds
- protocol is identified
- `0100` receives a response
- one or more live PIDs respond
- VIN request returns usable data
- session artifacts are saved

After this succeeds, continue to `FORDRUN.md`.