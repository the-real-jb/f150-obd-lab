# F150 OBD Lab v0.2 — Diagnostic Interpreter, Live Dashboard, and Guarded Maintenance

**Status:** Approved for implementation

## Goal

Turn the existing Gum/ELM327 utility into a source-backed diagnostic instrument that decodes OBD/CAN responses into engineering values in real time, provides a live powertrain dashboard, and exposes explicit guarded maintenance workflows such as clearing emission DTCs without granting generic write capability.

## Source policy

The implementation follows the approved research report `Authoritative Ford Diagnostic Sources and Implementation Plan for f150-obd-lab` supplied on 2026-08-12.

Authority order:

1. Ford/Motorcraft Service and Ford Service Content / TSBs for Ford-specific procedures and writes.
2. Period-appropriate SAE J1979 for legislated OBD-II semantics.
3. SAE J2190 for Ford-era enhanced diagnostic semantics.
4. ISO 15765 material for transport semantics with edition/applicability noted.
5. Operation CHARM exact-vehicle Ford service-manual mirror for normalized factual extraction and cross-reference only.
6. Vehicle-observed experimental data, explicitly quarantined from verified definitions.

A decoded value may be experimental; a write may not be. A Ford-specific write becomes executable only after command, meaning, applicability, prerequisites, and expected response are tied to authoritative documentation and covered by post-condition verification.

## Architecture

Bash/Gum remains the presentation/orchestration layer. Python owns protocol transport, parsing, formulas, registries, telemetry, and maintenance operations.

Pipeline:

`ELM raw text -> CAN parser -> ISO-TP reassembly -> diagnostic-family decoder -> provenance registry -> semantic result -> Gum console/dashboard + NDJSON telemetry`

The backend gains a persistent JSON-lines mode so the serial device remains open for a live session rather than being reopened for every PID request.

## Diagnostic model

Transport success and diagnostic success are separate. Results track:

- `transport_ok`
- `ecu_responded`
- `diagnostic_status` (`positive`, `negative`, `no_data`, `malformed`)
- request/response CAN IDs
- service and identifier
- decoded metric/value/unit
- source definition and confidence
- negative response code when present
- elapsed time and raw response

The observed request `22114E -> 7E8 03 7F 22 12` remains experimental and must decode as a negative diagnostic response, not as a successful data read or a verified UDS DID.

## Generic OBD decoder

Initial high-confidence Mode 01 registry includes the values already advertised by the truck's captured `0100 -> BF 9F B9 91` capability bitmap, including load, coolant, STFT/LTFT banks 1/2, RPM, speed, timing advance, intake air temperature, MAF, and throttle.

Capability discovery follows `0100 -> 0120 -> 0140 ...` only when the preceding page advertises the next page.

Mode 09 includes VIN decoding and ISO-TP reassembly. Mode 03 includes DTC decoding. Negative responses are modeled separately.

## Ford enhanced layer

Ford enhanced diagnostics are J2190-aware. A raw service byte of `0x22` does not by itself classify a transaction as modern UDS. Verified Ford definitions and experimental observations live in separate registries. Ford PID/DID scaling is not guessed.

## Live Powertrain Dashboard

A new Gum menu action continuously polls only supported PIDs and renders meaningful values rather than hex. Polling classes prioritize rapidly changing values (RPM, throttle, load, speed), medium-rate values (MAF, timing, STFT), and slower values (coolant, IAT, LTFT/readiness).

The dashboard reports CAN protocol/bitrate separately from ELM host serial baud. Current vehicle observation is CAN 11-bit / 500 kbit/s and host UART 38,400 baud.

## Interpreted console

The existing read-only console keeps its allowlist and safety behavior but displays semantic values, source authority, response status, CAN ID, and raw response. Raw output remains visible for research.

## Guarded maintenance

The first write workflow is `Clear Emission DTCs`. It is a capability-specific operation, not generic unrestricted access. Before Mode 04 transmission, the workflow captures available stored DTCs, freeze-frame data, readiness/monitor status, and relevant current values; verifies communication; enforces a conservative engine-RPM-equals-zero interlock; explains the reset implications; and requires explicit confirmation. After transmission it re-reads DTCs/readiness and stores before/action/after audit data.

Performance/calibration writes remain disabled and outside v0.2.

## Telemetry and logs

Repeated probes no longer overwrite one another. Sessions gain timestamped probe artifacts plus `raw.ndjson`, `telemetry.ndjson`, and vehicle/session metadata. Semantic telemetry records retain raw evidence and provenance identifiers.

## Throughput

500 kbit/s is the vehicle-side CAN bitrate already observed. Host serial baud is a separate setting. v0.2 first removes application overhead through a persistent serial connection and measured polling scheduler. Higher host UART baud rates are benchmarked only after persistent-mode performance is measured and only if the specific adapter proves reliable.

## Verification

Regression tests use the captured 2004 F-150 session:

- `7E8 03 41 05 42` -> 26 °C / 78.8 °F coolant
- `7E8 04 41 0C 00 00` -> 0 rpm
- `7E8 03 41 0D 00` -> 0 km/h
- three-frame `0902` -> VIN `1FTPX12514KD93221`
- `7E8 03 7F 22 12` -> transport success + diagnostic negative response

No maintenance write is considered successful without a post-condition readback.
