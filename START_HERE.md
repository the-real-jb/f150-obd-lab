# START HERE

The current development line is **v0.2 on `main`**.

For the Linux Mint field laptop:

```bash
cd ~/projects/f150-obd-lab
git switch main
git pull
python3 -m f150_obd.selftest
chmod +x bin/f150-obd
./bin/f150-obd
```

Read [`V0_2.md`](V0_2.md) before the next truck session.

## Recommended first v0.2 field sequence

1. Adapter switch to **HS-CAN**.
2. Ignition **RUN**, engine **OFF**.
3. Start `./bin/f150-obd`.
4. Run **System & Dependency Check**.
5. Open **Live Powertrain Dashboard** and confirm decoded values appear.
6. Exit with `q`.
7. Open **ELM Read-Only Console** and try `010C`, `0105`, `010D`, `0902`, and `03`.
8. Confirm responses are interpreted while raw CAN remains visible.
9. Inspect `raw.ndjson` and `telemetry.ndjson` in the session directory.

The **Maintenance & Service → Clear Emission DTCs** flow intentionally changes diagnostic state. Do not use it merely to test the menu. It requires explicit confirmation and engine RPM = 0, captures diagnostic state first, and requires post-action readback.

Performance/calibration writes remain disabled.

## Source policy

- [`docs/sources/SOURCES.md`](docs/sources/SOURCES.md)
- [`docs/sources/2004-f150-5.4-vin5.md`](docs/sources/2004-f150-5.4-vin5.md)

Ford-specific wire definitions are not promoted from guesses. Vehicle observations can remain experimental; writes require authoritative Ford/SAE provenance and verification.
