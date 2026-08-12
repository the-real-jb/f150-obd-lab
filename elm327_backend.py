#!/usr/bin/env python3
"""Machine-readable backend used by the Gum shell.

Keeps the original elm327_probe.py focused on its standalone workflow while
reusing its serial primitives for discovery and one-command transactions.
"""
from __future__ import annotations

import argparse
import json
import time
from dataclasses import asdict
from pathlib import Path

import serial
from serial import SerialException
from serial.tools import list_ports

import elm327_probe as probe


def stable_device_map() -> dict[str, str]:
    mapping: dict[str, str] = {}
    root = Path("/dev/serial/by-id")
    if not root.exists():
        return mapping
    for link in root.iterdir():
        try:
            mapping[str(link.resolve())] = str(link)
        except OSError:
            pass
    return mapping


def discover(timeout_s: float) -> list[dict]:
    stable = stable_device_map()
    records: list[dict] = []
    for p in list_ports.comports():
        detected_baud = None
        identity = ""
        responsive = False
        for baud in probe.DEFAULT_BAUDS:
            ser = probe.probe_identity(p.device, baud, timeout_s)
            if ser is None:
                continue
            try:
                result = probe.send_command(
                    ser, "ATI", timeout_s=timeout_s, settle_s=0, verbose=False
                )
                identity = result.response
            finally:
                ser.close()
            detected_baud = baud
            responsive = True
            break
        records.append(
            {
                "stable_id": stable.get(str(Path(p.device).resolve()), p.device),
                "device": p.device,
                "description": p.description or "",
                "manufacturer": p.manufacturer or "",
                "vid": p.vid,
                "pid": p.pid,
                "responsive": responsive,
                "detected_baud": detected_baud,
                "identity": identity,
            }
        )
    return records


def single_command(port: str, baud: int, timeout_s: float, command: str):
    ser = serial.Serial(
        port=port,
        baudrate=baud,
        bytesize=serial.EIGHTBITS,
        parity=serial.PARITY_NONE,
        stopbits=serial.STOPBITS_ONE,
        timeout=0.05,
        write_timeout=1.0,
    )
    try:
        time.sleep(0.08)
        return probe.send_command(
            ser, command, timeout_s=timeout_s, settle_s=0, verbose=False
        )
    finally:
        ser.close()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--discover-json", action="store_true")
    parser.add_argument("--port")
    parser.add_argument("--baud", type=int)
    parser.add_argument("--timeout", type=float, default=2.5)
    parser.add_argument("--command")
    args = parser.parse_args()

    try:
        if args.discover_json:
            print(json.dumps(discover(min(args.timeout, 0.8)), indent=2))
            return 0
        if args.command:
            if not args.port or not args.baud:
                parser.error("--command requires --port and --baud")
            result = single_command(args.port, args.baud, args.timeout, args.command)
            print(json.dumps(asdict(result)))
            return 0 if result.ok else 1
        parser.error("choose --discover-json or --command")
    except (SerialException, OSError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
