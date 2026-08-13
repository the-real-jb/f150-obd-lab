from __future__ import annotations

import time
from dataclasses import dataclass


@dataclass(frozen=True)
class ElmCommandResponse:
    command: str
    response: str
    elapsed_ms: int


class ElmSession:
    """Persistent ELM327 serial session.

    Vehicle-side CAN bitrate and host UART baud are intentionally independent.
    """

    def __init__(self, port: str, baud: int = 38400, timeout: float = 2.5) -> None:
        self.port = port
        self.baud = int(baud)
        self.timeout = float(timeout)
        self.serial = None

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
        # Preserve the original adapter-settle allowance once per session,
        # rather than imposing it before every diagnostic request.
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

    def command(self, command: str) -> ElmCommandResponse:
        self.open()
        assert self.serial is not None
        cmd = "".join(command.strip().upper().split())
        self.serial.reset_input_buffer()
        started = time.monotonic()
        self.serial.write((cmd + "\r").encode("ascii"))
        self.serial.flush()
        chunks = bytearray()
        deadline = started + self.timeout
        while time.monotonic() < deadline:
            waiting = getattr(self.serial, "in_waiting", 0)
            data = self.serial.read(waiting or 1)
            if data:
                chunks.extend(data)
                if b">" in chunks:
                    break
        elapsed = int((time.monotonic() - started) * 1000)
        text = chunks.decode("ascii", errors="replace").replace("\r", "\n")
        text = text.replace(">", "")
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        if lines and "".join(lines[0].split()).upper() == cmd:
            lines = lines[1:]
        return ElmCommandResponse(cmd, "\n".join(lines), elapsed)

    def initialize(self, protocol: str = "auto") -> list[ElmCommandResponse]:
        commands = ["ATE0", "ATL0", "ATS1", "ATH1", "ATCAF1", "ATCFC1", "ATAT1"]
        commands.append("ATSP6" if str(protocol) == "6" else "ATSP0")
        commands.append("ATSH7DF")
        return [self.command(command) for command in commands]
