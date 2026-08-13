from __future__ import annotations


def interpretation_note(service: str, identifier: str | None = None) -> str:
    target = f" service 0x{service.upper()}" + (f" identifier 0x{identifier.upper()}" if identifier else "")
    return (
        f"Ford/J2190-era enhanced diagnostic{target}. "
        "No scaling or write semantics are asserted unless a verified Ford registry entry exists."
    )
