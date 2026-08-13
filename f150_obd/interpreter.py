from __future__ import annotations

from .decode.negative_response import decode_negative_response
from .decode.obd_mode01 import alternate_units, decode_value, supported_pids
from .decode.obd_mode03 import decode_dtcs
from .decode.obd_mode09 import decode_vin
from .model import DiagnosticResult
from .registry import DefinitionRegistry
from .transport.isotp import payload_from_elm


class DiagnosticInterpreter:
    def __init__(self, registry: DefinitionRegistry | None = None) -> None:
        self.registry = registry or DefinitionRegistry()

    def interpret(self, request: str, raw: str, elapsed_ms: int = 0) -> DiagnosticResult:
        req = "".join(request.upper().split())
        text = raw.strip()
        upper = text.upper()
        if not text:
            return DiagnosticResult(req, raw, False, False, "no_data", elapsed_ms=elapsed_ms)
        if "NO DATA" in upper or "UNABLE TO CONNECT" in upper:
            return DiagnosticResult(req, raw, True, False, "no_data", elapsed_ms=elapsed_ms)
        if req.startswith("AT"):
            return DiagnosticResult(
                req, raw, True, True, "positive", label="ELM327 adapter command",
                value=text, elapsed_ms=elapsed_ms,
            )

        can_id, payload = payload_from_elm(raw)
        if payload is None:
            return DiagnosticResult(req, raw, True, bool(can_id), "malformed", response_can_id=can_id, elapsed_ms=elapsed_ms)

        negative = decode_negative_response(payload)
        if negative:
            identifier = req[2:] if len(req) > 2 else None
            definition = self.registry.lookup(negative["requested_service"], identifier) if identifier else None
            return DiagnosticResult(
                request=req,
                raw_response=raw,
                transport_ok=True,
                ecu_responded=True,
                diagnostic_status="negative",
                response_can_id=can_id,
                service=negative["requested_service"],
                identifier=identifier,
                label="Diagnostic request rejected",
                source_id=definition.get("id") if definition else None,
                confidence=definition.get("confidence") if definition else None,
                negative_response_code=negative["negative_response_code"],
                elapsed_ms=elapsed_ms,
                details={"meaning": negative["meaning"]},
            )

        if payload[0] == 0x41 and len(payload) >= 2:
            pid = payload[1]
            pid_hex = f"{pid:02X}"
            definition = self.registry.lookup("01", pid_hex)
            data = payload[2:]
            if definition:
                value = decode_value(definition["formula"], data, pid)
                alt_value, alt_unit = alternate_units(definition.get("units"), value)
                details = None
                if definition["formula"] == "bitmap32":
                    details = {"supported_pids": value}
                return DiagnosticResult(
                    req, raw, True, True, "positive", response_can_id=can_id,
                    service="01", identifier=pid_hex, metric=definition.get("metric"),
                    label=definition.get("name"), value=value, unit=definition.get("units"),
                    alternate_value=alt_value, alternate_unit=alt_unit,
                    source_id=definition.get("id"), confidence=definition.get("confidence"),
                    elapsed_ms=elapsed_ms, details=details,
                )
            return DiagnosticResult(req, raw, True, True, "positive", response_can_id=can_id, service="01", identifier=pid_hex, elapsed_ms=elapsed_ms)

        if payload[0] == 0x43:
            dtcs = decode_dtcs(payload[1:])
            return DiagnosticResult(
                req, raw, True, True, "positive", response_can_id=can_id,
                service="03", metric="stored_dtcs", label="Stored emission-related DTCs",
                value=len(dtcs), unit="codes", source_id="sae.j1979.mode03",
                confidence="authoritative", elapsed_ms=elapsed_ms, details={"dtcs": dtcs},
            )

        if payload[0] == 0x49 and len(payload) >= 2 and payload[1] == 0x02:
            vin = decode_vin(payload[2:])
            definition = self.registry.lookup("09", "02")
            return DiagnosticResult(
                req, raw, True, True, "positive", response_can_id=can_id,
                service="09", identifier="02", metric="vin", label="Vehicle Identification Number",
                value=vin, source_id=definition.get("id") if definition else "sae.j1979.09.02",
                confidence=definition.get("confidence") if definition else "authoritative", elapsed_ms=elapsed_ms,
            )

        # Keep unknown positive payloads visible without inventing semantics.
        service = f"{payload[0]:02X}" if payload else None
        return DiagnosticResult(
            req, raw, True, True, "positive", response_can_id=can_id,
            service=service, value=payload.hex(" ").upper(), unit="raw-bytes", elapsed_ms=elapsed_ms,
        )


def discover_supported_pids_from_result(result: DiagnosticResult, base: int = 0) -> list[int]:
    if result.service != "01" or not result.identifier or result.details is None:
        return []
    values = result.details.get("supported_pids")
    return list(values) if isinstance(values, list) else []
