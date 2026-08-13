from __future__ import annotations

import json
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .transport.isotp import parse_can_lines


class TransactionRecorder:
    """Append-only canonical ELM transaction recorder.

    The recorder is intentionally below semantic decoding. A transaction is
    persisted whether the response is understood, malformed, negative, or empty.
    Interpretation is appended as a separate correlated event so the original
    transaction evidence never needs to be rewritten.
    """

    SCHEMA = "f150-obd.transaction.v2"
    INTERPRETATION_SCHEMA = "f150-obd.interpretation.v2"

    def __init__(self, session_dir: str | Path | None, session_id: str | None = None) -> None:
        self.session_dir = Path(session_dir).expanduser() if session_dir else None
        self.session_id = session_id
        self._sequence = 0
        self._lock = threading.Lock()
        self._elm_state: dict[str, Any] = {}
        if self.session_dir:
            self.session_dir.mkdir(parents=True, exist_ok=True)

    @property
    def latest_sequence(self) -> int:
        return self._sequence

    @staticmethod
    def _ts() -> str:
        return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")

    def update_elm_state(self, **facts: Any) -> None:
        for key, value in facts.items():
            if value is not None:
                self._elm_state[key] = value

    def _next_identity(self) -> tuple[int, str]:
        self._sequence += 1
        return self._sequence, f"tx-{self._sequence:06d}-{uuid.uuid4().hex[:12]}"

    def _append_event(self, event: dict[str, Any]) -> None:
        if not self.session_dir:
            return
        path = self.session_dir / "transactions.ndjson"
        with path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(event, separators=(",", ":"), sort_keys=True) + "\n")

    @staticmethod
    def _frames(raw_rx: str) -> list[dict[str, str]]:
        frames: list[dict[str, str]] = []
        for frame in parse_can_lines(raw_rx):
            frames.append({
                "can_id": frame.can_id,
                "bytes": " ".join(f"{byte:02X}" for byte in frame.data),
            })
        return frames

    def record_transaction(
        self,
        *,
        command: str,
        raw_rx: str,
        elapsed_ms: int,
        ts_tx: str | None = None,
        ts_rx: str | None = None,
        origin: str | None = None,
        mode: str | None = None,
        host_port: str | None = None,
        host_baud: int | None = None,
        transport_error: str | None = None,
    ) -> dict[str, Any]:
        with self._lock:
            sequence, transaction_id = self._next_identity()
            state = dict(self._elm_state)
            record = {
                "schema": self.SCHEMA,
                "sequence": sequence,
                "transaction_id": transaction_id,
                "session_id": self.session_id,
                "ts_tx": ts_tx or self._ts(),
                "ts_rx": ts_rx or self._ts(),
                "elapsed_ms": int(elapsed_ms),
                "origin": origin,
                "mode": mode,
                "command": command,
                "request_header": state.get("request_header"),
                "host_port": host_port,
                "host_baud": host_baud,
                "elm_state": state,
                "raw_rx": raw_rx,
                "frames": self._frames(raw_rx),
                "transport_error": transport_error,
            }
            self._append_event(record)
            return record

    def annotate(self, transaction_id: str, sequence: int, interpretation: dict[str, Any]) -> dict[str, Any]:
        event = {
            "schema": self.INTERPRETATION_SCHEMA,
            "ts": self._ts(),
            "session_id": self.session_id,
            "transaction_id": transaction_id,
            "sequence": int(sequence),
            "interpretation": interpretation,
        }
        with self._lock:
            self._append_event(event)
        return event
