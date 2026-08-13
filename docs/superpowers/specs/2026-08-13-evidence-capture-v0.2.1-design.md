# F150 OBD Lab v0.2.1 — Evidence Capture Design

## Goal

Make every field session useful for later reverse engineering by preserving canonical transport evidence before interpretation, while retaining the existing human-readable telemetry stream.

## Canonical transaction record

Add `transactions.ndjson` as the source-of-truth transport log. Every ELM command that produces or attempts to produce a response must create one record, including initialization, protocol/header changes, automatic dashboard queries, read-only console commands, failures/timeouts, and guarded maintenance commands.

Each record must include:

- schema version
- monotonically increasing sequence number
- transaction ID
- TX/RX timestamps and elapsed time
- origin (`startup`, `live_dashboard`, `readonly_console`, `maintenance`, `capability_discovery`, etc.)
- safety mode when available
- ELM command
- active request header when known
- host port and UART baud
- resolved vehicle protocol/CAN bitrate when known
- raw response exactly as received after line normalization only
- parsed CAN frames when parseable
- diagnostic interpretation snapshot when available
- errors/timeouts/negative responses without dropping raw evidence

`telemetry.ndjson` remains a semantic projection optimized for analysis and graphing. Existing `raw.ndjson` remains for compatibility during v0.2.1 but is not the canonical source.

## Session manifest

Add `session.json` containing reproducibility metadata:

- session ID/start/end
- application version
- git commit SHA when available
- Python and OS versions
- adapter identity/stable ID/device
- host UART baud
- resolved ELM protocol/CAN bitrate
- VIN when discovered
- hashes of definition-registry files

The manifest is updated as facts become available during the session and finalized on shutdown.

## Experiment markers

Add operator markers to correlate vehicle actions with unknown values. The UI exposes a lightweight marker action with presets and a custom note. Marker events go to `markers.ndjson` and include timestamp, marker name, optional note, session ID, and latest sequence number when available.

Initial presets:

- ENGINE_START
- ENGINE_STOP
- IDLE_STABLE
- HOLD_1500_RPM
- HOLD_2000_RPM
- THROTTLE_BLIP
- AC_ON
- AC_OFF
- BRAKE_PRESSED
- BRAKE_RELEASED
- TRANSMISSION_PARK
- TRANSMISSION_DRIVE
- CUSTOM_NOTE

## Transport ownership

Evidence capture belongs at the persistent ELM transport layer so callers cannot accidentally bypass it. Higher layers may add interpretation/context but must not be required for raw transaction persistence.

The transport API gains contextual metadata for origin/mode and maintains current ELM state such as protocol, headers, CAF/CFC settings, and request header when explicitly changed.

## Safety

Logging must not increase transmit capability. The read-only allowlist and maintenance capability boundaries remain unchanged. Raw unrestricted mode continues to exist as before, but its transactions should be captured whenever routed through the persistent engine in future work; v0.2.1 must not weaken current safeguards.

## Testing

Tests must establish:

1. every transport command creates a transaction record, including AT initialization commands and `NO DATA`/timeout responses;
2. sequence numbers are monotonic and transaction IDs unique;
3. parsed CAN frames are embedded when available without preventing logging malformed responses;
4. session manifest contains reproducibility metadata and definition hashes;
5. markers persist with correlation to the latest transaction sequence;
6. telemetry continues to be written for semantic measurements;
7. existing interpreter/maintenance behavior remains unchanged.
