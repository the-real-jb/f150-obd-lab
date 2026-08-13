from f150_obd.formatting import format_result, snapshot_rows
from f150_obd.interpreter import DiagnosticInterpreter


def test_console_formatter_hides_hex_behind_human_value_not_instead_of_it():
    result = DiagnosticInterpreter().interpret("0105", "7E8 03 41 05 42").to_dict()
    text = format_result(result)
    assert "Engine coolant temperature" in text
    assert "26 °C" in text
    assert "78.8 °F" in text
    assert "7E8 03 41 05 42" in text


def test_snapshot_rows_separates_can_and_host_baud():
    rows = dict(snapshot_rows({"values": {}, "transport": {"can_id_width": 11, "can_bitrate": 500000, "host_baud": 38400}}))
    assert rows["CAN"] == "11-bit / 500,000 bit/s"
    assert rows["Host Serial"] == "38,400 baud"
