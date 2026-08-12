# COMMAND REFERENCE — ELM327, OBD-II, and Ford Diagnostic Reads

This document explains the command families used by the F150 OBD Lab and the expected forms of common responses.

It is intentionally focused on commands relevant to our current read-only diagnostic workflow.

## 1. Two different command languages

When typing into an ELM327 terminal, commands generally fall into two categories.

### ELM327 `AT` commands

Commands beginning with `AT` configure or interrogate the **adapter itself**.

Examples:

```text
ATI
ATDP
ATH1
ATSP6
```

These do not represent OBD diagnostic services by themselves. They tell the ELM327 how to communicate, format data, display headers, select protocols, etc.

### Vehicle diagnostic requests

Hexadecimal commands such as:

```text
010C
03
0902
22114E
```

are passed through the ELM327 toward the vehicle ECU/network.

The first byte generally identifies the diagnostic mode/service and the remaining bytes identify a PID, DID, subfunction, or other service data.

---

# 2. Core ELM327 AT commands

## `ATI` — Identify adapter

```text
ATI
```

Purpose: asks the ELM327-compatible adapter for its identification/version string.

Typical response:

```text
ELM327 v1.5
```

Clones may return different version/vendor text.

Safety: **READ-ONLY / safe for initial testing**.

---

## `ATZ` — Reset adapter

```text
ATZ
```

Purpose: resets the ELM interpreter and returns adapter settings toward defaults.

Typical result:

```text
ELM327 vX.X
```

This resets the adapter, not the vehicle ECU.

Safety: adapter-state change only; used during initialization.

---

## `ATE0` / `ATE1` — Command echo

```text
ATE0
ATE1
```

- `ATE0` disables echo of commands sent to the adapter.
- `ATE1` enables echo.

`ATE0` is useful for scripts because replies are easier to parse.

Safety: adapter formatting behavior only.

---

## `ATL0` / `ATL1` — Linefeeds

```text
ATL0
ATL1
```

- `ATL0` disables linefeed characters.
- `ATL1` enables linefeeds.

Safety: output-formatting only.

---

## `ATS0` / `ATS1` — Spaces in responses

```text
ATS0
ATS1
```

- `ATS0` removes spaces between displayed hex bytes.
- `ATS1` displays spaces.

Example with spaces:

```text
41 0C 1A F8
```

Safety: output-formatting only.

---

## `ATH0` / `ATH1` — CAN/message headers

```text
ATH0
ATH1
```

- `ATH0` hides message headers.
- `ATH1` displays message headers.

Headers are very useful for determining which ECU answered a request.

Example conceptual CAN response with headers enabled:

```text
7E8 04 41 0C 1A F8
```

The exact formatting depends on adapter settings.

Safety: display-formatting only.

---

## `ATDP` — Describe active protocol

```text
ATDP
```

Purpose: prints the currently selected/detected OBD protocol in human-readable form.

Expected for our initial F-150 PCM work:

```text
ISO 15765-4 (CAN 11/500)
```

Exact wording varies by adapter.

Safety: **READ-ONLY**.

---

## `ATDPN` — Active protocol number

```text
ATDPN
```

Purpose: returns the current ELM protocol number.

For ELM327 protocol numbering:

```text
6 = ISO 15765-4 CAN, 11-bit ID, 500 kbaud
```

When auto-selection is active, some ELM versions may prefix the result with `A` to indicate automatic selection.

Safety: **READ-ONLY**.

---

## `ATSP0` — Automatic protocol selection

```text
ATSP0
```

Purpose: asks the ELM327 to automatically determine the vehicle protocol when communication is attempted.

This is the project's normal default.

Safety: adapter configuration; does not itself write ECU configuration.

---

## `ATSP6` — Force CAN 11-bit / 500 kbaud

```text
ATSP6
```

Purpose: explicitly selects ELM protocol 6:

```text
ISO 15765-4 CAN
11-bit identifiers
500 kbaud
```

Useful when auto-detection fails or when intentionally testing the expected PCM network.

Safety: adapter communication configuration. It changes how the adapter talks to the network, not PCM calibration.

---

## `ATCAF0` / `ATCAF1` — CAN automatic formatting

```text
ATCAF0
ATCAF1
```

- `ATCAF1` enables ELM CAN automatic formatting.
- `ATCAF0` disables automatic formatting and exposes more of the raw CAN/ISO-TP framing details.

For normal diagnostic reads, `ATCAF1` is generally easier.

Safety: adapter framing/format behavior.

---

## `ATCFC0` / `ATCFC1` — CAN flow control

```text
ATCFC0
ATCFC1
```

- `ATCFC1` enables ELM automatic CAN flow-control handling.
- `ATCFC0` disables it.

Automatic flow control is useful for multi-frame ISO-TP replies such as VIN and some enhanced diagnostic responses.

Safety: adapter transport behavior. Incorrect flow-control configuration can break a diagnostic exchange even though it does not inherently modify ECU data.

