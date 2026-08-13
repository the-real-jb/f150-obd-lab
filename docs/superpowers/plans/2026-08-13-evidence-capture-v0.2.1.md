# Evidence Capture v0.2.1 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Capture every ELM transaction and enough session/operator context that future Ford/J2190 reverse engineering can be performed from saved field data without recreating the original test.

**Architecture:** Evidence capture moves below the interpreter into a transport-level recorder. `transactions.ndjson` is the canonical immutable transaction stream; `telemetry.ndjson` remains the semantic projection. A session manifest records reproducibility metadata, and operator markers create time/sequence correlations with controlled truck actions.

**Tech Stack:** Python 3.12, PySerial, NDJSON/JSON, Bash, Charmbracelet Gum, pytest, GitHub Actions.

## Global Constraints

- Every ELM command that attempts a transaction must be logged once at the transport/evidence layer, including initialization and failures.
- Logging must not add or broaden transmit capabilities.
- Existing read-only allowlist and guarded maintenance boundaries remain unchanged.
- Preserve raw response evidence even when parsing or interpretation fails.
- `transactions.ndjson` is canonical; `telemetry.ndjson` remains analysis-oriented; `raw.ndjson` stays compatible during v0.2.1.
- Session metadata must identify the software/definition versions that produced an interpretation.
- Definition files are hashed; copyrighted Ford/SAE source documents are never vendored.
- Production behavior changes follow RED -> GREEN -> REFACTOR.

---

### Task 1: Canonical transport transaction recorder

**Files:**
- Create: `f150_obd/evidence.py`
- Modify: `f150_obd/transport/elm.py`
- Modify: `f150_obd/telemetry.py`
- Test: `tests/test_evidence.py`

**Interfaces:**
- Produces: `TransactionRecorder(session_dir, session_id=None)`, `record_transaction(...) -> dict`, `latest_sequence -> int`.
- `ElmSession` accepts optional recorder/context and records each `command()` call after bytes are collected or a timeout/error occurs.
- Parsed CAN frames are advisory annotations; recorder persistence must succeed even for malformed/non-CAN responses.

- [ ] **Step 1: Write failing tests** for monotonic sequence/unique transaction ID, initialization command logging, positive CAN response frame capture, `NO DATA`, and malformed response preservation.
- [ ] **Step 2: Run** `python -m pytest -q tests/test_evidence.py` and verify failures are due to missing evidence recorder behavior.
- [ ] **Step 3: Implement minimal recorder and transport integration**. Record fields: schema=`f150-obd.transaction.v2`, sequence, transaction_id, ts_tx, ts_rx, elapsed_ms, origin, mode, command, request_header, host_port, host_baud, ELM state snapshot, raw_rx, parsed frames, transport_error.
- [ ] **Step 4: Run** `python -m pytest -q tests/test_evidence.py` and existing interpreter/maintenance tests.
- [ ] **Step 5: Commit** `feat(evidence): record every ELM transaction canonically`.

### Task 2: Interpretation enrichment and compatibility projections

**Files:**
- Modify: `f150_obd/evidence.py`
- Modify: `f150_obd/server.py`
- Modify: `f150_obd/engine.py`
- Modify: `f150_obd/telemetry.py`
- Test: `tests/test_evidence_interpretation.py`

**Interfaces:**
- Produces: `TransactionRecorder.annotate(transaction_id, interpretation)` or equivalent append/update-safe association without mutating prior NDJSON lines.
- `DiagnosticEngine.query(command, ..., origin=..., mode=...)` passes caller context into transport and links semantic interpretation to the transaction.

- [ ] **Step 1: Write failing tests** proving dashboard/console/capability origins are retained, negative responses preserve raw bytes and semantic status, and telemetry still receives semantic values.
- [ ] **Step 2: Verify RED** with `python -m pytest -q tests/test_evidence_interpretation.py`.
- [ ] **Step 3: Implement minimal context propagation and interpretation association**. Prefer immutable paired events (`transaction` then `interpretation`) if an NDJSON row cannot be safely modified after append.
- [ ] **Step 4: Verify GREEN** plus `tests/test_interpreter.py tests/test_maintenance.py tests/test_formatting.py`.
- [ ] **Step 5: Commit** `feat(evidence): correlate transport records with interpretations`.

