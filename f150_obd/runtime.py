from __future__ import annotations

import argparse
import re
from typing import Any

from .engine import DiagnosticEngine as HardenedDiagnosticEngine, serve
from .evidence import TransactionRecorder, evidence_context


class DiagnosticEngine(HardenedDiagnosticEngine):
    """Runtime engine that derives vehicle protocol state and captures evidence."""

    def __init__(
        self,
        port: str,
        baud: int,
        timeout: float,
        protocol: str = "auto",
        session_dir: str | None = None,
        session_id: str | None = None,
    ) -> None:
        super().__init__(port, baud, timeout, protocol, session_dir, session_id)
        self.recorder = TransactionRecorder(session_dir, session_id)
        self.session.recorder = self.recorder

    def _refresh_protocol_stats(self) -> None:
        with evidence_context("protocol_detection", "READ-ONLY"):
            protocol = self.session.command("ATDP").response.strip()
        self.stats.can_protocol = protocol or "unknown"
        self.stats.can_id_width = 11 if "11/" in protocol else (29 if "29/" in protocol else 0)
        match = re.search(r"/(250|500)\)?", protocol)
        self.stats.can_bitrate = int(match.group(1)) * 1000 if match else 0
        self.recorder.update_elm_state(
            protocol=protocol or "unknown",
            can_id_width=self.stats.can_id_width,
            can_bitrate=self.stats.can_bitrate,
        )

    def open(self) -> None:
        super().open()
        self._refresh_protocol_stats()

    def query(
        self,
        command: str,
        interpret: bool = True,
        origin: str | None = None,
        mode: str | None = None,
    ) -> dict[str, Any]:
        with evidence_context(origin, mode):
            return super().query(command, interpret)

    def discover_pids(self) -> dict[str, Any]:
        with evidence_context("capability_discovery", "READ-ONLY"):
            result = super().discover_pids()
        self._refresh_protocol_stats()
        result["transport"] = self.stats.snapshot()
        return result

    def snapshot(self) -> dict[str, Any]:
        with evidence_context("live_dashboard", "READ-ONLY"):
            return super().snapshot()

    def handle(self, request: dict[str, Any]) -> dict[str, Any]:
        op = str(request.get("op") or "unknown")
        origin = str(request.get("origin") or {
            "query": "interactive_query",
            "discover_pids": "capability_discovery",
            "snapshot": "live_dashboard",
            "clear_emission_dtcs": "maintenance",
        }.get(op, op))
        mode = str(request.get("mode") or ("MAINTENANCE" if op == "clear_emission_dtcs" else "READ-ONLY"))
        with evidence_context(origin, mode):
            return super().handle(request)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Persistent F150 OBD runtime engine")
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
