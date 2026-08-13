from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any


@dataclass(frozen=True)
class DiagnosticResult:
    request: str
    raw_response: str
    transport_ok: bool
    ecu_responded: bool
    diagnostic_status: str
    request_can_id: str | None = None
    response_can_id: str | None = None
    service: str | None = None
    identifier: str | None = None
    metric: str | None = None
    label: str | None = None
    value: int | float | str | None = None
    unit: str | None = None
    alternate_value: int | float | str | None = None
    alternate_unit: str | None = None
    source_id: str | None = None
    confidence: str | None = None
    negative_response_code: str | None = None
    elapsed_ms: int = 0
    details: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
