from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class FordEnhancedContext:
    semantic_protocol: str = "ford_j2190_or_vendor_specific"
    note: str = (
        "Ford enhanced diagnostics for this model year are J2190-era. "
        "Do not infer modern UDS semantics from service byte 0x22 alone."
    )


def classify(service: str) -> FordEnhancedContext | None:
    if service.upper() in {"20", "21", "22", "23", "2F", "30", "31", "3B"}:
        return FordEnhancedContext()
    return None
