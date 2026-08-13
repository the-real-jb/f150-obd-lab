import json
from pathlib import Path

from f150_obd.evidence import TransactionRecorder
from f150_obd.transport.elm import ElmSession


class FakeSerial:
    def __init__(self, responses):
        self.responses = list(responses)
        self._buffer = bytearray()
        self.writes = []

    @property
    def in_waiting(self):
        return len(self._buffer)

    def reset_input_buffer(self):
        self._buffer.clear()

    def reset_output_buffer(self):
        pass

    def write(self, data):
        self.writes.append(data)
        response = self.responses.pop(0)
        self._buffer.extend(response.encode("ascii"))
        return len(data)

    def flush(self):
        pass

    def read(self, n=1):
        if not self._buffer:
            return b""
        n = max(1, min(n, len(self._buffer)))
        data = bytes(self._buffer[:n])
        del self._buffer[:n]
        return data

    def close(self):
        pass


def read_jsonl(path: Path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_recorder_assigns_monotonic_sequence_and_unique_transaction_ids(tmp_path):
    recorder = TransactionRecorder(tmp_path, session_id="session-a")
    one = recorder.record_transaction(command="ATI", raw_rx="ELM327 v1.5", elapsed_ms=10)
    two = recorder.record_transaction(command="ATDP", raw_rx="ISO 15765-4 (CAN 11/500)", elapsed_ms=20)

    assert one["sequence"] == 1
    assert two["sequence"] == 2
    assert one["transaction_id"] != two["transaction_id"]
    assert recorder.latest_sequence == 2


def test_elm_session_records_initialization_and_can_response(tmp_path):
    recorder = TransactionRecorder(tmp_path, session_id="session-a")
    fake = FakeSerial([
        "OK\r>",
        "7E8 04 41 0C 1A F8\r>",
    ])
    session = ElmSession("/dev/ttyFAKE", 38400, 0.05, recorder=recorder)
    session.serial = fake

    session.command("ATE0", origin="startup", mode="READ-ONLY")
    session.command("010C", origin="readonly_console", mode="READ-ONLY")

    records = read_jsonl(tmp_path / "transactions.ndjson")
    assert [record["command"] for record in records] == ["ATE0", "010C"]
    assert records[0]["origin"] == "startup"
    assert records[1]["origin"] == "readonly_console"
    assert records[1]["host_port"] == "/dev/ttyFAKE"
    assert records[1]["host_baud"] == 38400
    assert records[1]["raw_rx"] == "7E8 04 41 0C 1A F8"
    assert records[1]["frames"] == [{"can_id": "7E8", "bytes": "04 41 0C 1A F8"}]


def test_no_data_and_malformed_responses_are_preserved(tmp_path):
    recorder = TransactionRecorder(tmp_path, session_id="session-a")
    fake = FakeSerial(["NO DATA\r>", "gibberish\r>"])
    session = ElmSession("/dev/ttyFAKE", 38400, 0.05, recorder=recorder)
    session.serial = fake

    session.command("0120", origin="capability_discovery")
    session.command("ATFOO", origin="research")

    records = read_jsonl(tmp_path / "transactions.ndjson")
    assert records[0]["raw_rx"] == "NO DATA"
    assert records[0]["frames"] == []
    assert records[1]["raw_rx"] == "gibberish"
    assert records[1]["frames"] == []
    assert len(records) == 2


def test_request_header_and_elm_state_are_snapshot_per_transaction(tmp_path):
    recorder = TransactionRecorder(tmp_path, session_id="session-a")
    recorder.update_elm_state(request_header="7DF", protocol="ISO 15765-4 (CAN 11/500)", headers=True, caf=True, cfc=True)
    record = recorder.record_transaction(command="0105", raw_rx="7E8 03 41 05 42", elapsed_ms=42)

    assert record["request_header"] == "7DF"
    assert record["elm_state"]["protocol"] == "ISO 15765-4 (CAN 11/500)"
    assert record["elm_state"]["headers"] is True
