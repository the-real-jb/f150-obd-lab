from __future__ import annotations


def decode_vin(data: bytes) -> str:
    payload = data
    if payload and payload[0] in range(1, 10):
        payload = payload[1:]
    text = payload.decode("ascii", errors="ignore").replace("\x00", "").strip()
    return "".join(ch for ch in text if ch.isalnum())
