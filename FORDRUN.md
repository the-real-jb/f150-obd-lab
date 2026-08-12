# FORDRUN — Ford-Specific Read-Only Session

Use this after `FIRSTRUN.md` has established reliable standard OBD communication with the truck.

The purpose of this run is to move from generic SAE OBD-II reads into Ford-specific PCM research while remaining read-only.

## Preconditions

Before starting, confirm:

```text
Adapter      CONNECTED
Mode         READ-ONLY
Protocol     ISO 15765-4 CAN, 11-bit, 500 kbps (expected)
0100         responds
010C         responds
```

If standard OBD is not working, stop and return to `FIRSTRUN.md`.

## 1. Hardware state

- FORScan/ELM327 switch: **HS-CAN**
- Adapter connected to DLC
- USB connected to Ubuntu laptop
- Ignition: **RUN**
- Engine can be OFF for the first Ford-specific request

## 2. Launch

```bash
cd ~/projects/f150-obd-lab
./bin/f150-obd
```

Confirm the dashboard remains in:

```text
READ-ONLY
```

## 3. Reconfirm protocol

Choose:

```text
Vehicle / Protocol Information
```

Or use the read-only console:

```text
ATDP
ATDPN
```

Expected protocol family:

```text
ISO 15765-4 CAN 11/500
```

ELM327 protocol number `6` conventionally represents ISO 15765-4 CAN, 11-bit identifiers, 500 kbaud.

## 4. Ford enhanced PID probe

Choose:

```text
Ford Enhanced PID Probe
```

The current experiment requests:

```text
22 11 4E
```

Interpreted as:

```text
22       read data by identifier / enhanced data request
11 4E    candidate Ford identifier 0x114E
```

The project currently labels this candidate as:

```text
DPFEGR — Differential Pressure Feedback EGR input
```

This identifier is being treated as an experiment for this exact truck/calibration, not as a guaranteed supported parameter.

## 5. Expected response patterns

### Positive response

A positive response to Service `0x22` is expected to begin with:

```text
62 11 4E ...
```

`0x62` is the positive-response SID corresponding to request SID `0x22`.

The remaining bytes are the value payload and must be interpreted using the correct Ford scaling for the identifier.

### Negative response

A diagnostic negative response may look like:

```text
7F 22 XX
```

Where `XX` is a negative-response code.

This is still useful: it proves the ECU heard the request and deliberately rejected or could not service it.

### No response / NO DATA

You may see:

```text
NO DATA
```

or a timeout.

That can mean the identifier is unsupported, the addressing/header is wrong, the module does not use that DID, or the request format is not valid for this calibration.

Do not treat a failure of `22114E` as a failure of the overall OBD/CAN interface.

## 6. Manual Service 22 check

Enter:

```text
ELM Read-Only Console
```

Then:

```text
22114E
```

Expected useful outcomes:

```text
62 11 4E ...   supported / positive response
7F 22 ...      ECU negative response
NO DATA        no supported response observed
```

The command should be allowed by the read-only grammar because Service `0x22` is being used for data reads only.

## 7. PCM physical header experiment

The ELM327 can set an explicit CAN transmit header with `ATSH`.

For a typical 11-bit OBD CAN layout, a common physical request ID to the PCM is:

```text
7E0
```

and a common PCM response ID is:

```text
7E8
```

If we need to test physical addressing later, the conceptual sequence is:

```text
ATSH7E0
22114E
```

Then restore generic functional OBD addressing before generic OBD work, commonly:

```text
ATSH7DF
```

**Important:** the current read-only allowlist may intentionally reject `ATSH` until we explicitly approve and test header-changing behavior in the shell. Do not switch to unrestricted mode just to bypass that design choice during the first Ford run.

The existing scripted enhanced probe already owns the header behavior required for its current experiment.

## 8. Capture headers for research

The ELM327 command:

```text
ATH1
```

enables display of message headers.

Then issue a known safe query such as:

```text
010C
```

A CAN response may reveal identifiers such as `7E8`, depending on adapter formatting and automatic formatting settings.

Return to normal header display if desired:

```text
ATH0
```

This is useful for learning which ECU actually responded.

## 9. Compare generic and enhanced behavior

A good research sequence is:

```text
0100
010C
0902
22114E
```

Record which commands:

- return data
- return a negative response
- return `NO DATA`
- take significantly longer than others

Those differences help distinguish transport problems from unsupported Ford identifiers.

## 10. Engine-running Ford capture

Once the enhanced query has been tested engine-off:

1. Return to dashboard.
2. Start engine.
3. Re-run **Quick Diagnostic Probe**.
4. Re-run **Ford Enhanced PID Probe**.
5. Compare the new enhanced response against the engine-off capture.

If `0x114E` returns meaningful changing data, preserve both captures for later scaling analysis.

## 11. Preserve the session

Useful outputs may include:

```text
~/.local/state/f150-obd/sessions/<session>/session.log
~/.local/state/f150-obd/sessions/<session>/commands.log
~/.local/state/f150-obd/sessions/<session>/probe.json
~/.local/state/f150-obd/sessions/<session>/enhanced-probe.json
```

Do not edit the raw capture files before analysis. Copy them if you want annotated versions.

## 12. What we learn from this run

A successful Ford-specific session should answer some of these questions:

- Does the PCM accept Service `0x22` on this truck?
- Does identifier `0x114E` return data?
- What CAN response ID answers the request?
- Does the response differ engine-off vs engine-running?
- Does the ELM clone handle multi-frame responses correctly?
- Do we need physical PCM addressing for Ford enhanced data?

These answers feed directly into the later MCP2515/Arduino implementation.