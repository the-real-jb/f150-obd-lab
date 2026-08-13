from __future__ import annotations

import re

from .engine import DiagnosticEngine as HardenedDiagnosticEngine


class DiagnosticEngine(HardenedDiagnosticEngine):
    """Runtime engine that derives displayed CAN properties from the adapter."""

    def open(self) -> None:
        super().open()
        protocol = self.session.command("ATDP").response.strip()
        self.stats.can_protocol = protocol or "unknown"
        self.stats.can_id_width = 11 if "11/" in protocol else (29 if "29/" in protocol else 0)
        match = re.search(r"/(250|500)\)?", protocol)
        self.stats.can_bitrate = int(match.group(1)) * 1000 if match else 0