### Task 3: Reproducible session manifest

**Files:**
- Create: `f150_obd/session_manifest.py`
- Modify: `f150_obd/runtime.py`
- Modify: `f150_obd/server.py`
- Modify: `bin/f150-obd`
- Test: `tests/test_session_manifest.py`

**Interfaces:**
- Produces: `SessionManifest(session_dir, repo_root)` with `initialize()`, `update(**facts)`, `finalize()`.
- Manifest path: `<session>/session.json`.

- [ ] **Step 1: Write failing tests** for app version, git SHA fallback behavior, Python/OS metadata, definition SHA-256 hashes, adapter/host metadata, protocol/CAN metadata, VIN update, and finalized end timestamp.
- [ ] **Step 2: Verify RED** with `python -m pytest -q tests/test_session_manifest.py`.
- [ ] **Step 3: Implement manifest writer** with atomic temp-file replacement. Hash `definitions/**/*.json` relative to repository root. Never hash or copy external manuals.
- [ ] **Step 4: Wire runtime updates** after adapter open/protocol resolution and VIN discovery; finalize at shutdown.
- [ ] **Step 5: Verify GREEN** plus full Python suite and Bash syntax.
- [ ] **Step 6: Commit** `feat(session): add reproducible diagnostic session manifest`.

### Task 4: Experiment markers and Gum workflow

**Files:**
- Create: `f150_obd/markers.py`
- Modify: `f150_obd/server.py`
- Modify: `lib/diagnostics.sh`
- Modify: `bin/f150-obd`
- Test: `tests/test_markers.py`
- Test: `tests/shell/smoke.sh`

**Interfaces:**
- Produces JSONL operation: `{"op":"marker","name":"THROTTLE_BLIP","note":"..."}`.
- Marker path: `<session>/markers.ndjson`.
- Marker includes schema, ts, session_id, name, optional note, and latest transaction sequence if available.

- [ ] **Step 1: Write failing tests** for preset/custom marker persistence and latest-sequence correlation.
- [ ] **Step 2: Verify RED** with `python -m pytest -q tests/test_markers.py`.
- [ ] **Step 3: Implement marker writer/server operation** without transmitting to the adapter.
- [ ] **Step 4: Add Gum menu action** `Add Experiment Marker` with presets ENGINE_START, ENGINE_STOP, IDLE_STABLE, HOLD_1500_RPM, HOLD_2000_RPM, THROTTLE_BLIP, AC_ON, AC_OFF, BRAKE_PRESSED, BRAKE_RELEASED, TRANSMISSION_PARK, TRANSMISSION_DRIVE, CUSTOM_NOTE.
- [ ] **Step 5: Verify GREEN**, shell syntax, and no change to read-only/write guards.
- [ ] **Step 6: Commit** `feat(logging): add operator experiment markers`.

### Task 5: Field-session documentation and final verification

**Files:**
- Modify: `V0_2.md`
- Modify: `START_HERE.md`
- Modify: `CHANGELOG.md`
- Create: `docs/EVIDENCE_CAPTURE.md`
- Modify: `.github/workflows/test.yml` if required for new tests.

**Interfaces:**
- Documents the complete session artifact contract and recommended controlled data-gathering sequence.

- [ ] **Step 1: Document artifact roles**: `transactions.ndjson`, `telemetry.ndjson`, `raw.ndjson`, `markers.ndjson`, `session.json`, maintenance audits, timestamped probes.
- [ ] **Step 2: Document controlled test sequence** ignition-on/engine-off, idle, 1500 RPM, 2000 RPM, throttle blip, A/C toggle, brake toggle, with markers before each action.
- [ ] **Step 3: Run full verification**: `python -m pytest -q`, `python -m f150_obd.selftest`, `python -m py_compile ...`, `bash -n bin/f150-obd lib/*.sh tests/shell/smoke.sh`.
- [ ] **Step 4: Review the entire branch for evidence gaps, duplicated transaction records, safety regressions, and backwards compatibility.
- [ ] **Step 5: Commit** `docs: add v0.2.1 evidence collection runbook`.
