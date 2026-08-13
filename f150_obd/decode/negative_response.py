from __future__ import annotations


def decode_negative_response(payload: bytes) -> dict[str, str] | None:
    if len(payload) < 3 or payload[0] != 0x7F:
        return None
    return {
        "requested_service": f"{payload[1]:02X}",
        "negative_response_code": f"{payload[2]:02X}",
        "meaning": "Protocol-specific meaning not asserted until validated against the applicable Ford/J2190 source.",
    }
