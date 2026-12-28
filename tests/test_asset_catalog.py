# SPDX-License-Identifier: PolyForm-Strict-1.0.0
"""Check match name resolution against the build-v1 cache without network access."""

import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / "skills/deadlock-uradori/scripts"
sys.path.insert(0, str(SCRIPTS))
import asset_catalog
import deadlock_api as api


class AssetCatalogTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.topic = Path(temp.name).resolve()
        self.versions = "/v1/assets/client-versions"
        self.heroes = "/v1/assets/heroes?client_version=12&language=english"
        self.data = {self.versions: [12, 10], self.heroes: [
            dict(id=18, name="Mo & Krill"), dict(id=83, name="hero_testhero", player_selectable=False)]}
        self.clock = patch.object(asset_catalog.time, "time", return_value=100000)
        self.now = self.clock.start()
        self.addCleanup(self.clock.stop)
        fetch = patch.object(api, "get_json", side_effect=lambda path, limit: json.dumps(self.data[path]).encode())
        self.get = fetch.start()
        self.addCleanup(fetch.stop)

    def lookup(self, online=True):
        self.get.reset_mock()
        self.report = dict(requests=0, sources=[])
        try:
            return asset_catalog.hero_names(self.topic, online, self.report)
        finally:
            self.assertEqual(self.report["requests"], self.get.call_count)
            self.assertLessEqual(self.get.call_count, 2)

    def test_independent_expiry_and_provenance(self):
        with self.assertRaisesRegex(api.Failure, "offline_miss"):
            self.lookup(False)
        self.assertEqual(self.lookup(), {18: "Mo & Krill", 83: "hero_testhero"})
        self.assertEqual(self.report["client"], 12)
        self.assertEqual(self.report["sources"], [
            dict(endpoint="https://" + api.HOST + path, source="api", fetched_at=100000)
            for path in (self.versions, self.heroes)])
        self.now.return_value = 100899
        self.lookup(False)
        self.assertEqual(self.report["requests"], 0)
        self.now.return_value = 100900
        with self.assertRaisesRegex(api.Failure, "offline_miss"):
            self.lookup(False)
        self.lookup()
        self.assertEqual(self.report["requests"], 1)
        self.assertEqual(self.report["sources"][1]["fetched_at"], 100000)
        self.now.return_value = 186399
        self.lookup()
        self.assertEqual(self.report["requests"], 1)
        self.now.return_value = 186400
        self.lookup()
        self.assertEqual(self.report["requests"], 1)
        self.assertEqual(self.get.call_args.args[0], self.heroes)

    def test_invalid_full_roster_is_never_cached(self):
        for invalid in (dict(id=18, name="Other"), dict(id=2, name="MO & krill"),
                        dict(id=True, name="Other"), dict(id=0, name="Other"), dict(id=2)):
            with self.subTest(row=invalid):
                self.data[self.heroes] = [dict(id=18, name="Mo & Krill"), invalid]
                with self.assertRaisesRegex(api.Failure, "invalid_public_data"):
                    self.lookup()
                with self.assertRaisesRegex(api.Failure, "offline_miss"):
                    self.lookup(False)
        for name in ("", " Hero", "Hero ", "Hero\n", "Hero\x00", "Hero\u202e", "<tag>", "A|B", "A" * 101):
            with self.subTest(name=name), self.assertRaises(ValueError):
                asset_catalog.names([dict(id=1, name=name)])

    def test_invalid_version_stops_before_hero_request(self):
        self.data[self.versions] = [12, True]
        with self.assertRaisesRegex(api.Failure, "invalid_public_data"):
            self.lookup()
        self.assertEqual(self.report["requests"], 1)
        self.assertNotIn("client", self.report)


if __name__ == "__main__":
    unittest.main()
