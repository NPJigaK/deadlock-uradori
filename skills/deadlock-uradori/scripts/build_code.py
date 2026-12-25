# SPDX-License-Identifier: PolyForm-Strict-1.0.0
"""Encode a new anonymous CMsgHeroBuild from resolved IDs and display text.

Wire schema: SteamDatabase/Protobufs, deadlock/citadel_gcmessages_common.proto.
"""

import base64
import struct

MAX_SIZE = 16000
# Local display limits in UTF-8 bytes, independent of the protobuf size limit.
MAX_NAME = 48
MAX_NOTE = 128


def _uint(value):
    if type(value) is not int or not 0 <= value < 2**32:
        raise ValueError("invalid uint32")
    result = bytearray()
    while value >= 128:
        result.append(128 | (value & 127))
        value >>= 7
    result.append(value)
    return bytes(result)


def _blob(field, data):
    return bytes([(field << 3) | 2]) + _uint(len(data)) + data


def _text(field, value, limit):
    if not isinstance(value, str) or not value.strip() or "<" in value or ">" in value:
        raise ValueError("invalid display text")
    if not value.replace("\u3000", " ").isprintable():
        raise ValueError("invalid display text")
    data = value.encode("utf-8")
    if len(data) > limit:
        raise ValueError(f"display text exceeds {limit} UTF-8 bytes")
    return _blob(field, data)


def _group(group):
    category = bytearray()
    for item in group["items"]:
        mod = b"\x08" + _uint(item["id"])
        if "note" in item:
            mod += _text(2, item["note"], MAX_NOTE)
        if "target" in item:
            mod += b"\x28" + _uint(item["target"])
        category += _blob(1, mod)
    category += _text(2, group["name"], MAX_NAME)
    width, height = 360, 163
    if "description" in group:
        category += _text(3, group["description"], MAX_NOTE)
        width, height = 524, 193
    category += struct.pack("<BfBf", 37, width, 45, height)
    if group.get("optional"):
        category += b"\x30\x01"
    return _blob(1, category)


def _order(skills, unlocks, upgrades, notes):
    if (not isinstance(unlocks, list) or not isinstance(upgrades, list)
            or any(type(slot) is not int for slot in unlocks + upgrades)
            or sorted(unlocks) != [1, 2, 3, 4] or unlocks[-1] != 4
            or sorted(upgrades) != [1, 1, 1, 2, 2, 2, 3, 3, 3, 4, 4, 4]):
        raise ValueError("expected four unlocks and twelve upgrades")
    if notes is None:
        notes = {}
    if not isinstance(notes, dict) or not notes.keys() <= {str(i) for i in range(1, 13)}:
        raise ValueError("notes must index upgrade steps from 1 to 12")

    changes = bytearray()
    ranks = [0] * 4
    for currency, slots in ((2, unlocks), (1, upgrades)):
        for step, slot in enumerate(slots, 1):
            index = slot - 1
            cost = 1
            if currency == 1:
                cost = (1, 2, 5)[ranks[index]]
                ranks[index] += 1
            # Protobuf int32 sign-extends negative values to a ten-byte varint.
            delta = bytes([256 - cost]) + b"\xff" * 8 + b"\x01"
            change = b"\x08" + skills[index] + b"\x10" + _uint(currency) + b"\x18" + delta
            if currency == 1 and str(step) in notes:
                change += _text(4, notes[str(step)], MAX_NOTE)
            changes += _blob(1, change)
    return _blob(2, changes)


def _pack(raw):
    size = len(raw)
    if not 0 < size <= MAX_SIZE:
        raise ValueError("CMsgHeroBuild size out of bounds")
    # RFC 8878: single segment with one final raw block and a declared size.
    header = bytes([0x20, size]) if size < 256 else b"\x60" + struct.pack("<H", size - 256)
    frame = b"\x28\xb5\x2f\xfd" + header + (8 * size + 1).to_bytes(3, "little") + raw
    return base64.b64encode(frame).decode("ascii")


def encode(hero_id, name, groups, skills, unlocks=None, upgrades=None, notes=None):
    """Return standard Base64. Skills are IDs in slot order, targets are resolved IDs."""
    if not isinstance(skills, list) or len(skills) != 4:
        raise ValueError("expected four skill IDs")
    skill_ids = [_uint(skill) for skill in skills]
    details = bytearray()
    for group in groups:
        details += _group(group)
    if unlocks is not None or upgrades is not None or notes is not None:
        details += _order(skill_ids, unlocks, upgrades, notes)
    # New draft ID and version zero. Omit author, origin and publication metadata.
    draft = b"\x08" + _uint(0xFFFFFFFF) + b"\x10" + _uint(hero_id) + _text(5, name, MAX_NAME)
    return _pack(draft + b"\x40\x00" + _blob(10, details))
