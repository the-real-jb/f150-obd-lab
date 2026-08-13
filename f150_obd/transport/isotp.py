from __future__ import annotations

import re
from dataclasses import dataclass


_HEX = re.compile(r"^[0-9A-F]+$")


@dataclass(frozen=True)
class CanFrame:
    can_id: str
    data: bytes


def _normalize_line(line: str) -> list[str]:
    text = line.strip().upper().replace("\r", "")
    if not text or text in {">", "SEARCHING..."} or text.startswith("SEARCHING"):
        return []
    tokens = text.replace(":", " ").split()
    if len(tokens) >= 2:
        return tokens
    compact = re.sub(r"\s+", "", text)
    if len(compact) >= 5 and len(compact) % 2 == 1 and _HEX.match(compact):
        return [compact[:3]] + [compact[i : i + 2] for i in range(3, len(compact), 2)]
    return tokens


def parse_can_lines(raw: str) -> list[CanFrame]:
    frames: list[CanFrame] = []
    for line in raw.splitlines():
        tokens = _normalize_line(line)
        if len(tokens) < 2:
            continue
        can_id = tokens[0]
        if not (_HEX.match(can_id) and len(can_id) in (3, 8)):
            continue
        byte_tokens = tokens[1:]
        if not all(len(token) == 2 and _HEX.match(token) for token in byte_tokens):
            continue
        frames.append(CanFrame(can_id=can_id, data=bytes(int(token, 16) for token in byte_tokens)))
    return frames


def reassemble_isotp(frames: list[CanFrame]) -> tuple[str | None, bytes | None]:
    if not frames:
        return None, None
    can_id = frames[0].can_id
    same = [frame for frame in frames if frame.can_id == can_id and frame.data]
    if not same:
        return can_id, None

    first = same[0].data
    frame_type = first[0] >> 4
    if frame_type == 0:
        length = first[0] & 0x0F
        return can_id, first[1 : 1 + length]
    if frame_type != 1 or len(first) < 2:
        # Some ELM configurations can hide PCI bytes. Return raw bytes rather than guessing.
        return can_id, first

    total_length = ((first[0] & 0x0F) << 8) | first[1]
    payload = bytearray(first[2:])
    expected_sequence = 1
    for frame in same[1:]:
        if not frame.data or frame.data[0] >> 4 != 2:
            continue
        sequence = frame.data[0] & 0x0F
        if sequence != (expected_sequence & 0x0F):
            return can_id, None
        payload.extend(frame.data[1:])
        expected_sequence += 1
        if len(payload) >= total_length:
            break
    if len(payload) < total_length:
        return can_id, None
    return can_id, bytes(payload[:total_length])


def payload_from_elm(raw: str) -> tuple[str | None, bytes | None]:
    return reassemble_isotp(parse_can_lines(raw))
