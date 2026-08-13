from __future__ import annotations

from .interpreter import DiagnosticInterpreter


def main() -> int:
    interpreter = DiagnosticInterpreter()
    checks = []

    coolant = interpreter.interpret("0105", "7E8 03 41 05 42")
    checks.append((coolant.value == 26 and round(float(coolant.alternate_value), 1) == 78.8, "coolant decoder"))

    rpm = interpreter.interpret("010C", "7E8 04 41 0C 00 00")
    checks.append((rpm.value == 0, "RPM decoder"))

    compact_rpm = interpreter.interpret("010C", "7E804410C1AF8")
    checks.append((compact_rpm.value == 1726, "compact CAN parser"))

    speed = interpreter.interpret("010D", "7E8 03 41 0D 00")
    checks.append((speed.value == 0, "speed decoder"))

    vin_raw = (
        "7E8 10 14 49 02 01 31 46 54\n"
        "7E8 21 50 58 31 32 35 31 34\n"
        "7E8 22 4B 44 39 33 32 32 31"
    )
    vin = interpreter.interpret("0902", vin_raw)
    checks.append((vin.value == "1FTPX12514KD93221", "ISO-TP VIN decoder"))

    negative = interpreter.interpret("22114E", "7E8 03 7F 22 12")
    checks.append((negative.transport_ok and negative.diagnostic_status == "negative" and negative.negative_response_code == "12", "negative-response model"))

    bitmap = interpreter.interpret("0100", "7E8 06 41 00 BF 9F B9 91")
    pids = set((bitmap.details or {}).get("supported_pids", []))
    checks.append(({0x04, 0x05, 0x0C, 0x0D, 0x10, 0x11, 0x20}.issubset(pids), "supported-PID bitmap"))

    failed = False
    for passed, name in checks:
        print(f"{'PASS' if passed else 'FAIL'}  {name}")
        failed = failed or not passed
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
