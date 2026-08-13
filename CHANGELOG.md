# Changelog

## v0.2.0 — diagnostic interpreter foundation

- Added provenance-aware SAE/Ford/experimental definition registries.
- Added CAN-line parsing and ISO-TP reassembly.
- Added interpreted J1979 Mode 01 engineering values, Mode 03 DTC codes, and Mode 09 VIN.
- Split transport success from diagnostic response status.
- Quarantined `22 11 4E` as an experimental rejected-on-vehicle Ford/J2190-era observation.
- Added persistent ELM327 transport and JSONL runtime engine.
- Added live supported-PID discovery and powertrain snapshots.
- Added measured transport statistics with vehicle CAN bitrate separated from host UART baud.
- Added interpreted read-only console output while preserving raw frames.
- Added live Gum powertrain dashboard.
- Added timestamped `raw.ndjson` and `telemetry.ndjson` session streams.
- Changed probe output to timestamped files under `sessions/<id>/probes/`.
- Added capability-limited guarded Mode 04 maintenance flow with diagnostic pre-capture, explicit confirmation, RPM=0 project interlock, post-readback, and audit file.
- Added Ford/SAE source policy and exact-vehicle source notes.
- Added captured 2004 F-150 regression fixtures, unit tests, dependency-free decoder self-test, and GitHub Actions checks.
- Fixed remaining unsupported `gum table --rows` usage on `main`.

Performance/calibration writes remain disabled pending authoritative Ford mapping, limits, recovery strategy, and verification.
