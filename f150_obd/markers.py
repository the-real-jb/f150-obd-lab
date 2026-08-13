from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class MarkerWriter:
    SCHEMA = "f150-obd.marker.v1"

    def __init__(self, session_dir: str | Path, session_id: str | None = None) -> None:
        self.session_dir = Path(session_dir).expanduser()
        self.session_id = session_id or self.session_dir.name
        self.session_dir.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def _ts() -> str:
        return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")

    def _latest_sequence(self) -> int | None:
        path = self.session_dir / "transactions.ndjson"
        if not path.exists():
            return None
        latest = None
        for line in path.read_text(encoding="utf-8").splitlines():
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue
            if event.get("schema") != "f150-obd.transaction.v2":
                continue
            value = event.get("sequence")
            if isinstance(value, int):
                latest = value if latest is None else max(latest, value)
        return latest

    def write(self, name: str, note: str | None = None) -> dict[str, Any]:
        marker = name.strip().upper()
        clean_note = note.strip() if isinstance(note, str) else None
        if not marker:
            raise ValueError("marker name is required")
        if marker == "CUSTOM_NOTE" and not clean_note:
            raise ValueError("CUSTOM_NOTE requires a note")
        event = {
            "schema": self.SCHEMA,
            "ts": self._ts(),
            "session_id": self.session_id,
            "name": marker,
            "note": clean_note or None,
            "latest_sequence": self._latest_sequence(),
        }
        with (self.session_dir / "markers.ndjson").open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(event, separators=(",", ":"), sort_keys=True) + "\n")
        return event
