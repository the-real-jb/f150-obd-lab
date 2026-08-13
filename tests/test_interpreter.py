from f150_obd.decode.obd_mode03 import decode_dtc_pair
from f150_obd.interpreter import DiagnosticInterpreter
from f150_obd.transport.isotp import parse_can_lines, payload_from_elm


def test_coolant_fixture():
    result = DiagnosticInterpreter().interpret("0105", "7E8 03 41 05 42", 10)
    assert result.diagnostic_status == "positive"
    assert result.metric == "coolant_temp"
    assert result.value == 26
    assert round(result.alternate_value, 1) == 78.8
    assert result.alternate_unit == "degF"


def test_rpm_and_speed_fixtures():
    interpreter = DiagnosticInterpreter()
    rpm = interpreter.interpret("010C", "7E8 04 41 0C 00 00")
    speed = interpreter.interpret("010D", "7E8 03 41 0D 00")
    assert rpm.value == 0
    assert speed.value == 0
    assert speed.alternate_unit == "mph"


def test_compact_can_frame_decodes_rpm():
    result = DiagnosticInterpreter().interpret("010C", "7E804410C1AF8")
    assert result.value == 1726


def test_supported_pid_bitmap_uses_vehicle_capture():
    result = DiagnosticInterpreter().interpret("0100", "SEARCHING...\n7E8 06 41 00 BF 9F B9 91")
    supported = result.details["supported_pids"]
    for pid in (0x04, 0x05, 0x06, 0x07, 0x08, 0x09, 0x0C, 0x0D, 0x0E, 0x0F, 0x10, 0x11, 0x20):
        assert pid in supported


def test_isotp_vin_fixture():
    raw = (
        "7E8 10 14 49 02 01 31 46 54\n"
        "7E8 21 50 58 31 32 35 31 34\n"
        "7E8 22 4B 44 39 33 32 32 31"
    )
    can_id, payload = payload_from_elm(raw)
    assert can_id == "7E8"
    assert payload is not None and len(payload) == 0x14
    result = DiagnosticInterpreter().interpret("0902", raw)
    assert result.value == "1FTPX12514KD93221"


def test_negative_response_is_not_diagnostic_success():
    result = DiagnosticInterpreter().interpret("22114E", "7E8 03 7F 22 12")
    assert result.transport_ok is True
    assert result.ecu_responded is True
    assert result.diagnostic_status == "negative"
    assert result.service == "22"
    assert result.identifier == "114E"
    assert result.negative_response_code == "12"
    assert result.confidence == "ford_pid_semantics_verified_request_encoding_rejected_on_vehicle"


def test_dtc_decoder():
    assert decode_dtc_pair(0x01, 0x71) == "P0171"
    assert decode_dtc_pair(0x03, 0x02) == "P0302"
