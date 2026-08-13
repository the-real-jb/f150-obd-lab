import json
from pathlib import Path

from f150_obd.evidence import TransactionRecorder
from f150_obd.runtime import DiagnosticEngine
from f150_obd.transport.elm import ElmCommandResponse


def read_jsonl(path: Path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


class FakeRecordedSession:
    def __init__(self, recorder: TransactionRecorder):
        self.recorder = recorder
        self.calls = []

    def command(self, command, origin=None, mode=None):
        self.calls.append((command, origin, mode))
        event = self.recorder.record_transaction(
            command=command,
            raw_rx="ISO 15765-4 (CAN 11/500)",
            elapsed_ms=7,
            origin=origin,
            mode=mode,
            host_port="/dev/ttyFAKE",
            host_baud=38400,
        )
        return ElmCommandResponse(
            command=command,
            response="ISO 15765-4 (CAN 11/500)",
            elapsed_ms=7,
            transaction_id=event["transaction_id"],
            sequence=event["sequence"],
        )

    def open(self):
        return self

    def close(self):
        pass

    def initialize(self, protocol="auto"):
        return []


def test_interpretation_is_appended_as_immutable_correlated_event(tmp_path):
    recorder = TransactionRecorder(tmp_path, session_id="session-a")
    transaction = recorder.record_transaction(
        command="TEST",
        raw_rx="RESPONSE",
        elapsed_ms=12,
        origin="readonly_console",
        mode="READ-ONLY",
    )

    recorder.annotate(
        transaction["transaction_id"],
        transaction["sequence"],
        {"metric": "example_metric", "value": 42, "diagnostic_status": "positive"},
    )

    events = read_jsonl(tmp_path / "transactions.ndjson")
    assert len(events) == 2
    assert events[0]["schema"] == "f150-obd.transaction.v2"
    assert events[1]["schema"] == "f150-obd.interpretation.v2"
    assert events[1]["transaction_id"] == events[0]["transaction_id"]
    assert events[1]["sequence"] == events[0]["sequence"]
    assert events[1]["interpretation"]["metric"] == "example_metric"
    assert events[1]["interpretation"]["value"] == 42


def test_annotation_does_not_modify_original_transaction_event(tmp_path):
    recorder = TransactionRecorder(tmp_path, session_id="session-a")
    transaction = recorder.record_transaction(command="TEST", raw_rx="RAW", elapsed_ms=1)
    before = read_jsonl(tmp_path / "transactions.ndjson")[0]

    recorder.annotate(transaction["transaction_id"], transaction["sequence"], {"value": 99})

    after = read_jsonl(tmp_path / "transactions.ndjson")[0]
    assert after == before


def test_runtime_query_propagates_origin_mode_and_correlates_interpretation(tmp_path):
    engine = DiagnosticEngine("/dev/ttyFAKE", 38400, 0.05, session_dir=str(tmp_path), session_id="session-a")
    engine.session = FakeRecordedSession(engine.recorder)

    result = engine.query("ATDP", origin="readonly_console", mode="READ-ONLY")

    assert result["diagnostic_status"] == "positive"
    assert engine.session.calls == [("ATDP", "readonly_console", "READ-ONLY")]
    events = read_jsonl(tmp_path / "transactions.ndjson")
    assert events[0]["origin"] == "readonly_console"
    assert events[0]["mode"] == "READ-ONLY"
    assert events[1]["schema"] == "f150-obd.interpretation.v2"
    assert events[1]["transaction_id"] == events[0]["transaction_id"]
