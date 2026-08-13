from __future__ import annotations


_PREFIX = ("P", "C", "B", "U")


def decode_dtc_pair(first: int, second: int) -> str:
    letter = _PREFIX[(first >> 6) & 0x03]
    digit1 = (first >> 4) & 0x03
    digit2 = first & 0x0F
    digit3 = (second >> 4) & 0x0F
    digit4 = second & 0x0F
    return f"{letter}{digit1:X}{digit2:X}{digit3:X}{digit4:X}"


def decode_dtcs(data: bytes) -> list[str]:
    dtcs: list[str] = []
    for index in range(0, len(data) - 1, 2):
        first, second = data[index], data[index + 1]
        if first == 0 and second == 0:
            continue
        dtcs.append(decode_dtc_pair(first, second))
    return dtcs
