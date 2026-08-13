from __future__ import annotations

import argparse
import json
import sys
from typing import Any

from .server import DiagnosticEngine as BaseDiagnosticEngine, FREEZE_FRAME_PIDS


class DiagnosticEngine(BaseDiagnosticEngine):
    """Hardened engine entrypoint used by the Gum UI."""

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
        post_dtcs = self.query("03")
        post_monitor = self.query("0101")
        after = {"stored_dtcs": post_dtcs, "monitor_status": post_monitor}
        dtc_details = post_dtcs.get("details") or {}
        remaining = dtc_details.get("dtcs") or []
        post_verified = post_dtcs.get("diagnostic_status") == "positive"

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
            "post_condition_verified": post_verified and len(remaining) == 0,
        }
        path = self.telemetry.write_maintenance_audit(audit)
        return {
            "type": "maintenance",
            "ok": post_verified and len(remaining) == 0,
            "reason": None if post_verified else "post_clear_dtc_read_not_verified",
            "action": "clear_emission_dtcs",
            "remaining_dtcs": remaining,
            "audit_file": str(path) if path else None,
            "raw_response": raw_action.response,
        }


def serve(engine: DiagnosticEngine) -> int:
    engine.open()
    try:
        for line in sys.stdin:
            request: dict[str, Any] = {}
            try:
                request = json.loads(line)
                response = engine.handle(request)
            except Exception as exc:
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
