from __future__ import annotations

from typing import Any


def supported_pids(data: bytes, base: int = 0) -> list[int]:
    if len(data) < 4:
        return []
    bitmap = int.from_bytes(data[:4], "big")
    return [base + bit + 1 for bit in range(32) if bitmap & (1 << (31 - bit))]


def _monitor_status(data: bytes) -> dict[str, Any]:
    if len(data) < 4:
        return {"raw": data.hex().upper()}
    a, b, c, d = data[:4]
    return {
        "mil_on": bool(a & 0x80),
        "dtc_count": a & 0x7F,
        "spark_ignition": not bool(b & 0x08),
        "raw": bytes((a, b, c, d)).hex().upper(),
    }


def decode_value(formula: str, data: bytes, pid: int) -> Any:
    a = data[0] if data else 0
    b = data[1] if len(data) > 1 else 0
    if formula == "A*100/255":
        return a * 100.0 / 255.0
    if formula == "A-40":
        return a - 40
    if formula == "(A-128)*100/128":
        return (a - 128) * 100.0 / 128.0
    if formula == "(256*A+B)/4":
        return (256 * a + b) / 4.0
    if formula == "A":
        return a
    if formula == "A/2-64":
        return a / 2.0 - 64.0
    if formula == "(256*A+B)/100":
        return (256 * a + b) / 100.0
    if formula == "bitmap32":
        return supported_pids(data, base=pid)
    if formula == "monitor_status":
        return _monitor_status(data)
    raise ValueError(f"unsupported formula: {formula}")


def alternate_units(unit: str | None, value: Any) -> tuple[Any, str | None]:
    if not isinstance(value, (int, float)):
        return None, None
    if unit == "degC":
        return value * 9.0 / 5.0 + 32.0, "degF"
    if unit == "km/h":
        return value * 0.621371, "mph"
    return None, None
