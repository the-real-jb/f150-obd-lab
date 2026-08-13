from __future__ import annotations

from typing import Any


DISPLAY_ORDER = [
    "engine_rpm", "vehicle_speed", "engine_load", "throttle_position",
    "coolant_temp", "intake_air_temp", "maf", "timing_advance",
    "stft_b1", "ltft_b1", "stft_b2", "ltft_b2",
]


def _number(value: Any, unit: str | None) -> str:
    if isinstance(value, float):
        if unit == "rpm":
            return f"{value:,.0f}"
        return f"{value:,.1f}"
    return str(value)


def format_result(result: dict[str, Any]) -> str:
    if result.get("type") == "error":
        return f"ERROR: {result.get('error', 'unknown error')}"
    lines: list[str] = []
    label = result.get("label") or result.get("metric") or "Diagnostic response"
    lines.append(str(label))
    lines.append("─" * min(56, max(24, len(str(label)) + 4)))
    status = result.get("diagnostic_status")
    if status == "negative":
        lines.append("Status         Negative response")
        lines.append(f"Service        0x{result.get('service') or '??'}")
        if result.get("identifier"):
            lines.append(f"Identifier     0x{result['identifier']}")
        lines.append(f"NRC            0x{result.get('negative_response_code') or '??'}")
        lines.append("Definition     Protocol-specific meaning not asserted without validated Ford/J2190 provenance")
    else:
        value = result.get("value")
        unit = result.get("unit")
        if value is not None:
            suffix = f" {unit}" if unit and unit not in {"degC", "degF"} else ""
            if unit == "degC":
                suffix = " °C"
            lines.append(f"Value          {_number(value, unit)}{suffix}")
        if result.get("alternate_value") is not None:
            alt_unit = result.get("alternate_unit")
            suffix = " °F" if alt_unit == "degF" else (" mph" if alt_unit == "mph" else f" {alt_unit or ''}")
            lines.append(f"               {_number(result['alternate_value'], alt_unit)}{suffix}")
        lines.append(f"Status         {status or 'unknown'}")
    if result.get("response_can_id"):
        lines.append(f"CAN response   0x{result['response_can_id']}")
    if result.get("service"):
        lines.append(f"Service        0x{result['service']}")
    if result.get("identifier"):
        lines.append(f"PID/ID         0x{result['identifier']}")
    if result.get("source_id"):
        lines.append(f"Authority      {result['source_id']}")
    details = result.get("details") or {}
    if details.get("dtcs") is not None:
        codes = details.get("dtcs") or []
        lines.append("DTCs           " + (", ".join(codes) if codes else "None reported"))
    lines.append(f"Latency        {result.get('elapsed_ms', 0)} ms")
    if result.get("raw_response"):
        lines.append("Raw")
        lines.extend(f"  {line}" for line in str(result["raw_response"]).splitlines())
    return "\n".join(lines)


def snapshot_rows(snapshot: dict[str, Any]) -> list[tuple[str, str]]:
    values = snapshot.get("values") or {}
    rows: list[tuple[str, str]] = []
    for metric in DISPLAY_ORDER:
        result = values.get(metric)
        if not result:
            continue
        label = result.get("label") or metric
        value = result.get("value")
        unit = result.get("unit")
        if unit == "degC" and result.get("alternate_value") is not None:
            display = f"{_number(result['alternate_value'], 'degF')} °F / {_number(value, unit)} °C"
        elif unit == "km/h" and result.get("alternate_value") is not None:
            display = f"{_number(result['alternate_value'], 'mph')} mph / {_number(value, unit)} km/h"
        else:
            suffix = "°" if unit == "deg" else (f" {unit}" if unit else "")
            display = f"{_number(value, unit)}{suffix}"
        rows.append((label, display))
    transport = snapshot.get("transport") or {}
    rows.extend([
        ("CAN", f"{transport.get('can_id_width', 11)}-bit / {transport.get('can_bitrate', 0):,} bit/s"),
        ("Host Serial", f"{transport.get('host_baud', 0):,} baud"),
        ("Avg latency", f"{transport.get('average_latency_ms', 0)} ms"),
        ("Timeouts", str(transport.get("timeouts", 0))),
    ])
    return rows
