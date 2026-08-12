# F150 OBD Lab — Quick Start

This guide is the shortest path from an Ubuntu laptop to a useful first diagnostic capture from the 2004 Ford F-150.

The first field test is intentionally **read-only**. Start with the engine **OFF** and ignition in **RUN**, confirm communications, then start the engine and repeat the probe if desired.

## 1. What to take to the truck

- Ubuntu laptop
- USB FORScan/ELM327 adapter
- USB cable
- Vehicle: 2004 Ford F-150, 5.4L 3V
- Adapter switch set to **HS-CAN**

Do not use the MS-CAN switch position for the initial PCM test.

## 2. Update the project

If PR #1 has not been merged yet:

```bash
cd ~/projects/f150-obd-lab
git fetch origin
git switch feat/gum-interface
git pull
```

After the feature is merged to `main`, use:

```bash
cd ~/projects/f150-obd-lab
git switch main
git pull
```

## 3. Install Ubuntu dependencies

Install Python serial support and the tools needed to install Gum:

```bash
sudo apt update
sudo apt install -y python3 python3-serial curl gpg
```

Install Charmbracelet Gum from its Debian/Ubuntu repository:

```bash
sudo mkdir -p /etc/apt/keyrings
curl -fsSL https://repo.charm.sh/apt/gpg.key \
  | sudo gpg --dearmor -o /etc/apt/keyrings/charm.gpg

echo "deb [signed-by=/etc/apt/keyrings/charm.gpg] https://repo.charm.sh/apt/ * *" \
  | sudo tee /etc/apt/sources.list.d/charm.list

sudo apt update
sudo apt install -y gum
```

Verify:

```bash
gum --version
python3 -c 'import serial; print("PySerial", serial.__version__)'
```

## 4. Ensure serial-port access

Check your group membership:

```bash
groups
```

If `dialout` is not listed:

```bash
sudo usermod -aG dialout "$USER"
```

Log out and back in before continuing.

## 5. Connect the adapter

Use this order for the first test:

1. Set the FORScan adapter switch to **HS-CAN**.
2. Connect the adapter to the F-150 OBD-II DLC.
3. Connect its USB cable to the Ubuntu laptop.
4. Turn the ignition key to **RUN** without starting the engine.
5. Wait a few seconds for the modules and USB serial device to initialize.

Optional Linux sanity check:

```bash
ls -l /dev/serial/by-id/ 2>/dev/null || true
ls -l /dev/ttyUSB* 2>/dev/null || true
```

The application discovers the active serial path dynamically; `/dev/ttyUSB0` is **not** hard-coded.

## 6. Launch F150 OBD Lab

From the repository:

```bash
cd ~/projects/f150-obd-lab
chmod +x bin/f150-obd
./bin/f150-obd
```

The application must start in:

```text
Mode: READ-ONLY
```

The read-only ELM prompt is green. The unrestricted prompt is red and requires an explicit confirmation.

## 7. What the dashboard should show

A successful adapter discovery should populate values similar to:

```text
Adapter     ELM327 / compatible adapter identity
Device      /dev/ttyUSB0   (or another dynamically selected path)
Baud        38400          (adapter-dependent)
Protocol    ISO 15765-4 CAN 11/500
Mode        READ-ONLY
```

The device number and adapter baud may differ. That is expected.

If the adapter is visible but the vehicle protocol has not yet been queried, Protocol may initially be blank/unknown until a protocol refresh or diagnostic probe is run.

## 8. Recommended first field-test sequence

Run these menu actions in order.

### A. System & Dependency Check

Select:

```text
System & Dependency Check
```

Confirm Gum, Python, PySerial, and serial access report usable status.

### B. Adapter Information

Select:

```text
Adapter Information
```

Confirm the adapter has a current device path, baud, and `CONNECTED` state.

### C. Vehicle / Protocol Information

Select:

```text
Vehicle / Protocol Information
```

For this truck we expect the PCM diagnostic network to identify as ISO 15765-4 high-speed CAN, normally 11-bit/500 kbps.

### D. Quick Diagnostic Probe

Select:

```text
Quick Diagnostic Probe
```

