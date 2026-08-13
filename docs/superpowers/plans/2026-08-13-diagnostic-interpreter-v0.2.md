# F150 OBD Lab v0.2 Implementation Plan

This plan implements the approved v0.2 diagnostic interpreter design and the supplied authoritative Ford diagnostic source report.

## 1. Source-backed registry and semantic model
- Add provenance-aware J1979/Ford/experimental definition registries.
- Add `DiagnosticResult` separating transport and diagnostic status.
- Add source-policy docs.

## 2. Decoder foundation
- Parse ELM CAN lines and ISO-TP single/multi-frame payloads.
- Decode supported Mode 01 PIDs, Mode 03 DTCs, Mode 09 VIN.
- Model negative diagnostic responses without assuming modern UDS semantics.
- Add captured truck responses as regression fixtures.

## 3. Persistent transport and telemetry
- Add reusable ELM session object.
- Add JSONL server mode to `elm327_backend.py`.
- Add raw and semantic NDJSON telemetry and performance counters.

## 4. User interface
- Render semantic results in the read-only console.
- Add Live Powertrain Dashboard with capability discovery and priority polling.
- Display CAN bitrate separately from host serial baud.

## 5. Guarded maintenance
- Add Maintenance & Service menu.
- Implement guided Mode 04 clear-emission-DTC flow with pre-capture, RPM=0 safety interlock, explicit confirmation, exact capability-limited transmission, post-readback, and audit record.
- Keep arbitrary performance/calibration writes disabled.

## Verification
- Unit tests: coolant, RPM, speed, supported-PID bitmap, ISO-TP VIN, DTC parsing, negative response, registry provenance.
- Shell syntax/smoke checks.
- Disconnected UI smoke test.
- Vehicle follow-up verifies live polling and clear-DTC workflow only when deliberately selected.
