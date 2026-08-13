from __future__ import annotations

import hashlib
import json
import platform
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from . import __version__


class SessionManifest:
    SCHEMA = "f150-obd.session.v1"

    def __init__(
        self,
        session_dir: str | Path,
        repo_root: str | Path,
        *,
        session_id: str | None = None,
        app_version: str | None = None,
        git_sha_resolver: Callable[[], str | None] | None = None,
    ) -> None:
        self.session_dir = Path(session_dir).expanduser()
        self.repo_root = Path(repo_root).expanduser()
        self.session_id = session_id or self.session_dir.name
        self.app_version = app_version or __version__
        self.git_sha_resolver = git_sha_resolver or self._git_sha
        self.path = self.session_dir / "session.json"
        self._data: dict[str, Any] = {}

    @staticmethod
    def _ts() -> str:
        return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")

    def _git_sha(self) -> str | None:
        try:
            return subprocess.check_output(
                ["git", "-C", str(self.repo_root), "rev-parse", "HEAD"],
                stderr=subprocess.DEVNULL,
                text=True,
                timeout=2,
            ).strip() or None
        except Exception:
            return None

    def _resolve_git_sha(self) -> str | None:
        try:
            return self.git_sha_resolver()
        except Exception:
            return None

    def _definition_hashes(self) -> dict[str, str]:
        hashes: dict[str, str] = {}
        root = self.repo_root / "definitions"
        if not root.exists():
            return hashes
        for path in sorted(root.rglob("*.json")):
            rel = path.relative_to(self.repo_root).as_posix()
            hashes[rel] = hashlib.sha256(path.read_bytes()).hexdigest()
        return hashes

    def _write(self) -> dict[str, Any]:
        self.session_dir.mkdir(parents=True, exist_ok=True)
        temp = self.session_dir / "session.json.tmp"
        temp.write_text(json.dumps(self._data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        temp.replace(self.path)
        return dict(self._data)

    def initialize(self) -> dict[str, Any]:
        self._data = {
            "schema": self.SCHEMA,
            "session_id": self.session_id,
            "started_at": self._ts(),
            "ended_at": None,
            "app_version": self.app_version,
            "git_sha": self._resolve_git_sha(),
            "python": {
                "version": platform.python_version(),
                "implementation": platform.python_implementation(),
                "executable": sys.executable,
            },
            "platform": {
                "system": platform.system(),
                "release": platform.release(),
                "machine": platform.machine(),
            },
            "definition_hashes": self._definition_hashes(),
            "adapter": {"identity": None, "stable_id": None, "device": None},
            "transport": {"host_baud": None, "vehicle_protocol": None, "can_bitrate": None},
            "vehicle": {"vin": None},
        }
        return self._write()

    def update(self, **facts: Any) -> dict[str, Any]:
        if not self._data:
            if self.path.exists():
                self._data = json.loads(self.path.read_text(encoding="utf-8"))
            else:
                self.initialize()
        mapping = {
            "adapter_identity": ("adapter", "identity"),
            "adapter_stable_id": ("adapter", "stable_id"),
            "adapter_device": ("adapter", "device"),
            "host_baud": ("transport", "host_baud"),
            "vehicle_protocol": ("transport", "vehicle_protocol"),
            "can_bitrate": ("transport", "can_bitrate"),
            "vin": ("vehicle", "vin"),
        }
        for key, value in facts.items():
            if key in mapping and value is not None:
                section, field = mapping[key]
                self._data[section][field] = value
        return self._write()

    def finalize(self) -> dict[str, Any]:
        if not self._data:
            if self.path.exists():
                self._data = json.loads(self.path.read_text(encoding="utf-8"))
            else:
                self.initialize()
        self._data["ended_at"] = self._ts()
        return self._write()
