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
import asset_catalog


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
                     ("--hero", "1", "--at", "3:00"), ("13", "--hero", "1"),
                     ("--interval", "6:00", "3:00"), ("--interval", "3:00", "03:00"),
                     ("--interval", "end", "end"), ("--interval", "end", "6:00"),
                     ("--interval", "3:00", "6:60"), ("--interval", "3:00"),
                     ("--interval", "3:00", "6:00", "--interval", "6:00", "9:00"),
                     ("13", "--interval", "3:00", "6:00"),
                     ("--interval", "3:00", "6:00", "--at", "end"),
                     ("--interval", "3:00", "6:00", "--hero", "107"),
                     ("--interval", "3:00", "6:00", "--details"),
                     ("13", "--swings"), ("--swings", "--details"), ("--swings", "--at", "end"),
                     ("--swings", "--hero", "107"), ("--swings", "--interval", "3:00", "6:00")):
            self.query(*args, "--fetch", code=2)
        self.get.assert_not_called()

    def test_items_require_one_hero_and_one_window(self):
        for args in ((), ("--swings",), ("--interval", "3:00", "6:00"),
                     ("--hero", "107", "--items", "9:00", "12:00")):
            self.query(*args, "--items", "3:00", "6:00", "--fetch", code=2)
        for pair in (("end", "6:00"), ("6:00", "6:00"), ("9:00", "6:00")):
            self.query("--hero", "107", "--items", *pair, "--fetch", code=2)
        self.get.assert_not_called()

    def test_item_window_pins_version_and_reuses_all_sources(self):
        path = "/v1/assets/items?client_version=32&language=english"
        self.payloads[path] = [dict(id=5, type="upgrade", name="Old Gear", shopable=False)]
        self.doc["match_info"]["players"][6]["items"] = [dict(item_id=5, game_time_s=601)]
        before = self.query("--hero", "107", "--fetch")
        self.assertEqual(before["requests"], 1)
        args = ("--items", "9:00", "12:00")
        named = self.query("--hero", "Mo & Krill", *args, "--fetch")
        self.assertEqual((named["requests"], named["catalog"]["client"]), (3, 32))
        self.assertEqual(named["snapshot"], before["snapshot"])
        self.assertEqual(named["items_status"], "complete")
        self.assertEqual(named["events"][-1]["item"], {"id": 5, "name": "Old Gear"})
        self.assertEqual(named["interval"], before["intervals"][2])
        self.assertTrue(named["catalog"]["sources"][-1]["endpoint"].endswith(path))
        for flags in ((), ("--fetch",)):
            again = self.query("--hero", "107", *args, *flags)
            self.assertEqual(again["events"], named["events"])
            self.assertEqual(again["requests"], 0)
        self.assertEqual(self.get.call_count, 4)
        plain = self.query("--hero", "107")
        self.assertEqual(len(plain["catalog"]["sources"]), 2)
        self.assertNotIn("items_status", plain)

    def test_item_catalog_failure_preserves_hero_and_kill_records(self):
        self.doc["match_info"]["players"][6]["items"] = [dict(item_id=5, game_time_s=601)]
        first = self.query("--hero", "Mo & Krill", "--fetch")
        self.get.side_effect = matches.api.Failure("http_429")
        args = ("--hero", "Mo & Krill", "--items", "9:00", "12:00")
        for flags, error in ((("--fetch",), "http_429"), ((), "offline_miss")):
            view = self.query(*args, *flags)
            self.assertEqual(view["catalog"]["error"], error)
            self.assertEqual(view["requests"], len(flags))
            self.assertEqual(view["snapshot"], first["snapshot"])
            self.assertEqual(view["hero"], first["hero"])
            self.assertEqual(view["items_status"], "missing")
            self.assertEqual(view["events"][0]["opponent"]["name"], "Silver")
            self.assertEqual(view["events"][-1]["kind"], "unclassified")
            self.assertEqual(view["interval"]["kills"]["log"], 2)

    def test_items_skip_lookup_on_unresolved_selection(self):
        self.query("--hero", "Silver", "--fetch")
        for hero, stop in (("Unknown", "6:00"), ("107", "9:00"), ("222", "6:00")):
            r = self.query("--hero", hero, "--items", "3:00", stop, "--fetch", code=1)
            self.assertEqual(r["requests"], 0)
            self.assertNotIn("events", r)
        self.assertEqual(self.get.call_count, 3)

    def add_item_fixture(self):
        self.payloads["/v1/assets/items?client_version=32&language=english"] = [
            dict(id=5, type="upgrade", name="Old Gear")]
        self.doc["match_info"]["players"][6]["items"] = [dict(item_id=5, game_time_s=601)]

    def test_numeric_items_survive_unavailable_hero_names(self):
        self.add_item_fixture()
        heroes = "/v1/assets/heroes?client_version=32&language=english"
        args = ("--items", "9:00", "12:00")
        self.query("--hero", "107", "--fetch")
        self.payloads[heroes].append(dict(id=201, name="Unrelated\nName"))
        report = dict(requests=0, sources=[])
        with asset_catalog.catalog_version(self.topic, True, report) as (folder, client):
            asset_catalog.assets(folder, report, True, client, "heroes")
            asset_catalog.assets(folder, report, True, client, "items")
        self.get.reset_mock()
        named = self.query("--hero", "Mo & Krill", *args, code=1)
        self.assertEqual(named["error"], "catalog_unavailable")
        view = self.query("--hero", "107", *args)
        self.get.assert_not_called()
        self.assertEqual(view["items_status"], "complete")
        self.assertEqual(view["hero"], {"id": 107})
        self.assertEqual(view["catalog"]["sources"][1]["source"], "cache")
        self.assertEqual(view["interval"]["kills"]["log"], 2)
        self.assertEqual(view["events"][-1]["item"], {"id": 5, "name": "Old Gear"})

    def test_numeric_items_survive_hero_fetch_failure(self):
        self.add_item_fixture()
        fetch = self.get.side_effect

        def fail_heroes(path, limit):
            if path.startswith("/v1/assets/heroes?"):
                raise matches.api.Failure("http_429")
            return fetch(path, limit)

        self.get.side_effect = fail_heroes
        view = self.query("--hero", "107", "--items", "9:00", "12:00", "--fetch")
        self.assertEqual(view["catalog"]["error"], "http_429")
        self.assertEqual(view["catalog"]["sources"][1]["source"], "api")
        self.assertIn("/heroes?", self.get.call_args.args[0])
        self.assertEqual(view["items_status"], "complete")
        self.assertEqual(view["events"][0]["opponent"], {"id": 101})
        self.assertEqual(view["interval"]["kills"]["log"], 2)
        self.assertEqual(view["events"][-1]["item"], {"id": 5, "name": "Old Gear"})

    def test_numeric_items_stop_network_after_rate_limit(self):
        self.add_item_fixture()
        self.get.side_effect = [json.dumps(self.doc).encode(), b"[32]", matches.api.Failure("http_429")]
        view = self.query("--hero", "107", "--items", "9:00", "12:00", "--fetch")
        self.assertEqual(view["requests"], 3)
        self.assertIn("/items?", self.get.call_args.args[0])
        self.assertEqual(view["catalog"]["error"], "http_429")
        self.assertEqual(view["events"][-1]["kind"], "unclassified")
        self.assertEqual(view["interval"]["kills"]["log"], 2)

    def test_items_skip_fetch_for_unresolved_id_or_invalid_window(self):
        root = self.topic
        for hero, stop, status in (("107", "9:00", "not_adjacent"), ("222", "6:00", "not_found"),
                                   ("Silver", "9:00", "not_adjacent")):
            with self.subTest(hero=hero):
                self.topic = root / hero
                self.query("--hero", "107", "--fetch")
                self.get.reset_mock()
                view = self.query("--hero", hero, "--items", "3:00", stop, "--fetch", code=1)
                self.assertEqual(view["status"], status)
                self.get.assert_not_called()

    def test_skip_item_catalog_without_window_candidates(self):
        root = self.topic
        target = self.doc["match_info"]["players"][6]
        for i, (hero, rows, status) in enumerate((
            ("107", None, "missing"), ("107", [], "complete"), ("107", {}, "invalid"),
            ("107", [dict(item_id=5, game_time_s=540)], "complete"),
            ("Mo & Krill", [dict(item_id=True, game_time_s=601)], "partial"),
        )):
            with self.subTest(rows=rows):
                self.topic = root / str(i)
                if rows is not None:
                    target["items"] = rows
                view = self.query("--hero", hero, "--items", "9:00", "12:00", "--fetch")
                self.assertEqual(view["items_status"], status)
                self.assertEqual(view["interval"]["kills"]["log"], 2)
                self.assertEqual(view["events"][0]["opponent"]["name"], "Silver")
                self.assertEqual(view["requests"], 3)  # match, version, names

    def test_no_events_or_item_candidates_need_no_catalog_fetch_by_id(self):
        view = self.query("--hero", "107", "--items", "3:00", "6:00", "--fetch")
        self.assertEqual(view["items_status"], "missing")
        self.assertEqual(view["events"], [])
        self.assertEqual(view["requests"], 1)
        self.get.assert_called_once()

    def test_unknown_name_survives_catalog_close_failure(self):
        self.query("--hero", "Silver", "--fetch")
        with patch.object(asset_catalog.api, "topic_lock") as lock:
            lock.return_value.__exit__.side_effect = OSError("close")
            view = self.query("--hero", "Unknown", "--items", "9:00", "12:00", code=1)
        self.assertEqual(view["error"], "unknown_or_ambiguous_name")
        self.assertEqual(view["catalog"]["error"], "catalog_unavailable")

    def test_select_by_name_and_reuse_by_id_and_team(self):
        v = self.query("--hero", "mo & krill", "--fetch")
        self.assertEqual(v["requests"], 3)
        self.assertEqual(v["hero"], {"id": 107, "name": "Mo & Krill"})
        self.assertEqual(v["events"][0]["opponent"]["name"], "Silver")
        self.assertEqual(v["catalog"]["client"], 32)
        for args in (("--hero", "101"), ("--hero", "Silver", "--fetch"), ("--at", "end", "--fetch"),
                     ("--interval", "3:00", "6:00", "--fetch")):
            other = self.query(*args)
            self.assertEqual(other["snapshot"], v["snapshot"])
            self.assertEqual(other["requests"], 0)
        self.assertEqual(self.query("--hero", "No such hero", "--fetch", code=1)["error"],
                         "unknown_or_ambiguous_name")
        self.assertEqual(self.get.call_count, 3)

    def test_interval_reuses_match_and_catalog_for_all_views(self):
        result = self.query("--interval", "20:00", "end", "--fetch")
        self.assertEqual((result["status"], result["from"], result["to"]), ("ok", "20:00", "22:30"))
        self.assertEqual(result["requests"], 3)
        rows = result["rows"]
        self.assertEqual(len(rows), 12)
        by_id = {row["hero"]["id"]: row for row in rows}
        self.assertEqual(set(by_id), set(range(101, 113)))
        self.assertEqual(by_id[107]["hero"], {"id": 107, "name": "Mo & Krill"})
        self.assertEqual(by_id[101]["hero"], {"id": 101, "name": "Silver"})
        for hero_id, row in by_id.items():
            self.assertEqual(row["team"], "team1" if hero_id <= 106 else "team0")
            for field in ("net_worth", "assists", "neutral_kills", "creep_kills", "player_damage"):
                self.assertIn(field, row)
            for field in ("kills", "deaths"):
                self.assertEqual(set(row[field]), {"sample", "log", "check"})
        for args in (("--interval", "9:00", "12:00"), ("--hero", "Silver"), ("--at", "end")):
            other = self.query(*args, "--fetch")
            self.assertEqual(other["snapshot"], result["snapshot"])
            self.assertEqual(other["requests"], 0)
        self.assertEqual(self.get.call_count, 3)

    def test_swings_reuses_match_and_catalog_including_unverified_end(self):
        players = self.doc["match_info"]["players"]
        for sample in players[0]["stats"][1:]:
            sample["net_worth"] += 15
        players[0]["net_worth"] += 15
        players[6]["stats"][-1]["net_worth"] += 25
        del players[0]["death_details"]
        result = self.query("--swings", "--fetch")
        self.assertEqual((result["status"], result["requests"]), ("ok", 3))
        self.assertEqual(result["points"][1]["heroes"], [{"id": 101, "name": "Silver"}])
        self.assertEqual(result["unverified_end"]["heroes"], [{"id": 107, "name": "Mo & Krill"}])
        for args in (("--hero", "Silver"), ("--swings",)):
            other = self.query(*args)
            self.assertEqual(other["snapshot"], result["snapshot"])
            self.assertEqual(other["requests"], 0)
        self.assertEqual(self.get.call_count, 3)

    def test_constant_gap_needs_no_names(self):
        for player in self.doc["match_info"]["players"]:
            for row in player["stats"]:
                row["net_worth"] = player["net_worth"]
        result = self.query("--swings", "--fetch")
        self.assertEqual(result["requests"], 1)
        self.get.assert_called_once()
        self.assertFalse(any("heroes" in p for p in result["points"]))
        self.assertFalse(any("largest" in p for p in result["points"]))
        self.assertNotIn("end_from_totals", result)

    def test_swings_resolves_a_hero_only_present_in_totals(self):
        self.doc["match_info"]["players"][0]["net_worth"] += 100
        result = self.query("--swings", "--fetch")
        self.assertEqual(result["requests"], 3)
        self.assertEqual(result["unverified_end"]["change"], 0)
        self.assertEqual(result["end_from_totals"]["heroes"], [{"id": 101, "name": "Silver"}])
        again = self.query("--swings", "--fetch")
        self.assertEqual(again["snapshot"], result["snapshot"])
        self.assertEqual(again["requests"], 0)
        self.assertEqual(self.get.call_count, 3)

    def test_swings_keeps_ids_when_catalog_fails(self):
        self.doc["match_info"]["players"][6]["stats"][1]["net_worth"] += 10
        self.get.side_effect = [json.dumps(self.doc).encode(), matches.api.Failure("http_429")]
        result = self.query("--swings", "--fetch")
        self.assertEqual(result["catalog"]["error"], "http_429")
        self.assertEqual(result["points"][1]["heroes"], [{"id": 107}])
        self.assertEqual(result["requests"], 2)

    def test_nonadjacent_interval_skips_catalog(self):
        result = self.query("--interval", "3:00", "9:00", "--fetch", code=1)
        self.assertEqual(result["status"], "not_adjacent")
        self.assertEqual(result["scheduled"], ["3:00", "6:00", "9:00", "12:00", "15:00", "20:00", "22:30"])
        self.get.assert_called_once()
        self.assertEqual(self.get.call_args.args[0], matches.detail_path(12))

    def test_interval_keeps_ids_when_catalog_fails(self):
        self.get.side_effect = [json.dumps(self.doc).encode(), matches.api.Failure("http_429")]
        result = self.query("--interval", "3:00", "6:00", "--fetch")
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["catalog"]["error"], "http_429")
        self.assertCountEqual([row["hero"] for row in result["rows"]], [{"id": i} for i in range(101, 113)])
        self.assertEqual(result["requests"], 2)
        self.assertEqual(self.get.call_count, 2)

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
        hero = matches.player_report(self.topic, self.topic / "match-state-v1-60", 60, False, hero=107)
        self.assertEqual(hero["snapshot"], result["detail"]["snapshot"])
        self.assertEqual(hero["requests"], 0)
        self.assertEqual(hero["status"], "ok")
        self.assertEqual(self.get.call_count, 2)
