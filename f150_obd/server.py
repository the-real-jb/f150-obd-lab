from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from .interpreter import DiagnosticInterpreter
from .telemetry import TelemetryWriter, TransportStats
from .transport.elm import ElmSession


DASHBOARD_PIDS = ["04", "05", "06", "07", "08", "09", "0C", "0D", "0E", "0F", "10", "11"]
FREEZE_FRAME_PIDS = ["02", "04", "05", "06", "07", "08", "09", "0C", "0D", "0E", "0F", "10", "11"]


class DiagnosticEngine:
    def __init__(
        self,
        port: str,
        baud: int,
        timeout: float,
        protocol: str = "auto",
        session_dir: str | None = None,
        session_id: str | None = None,
    ) -> None:
        self.session = ElmSession(port, baud, timeout)
        self.protocol = protocol
        self.interpreter = DiagnosticInterpreter()
        self.telemetry = TelemetryWriter(session_dir)
        self.session_id = session_id
        self.stats = TransportStats(host_baud=baud)
        self.supported_pids: set[int] = set()

    def open(self) -> None:
        self.session.open()
        self.session.initialize(self.protocol)

    def close(self) -> None:
        self.session.close()

    def query(self, command: str, interpret: bool = True) -> dict[str, Any]:
        response = self.session.command(command)
        if not interpret:
            return {
                "type": "raw_response",
                "command": response.command,
                "response": response.response,
                "elapsed_ms": response.elapsed_ms,
            }
        result = self.interpreter.interpret(response.command, response.response, response.elapsed_ms)
        self.stats.record(result)
        self.telemetry.write_result(result, self.session_id)
        payload = result.to_dict()
        payload["type"] = "diagnostic_result"
        return payload

    def discover_pids(self) -> dict[str, Any]:
        found: set[int] = set()
        base = 0
        while base <= 0xE0:
            result = self.query(f"01{base:02X}")
            if result.get("diagnostic_status") != "positive":
                break
            values = (result.get("details") or {}).get("supported_pids") or []
            values = [int(value) for value in values]
            found.update(values)
            next_pid = base + 0x20
            if next_pid not in found:
                break
            base = next_pid
        self.supported_pids = found
        return {
            "type": "supported_pids",
            "pids": [f"{pid:02X}" for pid in sorted(found)],
            "dashboard_pids": [pid for pid in DASHBOARD_PIDS if int(pid, 16) in found],
        }

    def snapshot(self) -> dict[str, Any]:
        if not self.supported_pids:
            self.discover_pids()
        values: dict[str, Any] = {}
        for pid in DASHBOARD_PIDS:
            if int(pid, 16) not in self.supported_pids:
                continue
            result = self.query(f"01{pid}")
            metric = result.get("metric") or f"pid_{pid.lower()}"
            values[metric] = result
        return {"type": "snapshot", "values": values, "transport": self.stats.snapshot()}

    def clear_emission_dtcs(self, confirmed: bool) -> dict[str, Any]:
        if not confirmed:
            return {"type": "maintenance", "ok": False, "reason": "explicit_confirmation_required"}

        before = {
            "stored_dtcs": self.query("03"),
            "monitor_status": self.query("0101"),
            "rpm": self.query("010C"),
            "fuel_trims": [self.query(command) for command in ("0106", "0107", "0108", "0109")],
            "freeze_frame": [self.query(f"02{pid}") for pid in FREEZE_FRAME_PIDS],
        }
        rpm_value = before["rpm"].get("value")
        if not isinstance(rpm_value, (int, float)) or rpm_value != 0:
            audit = {
                "action": "clear_emission_dtcs",
                "executed": False,
                "reason": "engine_rpm_not_zero",
                "before": before,
                "authority": ["sae.j1979.mode04", "ford.2004.f150.pcm.clear_dtcs"],
            }
            path = self.telemetry.write_maintenance_audit(audit)
            return {"type": "maintenance", "ok": False, "reason": "engine_rpm_not_zero", "audit_file": str(path) if path else None}

        raw_action = self.session.command("04")
        after = {
            "stored_dtcs": self.query("03"),
            "monitor_status": self.query("0101"),
        }
        audit = {
            "action": "clear_emission_dtcs",
            "executed": True,
            "authority": ["sae.j1979.mode04", "ford.2004.f150.pcm.clear_dtcs"],
            "safety_interlock": "engine_rpm_equals_zero_project_policy",
            "before": before,
            "command": "04",
            "raw_response": raw_action.response,
            "elapsed_ms": raw_action.elapsed_ms,
            "after": after,
        }
        path = self.telemetry.write_maintenance_audit(audit)
        remaining = (after["stored_dtcs"].get("details") or {}).get("dtcs") or []
        return {
            "type": "maintenance",
            "ok": len(remaining) == 0,
            "action": "clear_emission_dtcs",
            "remaining_dtcs": remaining,
            "audit_file": str(path) if path else None,
            "raw_response": raw_action.response,
        }

    def handle(self, request: dict[str, Any]) -> dict[str, Any]:
        op = request.get("op")
        if op == "query":
            return self.query(str(request.get("command", "")), bool(request.get("interpret", True)))
        if op == "discover_pids":
            return self.discover_pids()
        if op == "snapshot":
            return self.snapshot()
        if op == "stats":
            return {"type": "stats", "transport": self.stats.snapshot()}
        if op == "clear_emission_dtcs":
            return self.clear_emission_dtcs(bool(request.get("confirmed", False)))
        if op == "shutdown":
            return {"type": "shutdown", "ok": True}
        return {"type": "error", "error": f"unknown operation: {op}"}


def serve(engine: DiagnosticEngine) -> int:
    engine.open()
    try:
        for line in sys.stdin:
            try:
                request = json.loads(line)
                response = engine.handle(request)
            except Exception as exc:  # keep protocol alive and return structured errors
                response = {"type": "error", "error": str(exc)}
            print(json.dumps(response, separators=(",", ":")), flush=True)
            if request.get("op") == "shutdown":
                break
    finally:
        engine.close()
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Persistent F150 OBD diagnostic engine")
    parser.add_argument("--port", required=True)
    parser.add_argument("--baud", type=int, default=38400)
    parser.add_argument("--timeout", type=float, default=2.5)
    parser.add_argument("--protocol", default="auto", choices=("auto", "6"))
    parser.add_argument("--session-dir")
    parser.add_argument("--session-id")
    parser.add_argument("--serve-jsonl", action="store_true")
    args = parser.parse_args(argv)
    engine = DiagnosticEngine(args.port, args.baud, args.timeout, args.protocol, args.session_dir, args.session_id)
    if args.serve_jsonl:
        return serve(engine)
    parser.error("--serve-jsonl is required")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
