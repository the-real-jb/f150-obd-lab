import json
from pathlib import Path

from f150_obd.evidence import TransactionRecorder
from f150_obd.markers import MarkerWriter


def read_jsonl(path: Path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_marker_persists(tmp_path):
    writer = MarkerWriter(tmp_path, session_id="session-a")
    event = writer.write("CHECKPOINT")
    assert event["schema"] == "f150-obd.marker.v1"
    assert event["session_id"] == "session-a"
    assert event["name"] == "CHECKPOINT"
    assert event["latest_sequence"] is None
    assert read_jsonl(tmp_path / "markers.ndjson") == [event]


def test_marker_correlates_to_latest_sequence(tmp_path):
    recorder = TransactionRecorder(tmp_path, session_id="session-a")
    recorder.record_transaction(command="TEST_A", raw_rx="A", elapsed_ms=1)
    recorder.record_transaction(command="TEST_B", raw_rx="B", elapsed_ms=2)
    event = MarkerWriter(tmp_path, session_id="session-a").write("CHECKPOINT", note="operator note")
    assert event["latest_sequence"] == 2
    assert event["note"] == "operator note"


def test_annotation_events_do_not_change_latest_sequence(tmp_path):
    recorder = TransactionRecorder(tmp_path, session_id="session-a")
    transaction = recorder.record_transaction(command="TEST", raw_rx="RAW", elapsed_ms=10)
    recorder.annotate(transaction["transaction_id"], transaction["sequence"], {"metric": "example", "value": 0})
    event = MarkerWriter(tmp_path, session_id="session-a").write("CHECKPOINT")
    assert event["latest_sequence"] == 1


def test_custom_marker_requires_note(tmp_path):
    writer = MarkerWriter(tmp_path, session_id="session-a")
    try:
        writer.write("CUSTOM_NOTE", note="   ")
    except ValueError as exc:
        assert "note" in str(exc).lower()
    else:
        raise AssertionError("CUSTOM_NOTE should require a note")
