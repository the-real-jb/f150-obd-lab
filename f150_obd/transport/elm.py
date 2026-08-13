from __future__ import annotations

import time
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ..evidence import TransactionRecorder


@dataclass(frozen=True)
class ElmCommandResponse:
    command: str
    response: str
    elapsed_ms: int
    transaction_id: str | None = None
    sequence: int | None = None


class ElmSession:
    """Persistent ELM327 serial session.

    Vehicle-side CAN bitrate and host UART baud are intentionally independent.
    When a TransactionRecorder is supplied, every attempted command is captured
    before higher-level diagnostic interpretation.
    """

    def __init__(
        self,
        port: str,
        baud: int = 38400,
        timeout: float = 2.5,
        recorder: TransactionRecorder | None = None,
    ) -> None:
        self.port = port
        self.baud = int(baud)
        self.timeout = float(timeout)
        self.serial = None
        self.recorder = recorder

    @staticmethod
    def _ts() -> str:
        return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")

    def open(self) -> "ElmSession":
        if self.serial is not None:
            return self
        import serial

        self.serial = serial.Serial(
            self.port,
            baudrate=self.baud,
            timeout=0.05,
            write_timeout=self.timeout,
        )
        self.serial.reset_input_buffer()
        self.serial.reset_output_buffer()
        time.sleep(0.08)
        return self

    def close(self) -> None:
        if self.serial is not None:
            self.serial.close()
            self.serial = None

    def __enter__(self) -> "ElmSession":
        return self.open()

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()

    def _update_elm_state(self, command: str, response: str) -> None:
        if self.recorder is None:
            return
        cmd = command.upper()
        if cmd.startswith("ATSH") and len(cmd) > 4 and response.upper().startswith("OK"):
            self.recorder.update_elm_state(request_header=cmd[4:])
        elif cmd == "ATH1" and response.upper().startswith("OK"):
            self.recorder.update_elm_state(headers=True)
        elif cmd == "ATH0" and response.upper().startswith("OK"):
            self.recorder.update_elm_state(headers=False)
        elif cmd == "ATCAF1" and response.upper().startswith("OK"):
            self.recorder.update_elm_state(caf=True)
        elif cmd == "ATCAF0" and response.upper().startswith("OK"):
            self.recorder.update_elm_state(caf=False)
        elif cmd == "ATCFC1" and response.upper().startswith("OK"):
            self.recorder.update_elm_state(cfc=True)
        elif cmd == "ATCFC0" and response.upper().startswith("OK"):
            self.recorder.update_elm_state(cfc=False)
        elif cmd.startswith("ATSP") and response.upper().startswith("OK"):
            self.recorder.update_elm_state(protocol_selection=cmd[4:])
        elif cmd == "ATDP" and response:
            self.recorder.update_elm_state(protocol=response.strip())

    def command(self, command: str, origin: str | None = None, mode: str | None = None) -> ElmCommandResponse:
        self.open()
        assert self.serial is not None
        cmd = "".join(command.strip().upper().split())
        self.serial.reset_input_buffer()
        started = time.monotonic()
        ts_tx = self._ts()
        chunks = bytearray()
        transport_error: str | None = None
        response_text = ""
        try:
            self.serial.write((cmd + "\r").encode("ascii"))
            self.serial.flush()
            deadline = started + self.timeout
            while time.monotonic() < deadline:
                waiting = getattr(self.serial, "in_waiting", 0)
                data = self.serial.read(waiting or 1)
                if data:
                    chunks.extend(data)
                    if b">" in chunks:
                        break
            text = chunks.decode("ascii", errors="replace").replace("\r", "\n")
            text = text.replace(">", "")
            lines = [line.strip() for line in text.splitlines() if line.strip()]
            if lines and "".join(lines[0].split()).upper() == cmd:
                lines = lines[1:]
            response_text = "\n".join(lines)
        except Exception as exc:
            transport_error = f"{type(exc).__name__}: {exc}"
            raise
        finally:
            elapsed = int((time.monotonic() - started) * 1000)
            transaction = None
            if self.recorder is not None:
                transaction = self.recorder.record_transaction(
                    command=cmd,
                    raw_rx=response_text,
                    elapsed_ms=elapsed,
                    ts_tx=ts_tx,
                    ts_rx=self._ts(),
                    origin=origin,
                    mode=mode,
                    host_port=self.port,
                    host_baud=self.baud,
                    transport_error=transport_error,
                )
                self._update_elm_state(cmd, response_text)
        return ElmCommandResponse(
            cmd,
            response_text,
            elapsed,
            transaction_id=transaction.get("transaction_id") if transaction else None,
            sequence=transaction.get("sequence") if transaction else None,
        )

    def initialize(self, protocol: str = "auto") -> list[ElmCommandResponse]:
        commands = ["ATE0", "ATL0", "ATS1", "ATH1", "ATCAF1", "ATCFC1", "ATAT1"]
        commands.append("ATSP6" if str(protocol) == "6" else "ATSP0")
        commands.append("ATSH7DF")
        return [self.command(command, origin="startup", mode="READ-ONLY") for command in commands]
