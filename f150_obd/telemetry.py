from __future__ import annotations

import json
import statistics
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .evidence import current_transaction
from .model import DiagnosticResult


@dataclass
class TransportStats:
    can_protocol: str = "ISO 15765-4"
    can_id_width: int = 11
    can_bitrate: int = 500000
    host_baud: int = 38400
    requests: int = 0
    positive_responses: int = 0
    negative_responses: int = 0
    timeouts: int = 0
    latencies_ms: list[int] = field(default_factory=list)

    def record(self, result: DiagnosticResult) -> None:
        self.requests += 1
        self.latencies_ms.append(result.elapsed_ms)
        if result.diagnostic_status == "positive":
            self.positive_responses += 1
        elif result.diagnostic_status == "negative":
            self.negative_responses += 1
        elif result.diagnostic_status == "no_data":
            self.timeouts += 1

    def snapshot(self) -> dict[str, Any]:
        latencies = sorted(self.latencies_ms)
        p95 = 0.0
        if latencies:
            index = min(len(latencies) - 1, max(0, int(round(0.95 * (len(latencies) - 1)))))
            p95 = float(latencies[index])
        return {
            "can_protocol": self.can_protocol,
            "can_id_width": self.can_id_width,
            "can_bitrate": self.can_bitrate,
            "host_baud": self.host_baud,
            "requests": self.requests,
            "positive_responses": self.positive_responses,
            "negative_responses": self.negative_responses,
            "timeouts": self.timeouts,
            "average_latency_ms": round(statistics.mean(latencies), 2) if latencies else 0.0,
            "p95_latency_ms": p95,
        }


class TelemetryWriter:
    def __init__(self, session_dir: str | Path | None) -> None:
        self.session_dir = Path(session_dir).expanduser() if session_dir else None
        if self.session_dir:
            self.session_dir.mkdir(parents=True, exist_ok=True)
            (self.session_dir / "probes").mkdir(exist_ok=True)

    @staticmethod
    def _ts() -> str:
        return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")

    def _append(self, name: str, value: dict[str, Any]) -> None:
        if not self.session_dir:
            return
        with (self.session_dir / name).open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(value, separators=(",", ":"), sort_keys=True) + "\n")

    def write_result(self, result: DiagnosticResult, session_id: str | None = None) -> None:
        correlated = current_transaction()
        if correlated is not None:
            recorder, transaction_id, sequence = correlated
            recorder.annotate(transaction_id, sequence, result.to_dict())

        raw_event = {
            "schema": "f150-obd.raw.v1",
            "ts": self._ts(),
            "session_id": session_id,
            "request": result.request,
            "raw": result.raw_response,
            "transport_ok": result.transport_ok,
            "diagnostic_status": result.diagnostic_status,
            "elapsed_ms": result.elapsed_ms,
        }
        self._append("raw.ndjson", raw_event)
        if result.metric or result.diagnostic_status == "negative":
            semantic = {
                "schema": "f150-obd.telemetry.v1",
                "ts": self._ts(),
                "session_id": session_id,
                **result.to_dict(),
            }
            self._append("telemetry.ndjson", semantic)

    def write_maintenance_audit(self, audit: dict[str, Any]) -> Path | None:
        if not self.session_dir:
            return None
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        path = self.session_dir / f"maintenance-{stamp}.json"
        path.write_text(json.dumps(audit, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        return path
