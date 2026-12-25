# SPDX-License-Identifier: PolyForm-Strict-1.0.0
"""Offline wire-format checks with synthetic IDs and text."""

import base64
from pathlib import Path
import sys
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / "skills/deadlock-uradori/scripts"
sys.path.insert(0, str(SCRIPTS))
import build_code

GROUPS = [{"name": "G", "items": [{"id": 2}]}]
SKILLS = [11, 12, 13, 14]
UNLOCKS = [2, 1, 3, 4]
UPGRADES = [4, 1, 2, 3] * 3


def encode(**fields):
    defaults = dict(hero_id=1, name="B", groups=GROUPS, skills=SKILLS)
    return build_code.encode(**(defaults | fields))


class BuildCodeTests(unittest.TestCase):
    def test_anonymous_draft_and_group_fields(self):
        self.assertEqual(encode(), "KLUv/SAiEQEACP////8PEAEqAUJAAFITChEKAggCEgFHJQAAtEMtAAAjQw==")
        groups = [{"name": "G", "description": "D", "optional": True,
                   "items": [{"id": 2**32 - 1, "note": "N", "target": 13}]}]
        self.assertEqual(encode(groups=groups),
                         "KLUv/SAwgQEACP////8PEAEqAUJAAFIhCh8KCwj/////DxIBTigNEgFHGgFEJQAAA0QtAABBQzAB")

    def test_skill_order_and_paid_notes(self):
        order = dict(unlocks=UNLOCKS, upgrades=UPGRADES)
        self.assertEqual(encode(**order), encode(**order, notes={}))
        frame = base64.b64decode(encode(**order, notes={"1": "初", "12": "終"}), validate=True)
        # The four unlocks and three paid ranks each have a distinct slot order.
        expected = bytearray()
        for ids, currency, first_byte in [([12, 11, 13, 14], 2, 255),
                                          ([14, 11, 12, 13], 1, 255),
                                          ([14, 11, 12, 13], 1, 254),
                                          ([14, 11, 12, 13], 1, 251)]:
            for skill in ids:
                change = bytes([8, skill, 16, currency, 24, first_byte]) + b"\xff" * 8 + b"\x01"
                if currency == 1 and first_byte == 255 and skill == 14:
                    change += b"\x22\x03" + "初".encode()
                if first_byte == 251 and skill == 13:
                    change += b"\x22\x03" + "終".encode()
                expected += bytes([10, len(change)]) + change
        self.assertTrue(frame.endswith(b"\x12\x9a\x02" + expected))

    def test_incomplete_or_invalid_order(self):
        for fields in (dict(notes={}), dict(unlocks=UNLOCKS), dict(upgrades=UPGRADES),
                       dict(unlocks=[], upgrades=[]), dict(unlocks=[1, 2, 4, 3], upgrades=UPGRADES),
                       dict(unlocks=UNLOCKS, upgrades=UPGRADES[:-1]),
                       dict(unlocks=UNLOCKS, upgrades=[4, True] + UPGRADES[2:])):
            with self.assertRaises(ValueError):
                encode(**fields)
        for notes in ([], {1: "N"}, {"0": "N"}, {"13": "N"}, {"01": "N"}, {"1": None}):
            with self.assertRaises(ValueError):
                encode(unlocks=UNLOCKS, upgrades=UPGRADES, notes=notes)

    def test_invalid_ids_and_labels(self):
        for value in (True, -1, 2**32, 1.0, "1"):
            with self.assertRaises(ValueError):
                encode(hero_id=value)
            with self.assertRaises(ValueError):
                encode(skills=[value, 2, 3, 4])
            with self.assertRaises(ValueError):
                encode(groups=[dict(GROUPS[0], items=[{"id": 2, "target": value}])])
        for name in ("", "　", "a\n", "a\u202e", "\ud800", "<tag>", "a>", None, "字" * 17):
            with self.assertRaises(ValueError):
                encode(name=name)
        encode(name="字" * 15 + "　", groups=[dict(GROUPS[0], description="a" * 128)])
        with self.assertRaises(ValueError):
            encode(groups=[dict(GROUPS[0], description="a" * 129)])

    def test_raw_frame_size_boundaries(self):
        for size in (1, 255, 256, 16000):
            raw = b"x" * size
            frame = base64.b64decode(build_code._pack(raw), validate=True)
            header = bytes([32, size]) if size < 256 else b"\x60" + (size - 256).to_bytes(2, "little")
            self.assertEqual(frame, b"\x28\xb5\x2f\xfd" + header
                             + (size * 8 + 1).to_bytes(3, "little") + raw)
        for size in (0, 16001):
            with self.assertRaises(ValueError):
                build_code._pack(b"x" * size)


if __name__ == "__main__":
    unittest.main()
