from __future__ import annotations

import argparse
import re

from .engine import DiagnosticEngine as HardenedDiagnosticEngine, serve


class DiagnosticEngine(HardenedDiagnosticEngine):
    """Runtime engine that derives displayed CAN properties from the adapter."""

    def open(self) -> None:
        super().open()
        protocol = self.session.command("ATDP").response.strip()
        self.stats.can_protocol = protocol or "unknown"
        self.stats.can_id_width = 11 if "11/" in protocol else (29 if "29/" in protocol else 0)
        match = re.search(r"/(250|500)\)?", protocol)
        self.stats.can_bitrate = int(match.group(1)) * 1000 if match else 0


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
