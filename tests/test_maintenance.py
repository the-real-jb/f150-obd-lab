from pathlib import Path

from f150_obd.engine import DiagnosticEngine
from f150_obd.telemetry import TelemetryWriter
from f150_obd.transport.elm import ElmCommandResponse


class FakeSession:
    def __init__(self, rpm_bytes="00 00"):
        self.commands = []
        self.rpm_bytes = rpm_bytes

    def command(self, command):
        self.commands.append(command)
        if command == "010C":
            raw = f"7E8 04 41 0C {self.rpm_bytes}"
        elif command == "03":
            raw = "7E8 01 43"
        elif command == "0101":
            raw = "7E8 06 41 01 00 00 00 00"
        elif command in {"0106", "0107", "0108", "0109"}:
            pid = command[-2:]
            raw = f"7E8 03 41 {pid} 80"
        elif command.startswith("02"):
            raw = "NO DATA"
        elif command == "04":
            raw = "7E8 01 44"
        else:
            raw = "NO DATA"
        return ElmCommandResponse(command, raw, 1)


def make_engine(tmp_path: Path, rpm_bytes="00 00"):
    engine = DiagnosticEngine("/dev/null", 38400, 1.0, session_dir=str(tmp_path))
    engine.session = FakeSession(rpm_bytes)
    engine.telemetry = TelemetryWriter(tmp_path)
    return engine


def test_clear_requires_explicit_confirmation(tmp_path):
    engine = make_engine(tmp_path)
    result = engine.clear_emission_dtcs(False)
    assert result["ok"] is False
    assert engine.session.commands == []


def test_running_engine_interlock_prevents_mode04(tmp_path):
    engine = make_engine(tmp_path, "10 00")
    result = engine.clear_emission_dtcs(True)
    assert result["ok"] is False
    assert result["reason"] == "engine_rpm_not_zero"
    assert "04" not in engine.session.commands


def test_mode04_is_capability_limited_and_post_verified(tmp_path):
    engine = make_engine(tmp_path, "00 00")
    result = engine.clear_emission_dtcs(True)
    assert engine.session.commands.count("04") == 1
    assert result["ok"] is True
    assert result["remaining_dtcs"] == []
    assert Path(result["audit_file"]).exists()
