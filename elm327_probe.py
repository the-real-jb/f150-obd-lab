#!/usr/bin/env python3
"""
elm327_probe.py

Read-only ELM327/FORScan-adapter interrogation utility for Linux/Ubuntu.

Designed for a USB ELM327-compatible adapter (for example, CH340-based
PIC18F25K80 adapters) connected to a Ford diagnostic port.

The scripted probe only sends:
  * ELM AT configuration/status commands
  * OBD-II read requests
  * Optional Ford Service 0x22 read-by-identifier request (PID 0x114E)

It does NOT clear DTCs, run actuator tests, write configuration, or flash ECUs.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable, Optional

import serial
from serial import SerialException
from serial.tools import list_ports


DEFAULT_BAUDS = (38400, 9600, 115200, 57600, 19200)


@dataclass
class CommandResult:
    command: str
    response: str
    elapsed_ms: int
    ok: bool


def available_ports() -> list[str]:
    ports = []
    for p in list_ports.comports():
        ports.append(p.device)
    return sorted(ports)


def likely_elm_ports() -> list[str]:
    """
    Prefer common USB-serial device names, but keep any serial ports as fallback.
    """
    all_ports = list(list_ports.comports())

    preferred = []
    fallback = []

    for p in all_ports:
        desc = f"{p.description or ''} {p.manufacturer or ''} {p.hwid or ''}".lower()

        if (
            "ch340" in desc
            or "ch341" in desc
            or "usb serial" in desc
            or "ttyusb" in p.device.lower()
            or "ttyacm" in p.device.lower()
        ):
            preferred.append(p.device)
        else:
            fallback.append(p.device)

    return sorted(preferred) + sorted(fallback)


def clean_response(raw: str) -> str:
    """
    Normalize ELM output while preserving useful line structure.
    """
    raw = raw.replace("\x00", "")
    raw = raw.replace("\r\n", "\n").replace("\r", "\n")
    lines = [line.strip() for line in raw.split("\n")]

    # Remove empty lines and the trailing ELM prompt.
    lines = [line for line in lines if line and line != ">"]
    return "\n".join(lines).strip()


def read_until_prompt(
    ser: serial.Serial,
    timeout_s: float,
) -> str:
    deadline = time.monotonic() + timeout_s
    chunks: list[bytes] = []

    while time.monotonic() < deadline:
        waiting = ser.in_waiting
        if waiting:
            data = ser.read(waiting)
            chunks.append(data)

            if b">" in data or b">" in b"".join(chunks):
                break
        else:
            time.sleep(0.01)

    return b"".join(chunks).decode("ascii", errors="replace")


def send_command(
    ser: serial.Serial,
    command: str,
    timeout_s: float = 2.0,
    settle_s: float = 0.03,
    verbose: bool = True,
) -> CommandResult:
    command = command.strip().upper()

    ser.reset_input_buffer()
    ser.write((command + "\r").encode("ascii"))
    ser.flush()

    start = time.monotonic()
    raw = read_until_prompt(ser, timeout_s)
    elapsed_ms = round((time.monotonic() - start) * 1000)

    response = clean_response(raw)

    # If echo is still on, strip a leading copy of the command.
    response_lines = response.splitlines()
    if response_lines and response_lines[0].replace(" ", "") == command.replace(" ", ""):
        response = "\n".join(response_lines[1:]).strip()

    bad_markers = (
        "?",
        "ERROR",
        "UNABLE TO CONNECT",
        "BUS ERROR",
        "CAN ERROR",
        "STOPPED",
    )

    upper = response.upper()
    ok = bool(response) and not any(marker in upper for marker in bad_markers)

    result = CommandResult(
        command=command,
        response=response,
        elapsed_ms=elapsed_ms,
        ok=ok,
    )

    if verbose:
        status = "OK" if ok else "CHECK"
        print(f"\n[{status}] {command}  ({elapsed_ms} ms)")
        print(response or "<no response>")

    if settle_s:
        time.sleep(settle_s)

    return result


def probe_identity(
    port: str,
    baud: int,
    timeout_s: float,
) -> Optional[serial.Serial]:
    """
    Try a candidate serial port/baud without sending an ECU diagnostic request.
    Only ATI is used here.
    """
    try:
        ser = serial.Serial(
            port=port,
            baudrate=baud,
            bytesize=serial.EIGHTBITS,
            parity=serial.PARITY_NONE,
            stopbits=serial.STOPBITS_ONE,
            timeout=0.05,
            write_timeout=1.0,
        )
    except SerialException:
        return None

    try:
        # Let USB UART / MCU settle.
        time.sleep(0.15)
        result = send_command(
            ser,
            "ATI",
            timeout_s=timeout_s,
            settle_s=0,
            verbose=False,
        )

        upper = result.response.upper()

        # Many clones identify as ELM327, but some return a vendor string.
        # A printable, prompt-terminated response is enough to keep testing.
        if result.response and "ERROR" not in upper and result.response != "?":
            return ser

    except (SerialException, OSError):
        pass

    ser.close()
    return None


def open_adapter(
    requested_port: Optional[str],
    requested_baud: Optional[int],
    timeout_s: float,
) -> tuple[serial.Serial, str, int]:
    if requested_port:
        ports = [requested_port]
    else:
        ports = likely_elm_ports()

    if not ports:
        raise RuntimeError("No serial ports found.")

    bauds: Iterable[int]
    if requested_baud:
        bauds = (requested_baud,)
    else:
        bauds = DEFAULT_BAUDS

    print("Searching for ELM-compatible serial adapter...")

    for port in ports:
        for baud in bauds:
            print(f"  trying {port} @ {baud} baud")
            ser = probe_identity(port, baud, timeout_s)
            if ser:
                print(f"\nFound responsive adapter: {port} @ {baud} baud")
                return ser, port, baud

    raise RuntimeError(
        "Could not identify a responsive ELM adapter. "
        "Specify --port and --baud explicitly if needed."
    )


def run_probe(
    ser: serial.Serial,
    *,
    force_can6: bool,
    enhanced_dpfe: bool,
    timeout_s: float,
) -> list[CommandResult]:
    results: list[CommandResult] = []

    def cmd(command: str, timeout: Optional[float] = None) -> CommandResult:
        result = send_command(
            ser,
            command,
            timeout_s=timeout if timeout is not None else timeout_s,
        )
        results.append(result)
        return result

    print("\n=== Adapter initialization ===")

    # Reset can take longer than normal commands.
    cmd("ATZ", timeout=4.0)
    cmd("ATE0")
    cmd("ATL0")
    cmd("ATS1")
    cmd("ATH1")

    # Keep ELM's CAN formatting and flow-control handling enabled.
    cmd("ATCAF1")
    cmd("ATCFC1")
    cmd("ATAT1")

    if force_can6:
        print("\nForcing ISO 15765-4 CAN, 11-bit ID, 500 kbps (ELM protocol 6).")
        cmd("ATSP6")
    else:
        print("\nUsing automatic protocol detection.")
        cmd("ATSP0")

    print("\n=== Standard OBD-II read-only checks ===")

    # 0100 is useful because it also forces AUTO protocol detection to occur.
    cmd("0100", timeout=5.0)

    print("\n=== Detected protocol ===")
    cmd("ATDP")
    cmd("ATDPN")

    print("\n=== Live-data reads ===")
    cmd("010C")  # Engine RPM
    cmd("0105")  # Coolant temperature
    cmd("010D")  # Vehicle speed

    print("\n=== Vehicle identification ===")
    cmd("0902", timeout=5.0)  # VIN; can be multi-frame

    if enhanced_dpfe:
        print("\n=== Ford enhanced read-only probe ===")
        print("Targeting the PCM with 11-bit physical request ID 0x7E0.")

        # On a typical 11-bit Ford/OBD CAN setup, 0x7E0 is the PCM request ID.
        # This changes only the ELM transmit header; it does not write ECU memory.
        cmd("ATSH7E0")

        # Ford Service 0x22, identifier 0x114E (DPFEGR candidate).
        cmd("22114E", timeout=5.0)

        # Return to standard functional OBD broadcast header for future manual use.
        cmd("ATSH7DF")

    return results


def save_json(
    output_path: Path,
    *,
    port: str,
    baud: int,
    force_can6: bool,
    enhanced_dpfe: bool,
    results: list[CommandResult],
) -> None:
    payload = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "port": port,
        "baud": baud,
        "force_can_protocol_6": force_can6,
        "enhanced_dpfe_probe": enhanced_dpfe,
        "results": [asdict(r) for r in results],
    }

    output_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(f"\nSaved probe log to: {output_path}")


def interactive_shell(
    ser: serial.Serial,
    timeout_s: float,
) -> None:
    print(
        "\nInteractive ELM shell. Type ELM/OBD commands, or 'quit' to exit.\n"
        "This shell does not restrict commands; know what a command does before sending it."
    )

    while True:
        try:
            command = input("ELM> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return

        if not command:
            continue

        if command.lower() in {"quit", "exit", "q"}:
            return

        send_command(ser, command, timeout_s=timeout_s)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Read-only ELM327/FORScan adapter probe for Ubuntu/Linux."
    )

    parser.add_argument(
        "--port",
        help="Serial device, e.g. /dev/ttyUSB0. If omitted, scan likely ports.",
    )
    parser.add_argument(
        "--baud",
        type=int,
        help="Serial baud rate. If omitted, try common ELM rates.",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=2.5,
        help="Normal command timeout in seconds (default: 2.5).",
    )
    parser.add_argument(
        "--force-can6",
        action="store_true",
        help="Force ELM protocol 6: ISO 15765-4 CAN, 11-bit, 500 kbps.",
    )
    parser.add_argument(
        "--enhanced-dpfe",
        action="store_true",
        help="Also send read-only Ford Service 22 request 22114E to PCM header 0x7E0.",
    )
    parser.add_argument(
        "--interactive",
        action="store_true",
        help="Open an interactive ELM command shell after the scripted probe.",
    )
    parser.add_argument(
        "--json",
        type=Path,
        default=Path("elm327_probe.json"),
        help="JSON log path (default: elm327_probe.json).",
    )
    parser.add_argument(
        "--list-ports",
        action="store_true",
        help="List serial ports and exit.",
    )

    return parser.parse_args()


def main() -> int:
    args = parse_args()

    if args.list_ports:
        ports = list_ports.comports()
        if not ports:
            print("No serial ports found.")
            return 1

        for p in ports:
            print(
                f"{p.device}\t"
                f"{p.description or '-'}\t"
                f"{p.manufacturer or '-'}\t"
                f"{p.hwid or '-'}"
            )
        return 0

    ser: Optional[serial.Serial] = None

    try:
        ser, port, baud = open_adapter(
            requested_port=args.port,
            requested_baud=args.baud,
            timeout_s=args.timeout,
        )

        print("\nIMPORTANT:")
        print("  - Put the FORScan adapter switch in HS-CAN for the PCM test.")
        print("  - The scripted probe performs read-only diagnostic requests.")
        print("  - Do not run FORScan against the same adapter at the same time.")

        results = run_probe(
            ser,
            force_can6=args.force_can6,
            enhanced_dpfe=args.enhanced_dpfe,
            timeout_s=args.timeout,
        )

        save_json(
            args.json,
            port=port,
            baud=baud,
            force_can6=args.force_can6,
            enhanced_dpfe=args.enhanced_dpfe,
            results=results,
        )

        if args.interactive:
            interactive_shell(ser, args.timeout)

        return 0

    except PermissionError as exc:
        print(f"Permission error: {exc}", file=sys.stderr)
        print(
            "On Ubuntu, add your user to the dialout group:\n"
            "  sudo usermod -aG dialout \"$USER\"\n"
            "Then log out and back in.",
            file=sys.stderr,
        )
        return 2

    except (RuntimeError, SerialException, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    finally:
        if ser and ser.is_open:
            ser.close()


if __name__ == "__main__":
    raise SystemExit(main())