---

## `ATAT0`, `ATAT1`, `ATAT2` — Adaptive timing

```text
ATAT0
ATAT1
ATAT2
```

These configure ELM327 adaptive response timing.

- `ATAT0` disables adaptive timing.
- `ATAT1` uses normal adaptive timing.
- `ATAT2` uses a more aggressive adaptation strategy.

The project normally uses `ATAT1`.

Safety: adapter timing behavior only.

---

## `ATSHxxx` — Set transmit header

Example:

```text
ATSH7E0
```

Purpose: changes the header/address the ELM uses for subsequent messages.

Common 11-bit OBD CAN conventions include:

```text
7DF   functional/broadcast diagnostic request
7E0   common physical PCM request ID
7E8   common PCM response ID
```

These IDs are conventions used on many ISO 15765-4 vehicles and should be verified from actual traffic.

Safety: **advanced adapter configuration**. Changing a header does not itself perform a write, but it changes which ECU receives subsequent commands. For that reason the current read-only shell may intentionally restrict `ATSH`.

---

## `ATMA` — Monitor All

```text
ATMA
```

Purpose: instructs the ELM327 to monitor received bus traffic continuously.

Useful for passive observation and discovering CAN IDs.

Exit behavior varies by adapter; typically another character/command interrupts monitoring.

Safety: intended as passive monitoring, but it changes adapter operating mode and should be used deliberately rather than during the first diagnostic run.

---

# 3. Standard OBD-II services used by this project

SAE J1979 defines the generic OBD diagnostic test modes used for legislated emissions-related diagnostics.

Relevant modes include:

```text
01  Current powertrain diagnostic data
02  Freeze-frame data
03  Stored emission-related DTCs
04  Clear/reset emission-related diagnostic information
06  On-board monitor test results
07  DTCs detected during current/recent drive cycle
08  Control of an onboard system/test/component
09  Vehicle information
```

Our first-run workflow primarily uses Modes `01`, `03`, and `09`.

Mode `04` is deliberately blocked in READ-ONLY mode because it clears diagnostic information. Mode `08` is also not part of the read-only workflow because it can command onboard systems/tests.

---

# 4. Mode 01 — Current data

Generic form:

```text
01 PP
```

Where `PP` is the PID.

A positive response normally changes service byte `01` to `41`:

```text
41 PP ...data...
```

## `0100` — Supported PIDs 01-20

```text
0100
```

Purpose: asks which Mode 01 PIDs from `0x01` through `0x20` are supported.

Typical response form:

```text
41 00 AA BB CC DD
```

The four data bytes are a bitmask. Each bit indicates support for one PID in the range.

This is an excellent first vehicle-connectivity test.

---

## `010C` — Engine RPM

```text
010C
```

Positive response:

```text
41 0C A B
```

Formula:

```text
RPM = ((A * 256) + B) / 4
```

Example:

```text
41 0C 0B B8
```

`0x0BB8 = 3000`, therefore:

```text
3000 / 4 = 750 RPM
```

Expected engine OFF: approximately `0 RPM`.

Expected engine running at idle: non-zero, typically hundreds of RPM.

---

## `0105` — Engine coolant temperature

```text
0105
```

Positive response:

```text
41 05 A
```

Formula:

```text
°C = A - 40
```

Example:

```text
41 05 7B
```

`0x7B = 123`, therefore:

```text
123 - 40 = 83 °C
```

---

## `010D` — Vehicle speed

```text
010D
```

Positive response:

```text
41 0D A
```

Formula:

```text
km/h = A
```

While parked, expected value is `0`.

---

# 5. Mode 03 — Stored DTCs

```text
03
```

Purpose: requests stored emission-related diagnostic trouble codes.

Typical positive response begins:

```text
43 ...
```

No stored codes may produce an empty/zero-code payload depending on ECU and adapter formatting.

Safety: **READ-ONLY**.

---

# 6. Mode 04 — Clear diagnostic information

```text
04
```

Purpose: clears/resets emission-related diagnostic information.

This can erase DTCs and readiness-related diagnostic state.

Safety: **STATE CHANGING — BLOCKED by the F150 OBD Lab READ-ONLY console.**

Expected project behavior:

```text
BLOCKED
Command was NOT sent to the adapter.
```

---

# 7. Mode 09 — Vehicle information

## `0902` — VIN

```text
0902
```

Purpose: requests Vehicle Identification Number information through generic OBD.

Positive response begins with Mode 09's positive response service:

```text
49 02 ...
```

VIN responses are often long enough to require multiple CAN/ISO-TP frames. With automatic formatting and flow control enabled, the ELM327 can normally reassemble/present these responses for the host.

Safety: **READ-ONLY**.

---

# 8. Service 0x22 — Enhanced / Read Data By Identifier

Our Ford research uses requests of the form:

```text
22 HH LL
```

