import hashlib
import json
from pathlib import Path

from f150_obd.session_manifest import SessionManifest


def read_manifest(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def test_manifest_initializes_with_reproducibility_metadata(tmp_path):
    repo = tmp_path / "repo"
    session = tmp_path / "session"
    (repo / "definitions").mkdir(parents=True)
    definition = repo / "definitions" / "sample.json"
    definition.write_text('{"example":1}\n', encoding="utf-8")

    manifest = SessionManifest(session, repo, session_id="session-a", app_version="0.2.1", git_sha_resolver=lambda: "abc123")
    data = manifest.initialize()

    saved = read_manifest(session / "session.json")
    assert data == saved
    assert saved["schema"] == "f150-obd.session.v1"
    assert saved["session_id"] == "session-a"
    assert saved["app_version"] == "0.2.1"
    assert saved["git_sha"] == "abc123"
    assert saved["started_at"].endswith("Z")
    assert saved["ended_at"] is None
    assert saved["python"]["version"]
    assert saved["platform"]["system"]
    expected = hashlib.sha256(definition.read_bytes()).hexdigest()
    assert saved["definition_hashes"] == {"definitions/sample.json": expected}


def test_manifest_update_is_atomic_and_merges_session_facts(tmp_path):
    repo = tmp_path / "repo"
    session = tmp_path / "session"
    (repo / "definitions").mkdir(parents=True)
    manifest = SessionManifest(session, repo, session_id="session-a", git_sha_resolver=lambda: None)
    manifest.initialize()

    updated = manifest.update(
        adapter_identity="ELM327 v1.5",
        adapter_stable_id="usb-1a86_USB_Serial-if00-port0",
        adapter_device="/dev/ttyUSB0",
        host_baud=38400,
        vehicle_protocol="ISO 15765-4 (CAN 11/500)",
        can_bitrate=500000,
        vin="1FTPX12514KD93221",
    )

    saved = read_manifest(session / "session.json")
    assert saved == updated
    assert saved["adapter"]["identity"] == "ELM327 v1.5"
    assert saved["adapter"]["stable_id"] == "usb-1a86_USB_Serial-if00-port0"
    assert saved["adapter"]["device"] == "/dev/ttyUSB0"
    assert saved["transport"]["host_baud"] == 38400
    assert saved["transport"]["vehicle_protocol"] == "ISO 15765-4 (CAN 11/500)"
    assert saved["transport"]["can_bitrate"] == 500000
    assert saved["vehicle"]["vin"] == "1FTPX12514KD93221"
    assert not (session / "session.json.tmp").exists()


def test_manifest_git_sha_failure_is_nonfatal(tmp_path):
    repo = tmp_path / "repo"
    session = tmp_path / "session"
    (repo / "definitions").mkdir(parents=True)

    def broken():
        raise RuntimeError("git unavailable")

    manifest = SessionManifest(session, repo, session_id="session-a", git_sha_resolver=broken)
    data = manifest.initialize()
    assert data["git_sha"] is None


def test_finalize_sets_end_timestamp_without_losing_metadata(tmp_path):
    repo = tmp_path / "repo"
    session = tmp_path / "session"
    (repo / "definitions").mkdir(parents=True)
    manifest = SessionManifest(session, repo, session_id="session-a", git_sha_resolver=lambda: "abc")
    manifest.initialize()
    manifest.update(vin="1FTPX12514KD93221")

    final = manifest.finalize()

    assert final["ended_at"].endswith("Z")
    assert final["vehicle"]["vin"] == "1FTPX12514KD93221"
    assert read_manifest(session / "session.json") == final