The probe performs read operations including:

- adapter initialization
- supported OBD PID query (`0100`)
- detected protocol
- engine RPM (`010C`)
- coolant temperature (`0105`)
- vehicle speed (`010D`)
- VIN (`0902`)

With ignition ON and engine OFF, useful expected behavior includes:

- RPM approximately `0`
- vehicle speed `0`
- a coolant-temperature response if supported
- VIN response
- successful protocol identification

The important first milestone is **successful PCM request/response communication**, not the exact sensor values.

## 9. Second capture with engine running

Once the ignition-ON/engine-OFF probe succeeds:

1. Exit any interactive ELM console back to the dashboard.
2. Start the engine normally.
3. Run **Quick Diagnostic Probe** again.

Now RPM should be non-zero and coolant temperature should become more useful as the engine warms.

## 10. Ford enhanced PID experiment

After the standard probe succeeds, select:

```text
Ford Enhanced PID Probe
```

The current experiment includes the candidate Ford enhanced read:

```text
Service: 0x22
PID:     0x114E
Name:    DPFEGR candidate
```

A positive response, negative response, or `NO DATA` is still useful research information. Do not treat failure of this single enhanced PID as failure of the CAN/OBD interface.

## 11. Read-only console

Select:

```text
ELM Read-Only Console
```

The prompt should appear in green:

```text
F150-OBD [READ-ONLY] >
```

Useful initial commands:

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
22114E
```

The utility locally blocks commands outside its approved read-only grammar before they reach the ELM adapter. For example:

```text
04
```

must be rejected because OBD Service 04 clears diagnostic trouble codes.

## 12. Where the useful data goes

Default configuration:

```text
~/.config/f150-obd/config
```

Each application launch creates a session under:

```text
~/.local/state/f150-obd/sessions/<session-id>/
```

Useful artifacts include:

```text
session.log
commands.log
probe.json
enhanced-probe.json
```

After the truck test, preserve the entire latest session directory.

Find the newest sessions with:

```bash
ls -lt ~/.local/state/f150-obd/sessions/
```

To package the newest session for analysis:

```bash
latest="$(find ~/.local/state/f150-obd/sessions -mindepth 1 -maxdepth 1 -type d -printf '%T@ %p\n' \
  | sort -nr | head -n1 | cut -d' ' -f2-)"

tar -czf "$HOME/f150-obd-session-$(basename "$latest").tar.gz" -C "$(dirname "$latest")" "$(basename "$latest")"

echo "$HOME/f150-obd-session-$(basename "$latest").tar.gz"
```

## 13. If the dashboard says DISCONNECTED

First check Linux sees the USB device:

```bash
lsusb
ls -l /dev/serial/by-id/ 2>/dev/null || true
ls -l /dev/ttyUSB* 2>/dev/null || true
```

Then run backend discovery directly:

```bash
python3 elm327_backend.py --discover-json
```

Check serial permissions:

```bash
groups
```

If the device exists but access is denied, add yourself to `dialout`, log out, and log back in:

```bash
sudo usermod -aG dialout "$USER"
```

## 14. If the adapter connects but the truck does not respond

Check, in this order:

1. Adapter switch is **HS-CAN**.
2. Ignition is in **RUN**.
3. Adapter remains firmly seated in the DLC.
4. Dashboard shows a verified ELM adapter and valid serial baud.
5. Run **Vehicle / Protocol Information** again.
6. Run **Quick Diagnostic Probe**.

Do not switch to unrestricted mode just to troubleshoot a failed read-only connection.

## First-trip success criteria

The first truck session is successful if we can establish most of the following:

- Linux detects the ELM/FORScan adapter.
- The application dynamically selects the adapter.
- Dashboard remains in READ-ONLY mode.
- `ATI` returns the adapter identity.
- Vehicle protocol is detected.
- `0100` receives a PCM response.
- At least one standard live PID is returned.
- VIN query succeeds or gives us a useful raw response for debugging.
- A session log and JSON probe artifact are saved.

Once those are captured, the project has enough real vehicle data to begin mapping the Arduino/MCP2515 implementation against the ELM327 reference behavior.