`0x22` is commonly used as **ReadDataByIdentifier** in UDS-style diagnostics, where `HH LL` form a 16-bit Data Identifier (DID). OEM diagnostic implementations may define proprietary identifiers and scaling.

A positive response conventionally adds `0x40` to the service ID:

```text
22 -> 62
```

So:

```text
22 11 4E
```

may produce:

```text
62 11 4E ...data...
```

A standard negative diagnostic response can take the form:

```text
7F 22 NRC
```

where `NRC` is the negative-response code.

## `22114E` — Current Ford experiment

```text
22114E
```

Current project interpretation:

```text
Service   0x22
ID        0x114E
Candidate DPFEGR / Differential Pressure Feedback EGR input
```

The ID is being tested against this specific truck. It is not assumed to be universally supported across Ford calibrations.

Possible useful results:

```text
62 11 4E ...   positive response
7F 22 ...      explicit ECU rejection/negative response
NO DATA        no reply/unsupported/addressing issue
```

All three outcomes are diagnostically useful during protocol research.

---

# 9. Functional vs physical CAN addressing

Generic OBD over 11-bit CAN commonly uses functional request ID:

```text
7DF
```

A common physical PCM request/response pair is:

```text
Tester -> PCM   7E0
PCM -> Tester   7E8
```

Do not assume these IDs for every module. Header display (`ATH1`) and captured traffic should be used to verify actual responders.

---

# 10. Reading response patterns

## Positive response

Many diagnostic services encode a positive response by adding `0x40` to the request service.

Examples:

```text
01 -> 41
03 -> 43
09 -> 49
22 -> 62
```

## Negative response

UDS-style negative response form:

```text
7F <requested-service> <negative-response-code>
```

Example:

```text
7F 22 31
```

means the ECU generated a negative response to Service `0x22`. The exact NRC interpretation should be checked against the applicable diagnostic standard/implementation.

## `NO DATA`

`NO DATA` is an ELM-level result indicating no acceptable vehicle response was obtained within the adapter's conditions/timing.

It does **not** automatically prove the ECU is absent or the network is broken. Causes can include unsupported PID/DID, wrong addressing, wrong protocol, ignition state, module state, or timing.

---

# 11. Recommended manual first-run command sequence

Inside the green READ-ONLY console:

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

Interpretation:

```text
ATI      prove adapter communication
ATDP     display active protocol
ATDPN    display protocol number
0100     prove PCM generic OBD response + discover PID support
010C     RPM
0105     coolant temperature
010D     vehicle speed
03       stored emission-related DTCs
0902     VIN
22114E   Ford enhanced data experiment
```

Then deliberately test the local safety guard with:

```text
04
```

Expected:

```text
BLOCKED
Command was NOT sent to the adapter.
```

---

# 12. Safety classification summary

| Command | Purpose | Initial workflow |
|---|---|---|
| `ATI` | Adapter identity | Safe/read-only |
| `ATDP` | Protocol description | Safe/read-only |
| `ATDPN` | Protocol number | Safe/read-only |
| `ATH0/1` | Header display | Safe/read-only |
| `ATSP0/6` | Adapter protocol selection | Allowed adapter configuration |
| `ATCAF0/1` | CAN formatting | Allowed adapter configuration |
| `ATCFC0/1` | CAN flow control | Allowed adapter configuration |
| `ATSHxxx` | Change transmit header/address | Advanced; restrict initially |
| `ATMA` | Monitor bus | Passive-oriented but advanced mode |
| `0100` | Supported PIDs | Safe/read-only |
| `010C` | RPM | Safe/read-only |
| `0105` | Coolant | Safe/read-only |
| `010D` | Speed | Safe/read-only |
| `03` | Read stored DTCs | Safe/read-only |
| `04` | Clear diagnostic information | **Blocked/state-changing** |
| `0902` | VIN | Safe/read-only |
| `22xxxx` | Enhanced data read | Read-oriented; identifier-specific |

---

# 13. References

Primary references used for this document:

- Elm Electronics, **ELM327 OBD to RS232 Interpreter datasheet**, especially the AT-command, protocol-selection, CAN formatting, flow-control, header, and timing sections.
- SAE International **SAE J1979 — E/E Diagnostic Test Modes**, which defines generic emissions-related OBD modes such as 01, 03, 04, and 09 and their request/response structure.
- SAE **J1979-DA Digital Annex**, which carries the standardized OBD data definitions/PID details.
- ISO 14229 / UDS diagnostic-service conventions for Service `0x22` ReadDataByIdentifier and positive/negative response formats.

Useful public references found during project research include the Elm Electronics ELM327 datasheet mirrors, SAE Mobilus J1979/J1979-DA pages, and current UDS protocol references.

## Project rule

When documentation, a clone adapter, or observed vehicle behavior disagree, preserve the raw capture and treat the **actual truck response** as the evidence to investigate. Do not guess a decode or scaling value.