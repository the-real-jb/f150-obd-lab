from __future__ import annotations

import json
from pathlib import Path
from typing import Any


class DefinitionRegistry:
    def __init__(self, repo_root: Path | str | None = None) -> None:
        self.repo_root = Path(repo_root) if repo_root else Path(__file__).resolve().parents[1]
        self._by_key: dict[tuple[str, str], dict[str, Any]] = {}
        self._by_id: dict[str, dict[str, Any]] = {}
        self._load()

    def _load_file(self, path: Path) -> None:
        if not path.exists():
            return
        doc = json.loads(path.read_text(encoding="utf-8"))
        inherited_source = doc.get("source")
        for entry in doc.get("definitions", []):
            item = dict(entry)
            if inherited_source and "source" not in item and "source_id" not in item:
                item["source"] = inherited_source
            source_id = item.get("source_id")
            if source_id is None and isinstance(item.get("source"), dict):
                source = item["source"]
                source_id = source.get("source_id") or source.get("document")
            item["source_id"] = source_id
            item["registry_path"] = str(path.relative_to(self.repo_root))
            if item.get("id"):
                self._by_id[item["id"]] = item
            service, identifier = item.get("service"), item.get("identifier")
            if service is not None and identifier is not None:
                self._by_key[(str(service).upper(), str(identifier).upper())] = item

    def _load(self) -> None:
        for rel in (
            "definitions/obd/j1979_200204.json",
            "definitions/obd/j1979_capabilities.json",
            "definitions/ford/2004_f150_5.4_vin5.json",
            "definitions/ford/experimental.json",
        ):
            self._load_file(self.repo_root / rel)

    def lookup(self, service: str, identifier: str) -> dict[str, Any] | None:
        return self._by_key.get((service.upper(), identifier.upper()))

    def by_id(self, definition_id: str) -> dict[str, Any] | None:
        return self._by_id.get(definition_id)

    def definitions(self) -> list[dict[str, Any]]:
        return list(self._by_id.values())
