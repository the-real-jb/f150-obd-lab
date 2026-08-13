import json
from pathlib import Path

from f150_obd.evidence import TransactionRecorder


def read_jsonl(path: Path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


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
