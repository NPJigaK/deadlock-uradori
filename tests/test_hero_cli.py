# SPDX-License-Identifier: PolyForm-Strict-1.0.0
"""Integration checks with fictional matches and no network."""
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from io import StringIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_match_discovery import DAY, sources
import match_discovery
import matches


class HeroCLI(unittest.TestCase):
    def setUp(self):
        self.topic = Path(self.enterContext(TemporaryDirectory())).resolve()
        row, info = sources()
        self.doc = dict(match_info=info, hero_build_ids={"987654321": 444})
        for p in info["players"]:
            p.update(hero_id=100+p["player_slot"], account_id=987654321, name="raw_name")
        self.payloads = {
            matches.detail_path(12): self.doc,
            "/v1/assets/client-versions": [32],
            "/v1/assets/heroes?client_version=32&language=english": [
                dict(id=107, name="Mo & Krill", disabled=True), dict(id=101, name="Silver")
            ],
            match_discovery.day_path(DAY): [dict(row, match_id=i) for i in range(60, 0, -1)],
        }
        self.get = self.enterContext(patch.object(
            matches.api, "get_json", side_effect=lambda path, limit: json.dumps(self.payloads[path]).encode()))
        self.folder = self.topic / "match-state-v1-12"

    def query(self, *args, code=0):
        with patch.object(sys, "argv", ["matches.py", str(self.topic), "12", *args]), \
                redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()) as err:
            if code == 2:
                with self.assertRaises(SystemExit) as exc:
                    matches.main()
                self.assertEqual(exc.exception.code, code)
            else:
                self.assertEqual(matches.main(), code)
        for raw in ("987654321", "raw_name", "account_id", "player_slot", "players", "document"):
            self.assertNotIn(raw, out.getvalue() + err.getvalue())
        if code != 2:
            return json.loads(out.getvalue())

    def test_invalid_input_never_fetches(self):
        for args in (("--hero", "0"), ("--hero", "4294967295"), ("--hero", "-3"),
                     ("--hero", " "), ("--hero", "1", "--hero", "2"), ("--hero", "1", "--details"),
                     ("--hero", "1", "--at", "3:00"), ("13", "--hero", "1")):
            self.query(*args, "--fetch", code=2)
        self.get.assert_not_called()

    def test_select_by_name_and_reuse_by_id_and_team(self):
        v = self.query("--hero", "mo & krill", "--fetch")
        self.assertEqual(v["requests"], 3)
        self.assertEqual(v["hero"], {"id": 107, "name": "Mo & Krill"})
        self.assertEqual(v["events"][0]["opponent"]["name"], "Silver")
        self.assertEqual(v["catalog"]["client"], 32)
        for args in (("--hero", "101"), ("--hero", "Silver", "--fetch"), ("--at", "end", "--fetch")):
            other = self.query(*args)
            self.assertEqual(other["snapshot"], v["snapshot"])
            self.assertEqual(other["requests"], 0)
        self.assertEqual(self.query("--hero", "No such hero", "--fetch", code=1)["error"],
                         "unknown_or_ambiguous_name")
        self.assertEqual(self.get.call_count, 3)

    def test_id_needs_no_catalog_and_name_failure_keeps_match(self):
        v = self.query("--hero", "107", "--fetch")
        self.assertEqual(v["hero"], {"id": 107})
        self.assertEqual(v["requests"], 1)
        self.get.side_effect = matches.api.Failure("http_429")
        unavailable = self.query("--hero", "Silver", "--fetch", code=1)
        self.assertEqual(unavailable["error"], "catalog_unavailable")
        self.assertEqual(unavailable["catalog"]["error"], "http_429")
        self.assertEqual(unavailable["snapshot"], v["snapshot"])
        self.assertEqual(self.query("--hero", "101")["status"], "ok")
        self.assertEqual(self.get.call_count, 2)

    def test_no_stale_answer_on_missing_hero_or_partial_record(self):
        self.folder.mkdir()
        now = int(time.time())
        changed = deepcopy(self.doc)
        changed["match_info"]["players"][6]["hero_id"] = 113
        del changed["match_info"]["players"][0]["death_details"]

        def save(data, t):
            return matches.save(self.folder, [12], json.dumps(data).encode(), t,
                                "https://" + matches.api.HOST + matches.detail_path(12))
        newest = save(changed, now)
        save(self.doc, now-1)
        missing = self.query("--hero", "107", "--fetch", code=1)
        self.assertEqual((missing["status"], missing["snapshot"]), ("not_found", newest))
        result = self.query("--hero", "113", "--fetch")
        self.assertEqual(result["snapshot"], newest)
        self.assertEqual(result["log_status"]["kills"], "missing")
        self.assertEqual(result["samples"][0]["net_worth"], 107)
        self.get.assert_not_called()

    def test_partial_hero_record_does_not_block_team_refresh(self):
        partial = deepcopy(self.doc)
        del partial["match_info"]["players"][0]["stats"]
        self.get.side_effect = [json.dumps(d).encode() for d in (partial, self.doc)]
        hero = self.query("--hero", "107", "--fetch")
        team = self.query("--at", "end", "--fetch")
        self.assertNotEqual(hero["snapshot"], team["snapshot"])
        self.assertEqual(team["invalid_snapshots"], 1)
        self.assertEqual(team["through_inclusive"][0]["score_status"], "sample_and_log")
        self.assertEqual(self.get.call_count, 2)

    def test_missing_stats_are_not_cached_by_discovery(self):
        data = self.payloads
        detail = data[matches.detail_path(12)]
        detail["match_info"]["match_id"] = 60
        broken = deepcopy(detail)
        del broken["match_info"]["players"][0]["stats"]
        self.get.side_effect = [json.dumps(v).encode() for v in (data[match_discovery.day_path(DAY)], broken, detail)]
        args = self.topic, DAY, [720], 2, None, True
        self.assertEqual(match_discovery.search(*args)["status"], "detail_unavailable")
        self.assertEqual(match_discovery.search(*args)["status"], "confirmed")
        self.assertEqual(self.get.call_count, 3)

    def test_same_second_refresh_uses_complete_record_in_either_order(self):
        broken = deepcopy(self.doc)
        del broken["match_info"]["players"][0]["death_details"]
        data = [([12], json.dumps(doc).encode(), 123, label)
                for doc, label in ((broken, "partial"), (self.doc, "full"))]
        for order in (data, data[::-1]):
            with patch.object(matches, "snapshots", return_value=order):
                self.assertEqual(self.query("--hero", "107")["snapshot"], "full")
        other = deepcopy(self.doc)
        other["match_info"]["players"][6]["hero_id"] = 144
        data.append(([12], json.dumps(other).encode(), 123, "other"))
        with patch.object(matches, "snapshots", return_value=data):
            self.assertEqual(self.query("--hero", "107", "--fetch", code=1)["error"], "ambiguous_snapshots")
        self.get.assert_not_called()

    def test_discovery_reuses_detail_for_hero(self):
        detail = self.payloads[matches.detail_path(12)]
        detail["match_info"]["match_id"] = 60
        self.payloads[matches.detail_path(60)] = detail
        result = match_discovery.search(self.topic, DAY, [720], 2, None, True)
        self.assertEqual(result["status"], "confirmed")
        hero = matches.hero_timeline(self.topic, self.topic / "match-state-v1-60", 60, 107, False)
        self.assertEqual(hero["snapshot"], result["detail"]["snapshot"])
        self.assertEqual(hero["requests"], 0)
        self.assertEqual(hero["status"], "ok")
        self.assertEqual(self.get.call_count, 2)
