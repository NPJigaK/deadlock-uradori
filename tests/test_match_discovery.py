# SPDX-License-Identifier: PolyForm-Strict-1.0.0
from copy import deepcopy
from datetime import date, datetime, UTC
from io import StringIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_match_state import record
import match_discovery as discovery


DAY = date(2026, 1, 1)
START = "2026-01-01 12:00:00"


def sources():
    detail = record()["match_info"]
    detail["start_time"] = int(datetime.fromisoformat(START).replace(tzinfo=UTC).timestamp())
    row = dict(match_id=12, start_time=START, duration_s=1350, winning_team="Team1",
               not_scored=False, game_mode="Normal", match_mode="Ranked",
               match_outcome="TeamWin", players=[])
    for player in detail["players"]:
        # Team1 wins after falling behind by two kills and 36 souls.
        player["team"] = 1 - player["team"]
        bulk = dict(player_slot=player["player_slot"], team=f"Team{player['team']}",
                    kills=player["kills"], deaths=player["deaths"])
        for group, fields in (("stats", ("time_stamp_s", "kills", "deaths", "net_worth")),
                              ("death_details", ("game_time_s", "killer_player_slot"))):
            for key in fields:
                bulk[f"{group}_{key}"] = [entry[key] for entry in player[group]]
        row["players"].append(bulk)
    return row, detail


class DiscoveryTests(unittest.TestCase):
    def setUp(self):
        self.row, self.detail = sources()
        self.batch = [dict(deepcopy(self.row), match_id=i) for i in range(60, 0, -1)]

    def select(self, second=720, kills=2, assets=36):
        return discovery.select(self.batch, DAY, second, kills, assets)

    def confirm(self, times=(720, 900, 1350), assets=36):
        return discovery.confirm(discovery.to_info(self.row), self.detail, list(times), assets)

    def test_first_eligible_and_inclusive_cutoffs(self):
        self.batch[0]["winning_team"] = "Team0"
        summary, info = self.select()
        self.assertEqual(summary["eligible"], 59)
        self.assertEqual(info["match_id"], 59)
        for conditions in (dict(kills=3), dict(assets=37), dict(second=599, assets=None)):
            with self.subTest(conditions=conditions):
                self.assertIsNone(self.select(**conditions)[1])
        self.assertEqual(self.select(second=600, assets=None)[1]["match_id"], 59)
        with self.assertRaises(ValueError):
            self.select(second=600, assets=36)

    def test_reject_wrong_cohort_even_after_first_candidate(self):
        with self.assertRaises(ValueError):
            discovery.select(self.batch[:-1], DAY, 720, 2, None)
        with self.assertRaises(ValueError):
            discovery.select(self.batch + [self.row], DAY, 720, 2, None)
        for field, value in (("match_id", 2), ("match_id", 3), ("match_id", True), ("game_mode", "Other"),
                             ("match_mode", "Unranked"), ("duration_s", 1199),
                             ("start_time", "2026-01-02 00:00:00")):
            with self.subTest(field=field):
                self.batch[-1] = dict(self.row, match_id=1)
                self.batch[-1][field] = value
                with self.assertRaises(ValueError):
                    self.select()

    def test_twenty_minutes_and_missing_optional_assets(self):
        row = self.batch[0]
        row["duration_s"] = 1200
        for player in row["players"]:
            for key in ("time_stamp_s", "kills", "deaths", "net_worth"):
                player["stats_" + key].pop()
        self.assertEqual(self.select()[1]["match_id"], 60)
        row["players"][0]["stats_net_worth"][3] = None
        self.assertEqual(self.select()[1]["match_id"], 59)
        self.assertEqual(self.select(assets=None)[1]["match_id"], 60)

    def test_bad_parallel_arrays_and_self_kill(self):
        self.batch[0]["players"][0]["stats_kills"].pop()
        self.batch[1]["players"][0]["death_details_killer_player_slot"][0] = 1
        summary, info = self.select()
        self.assertEqual((summary["unresolved"], info["match_id"]), (2, 58))
        self.batch[0]["players"][0]["stats_net_worth"].pop()
        summary, info = self.select(assets=37)
        self.assertIsNone(info)
        self.assertEqual((summary["unresolved"], summary["excluded_by_assets"]), (1, 59))

    def test_missing_projection_is_not_a_negative_result(self):
        for field in ("stats_kills", "kills", "stats_net_worth", "death_details_game_time_s"):
            with self.subTest(field=field):
                row = deepcopy(self.row)
                for p in row["players"]:
                    del p[field]
                batch = [dict(row, match_id=i) for i in range(60, 0, -1)]
                with self.assertRaises(ValueError):
                    discovery.select(batch, DAY, 720, 2, 36)

    def test_identity_by_slot_and_match_header(self):
        self.detail["players"].reverse()
        result = self.confirm()
        self.assertEqual((result["status"], result["match_id"], result["winner"]),
                         ("confirmed", 12, "team1"))
        first, later, end = result["through_inclusive"]
        self.assertEqual(first["kills"]["winner_minus_other"], -2)
        self.assertEqual(later["kills"]["winner_minus_other"], -3)
        self.assertEqual(end["net_worth"]["winner_minus_other"], -36)
        with self.assertRaises(ValueError):
            discovery.confirm(discovery.to_info(self.row), dict(self.detail, match_id=13), [720], None)
        for field, value in (("start_time", self.detail["start_time"] + 1),
                             ("duration_s", 1351), ("winning_team", 0)):
            with self.subTest(field=field):
                other = deepcopy(self.detail)
                other[field] = value
                if field == "duration_s":
                    for player in other["players"]:
                        player["stats"][-1]["time_stamp_s"] = value
                self.assertEqual(discovery.confirm(discovery.to_info(self.row), other, [720], None)["status"],
                                 "sources_disagree")
        # Swap two uninvolved players with identical scores, keeping the roster balanced.
        for player in self.detail["players"]:
            if player["player_slot"] in (6, 12):
                player["team"] = 1 - player["team"]
        self.assertEqual(self.confirm(assets=None)["status"], "sources_disagree")

    def test_initial_kills_must_agree_even_if_both_qualify(self):
        self.detail["players"][2]["death_details"][0]["game_time_s"] = 720
        self.detail["players"][2]["stats"][3]["deaths"] = 1
        self.detail["players"][6]["stats"][3]["kills"] = 3
        self.assertEqual(self.confirm()["status"], "sources_disagree")

    def test_equal_team_totals_cannot_hide_different_evidence(self):
        self.detail["players"][0]["death_details"][0]["game_time_s"] = 601
        self.assertEqual(self.confirm()["status"], "sources_disagree")
        self.detail["players"][0]["death_details"][0]["game_time_s"] = 600
        self.detail["players"][0]["stats"][3]["net_worth"] += 1
        self.detail["players"][1]["stats"][3]["net_worth"] -= 1
        self.assertEqual(self.confirm()["status"], "sources_disagree")

    def test_initial_assets_only_required_when_specified(self):
        self.detail["players"][0]["stats"][3]["net_worth"] += 1
        self.assertEqual(self.confirm()["status"], "sources_disagree")
        result = self.confirm(assets=None)
        self.assertEqual(result["status"], "confirmed")
        first, later, _ = result["through_inclusive"]
        self.assertNotIn("net_worth", first)
        self.assertIn("kills", first)
        self.assertIn("net_worth", later)

    def test_missing_or_unsupported_required_fields_are_not_disagreements(self):
        for key, field in (("kills", "score_status"), ("net_worth", "asset_status")):
            with self.subTest(key=key):
                self.row, self.detail = sources()
                del self.detail["players"][2]["stats"][3][key]
                result = self.confirm()
                self.assertEqual(result["status"], "detail_unavailable")
                self.assertEqual(result[field], "missing")
                if key == "net_worth":
                    self.assertEqual(self.confirm(assets=None)["status"], "confirmed")
        self.row, self.detail = sources()
        self.detail["players"][0]["death_details"][0]["killer_player_slot"] = 1
        result = self.confirm()
        self.assertEqual(result["status"], "detail_unavailable")
        self.assertEqual(result["score_status"], "unsupported")

    def test_missing_start_time_has_its_own_reason(self):
        del self.detail["start_time"]
        result = self.confirm()
        self.assertEqual(result["status"], "detail_unavailable")
        self.assertEqual(result["error"], "invalid_start_time")

    def test_first_and_follow_up_times_after_end(self):
        past_end = self.detail["duration_s"] + 1
        self.assertEqual(self.confirm((past_end,)), {"status": "detail_unavailable", "error": "after_end"})
        result = self.confirm((720, past_end))
        self.assertEqual(result["status"], "confirmed")
        self.assertEqual(result["through_inclusive"][1]["status"], "after_end")

    def test_later_disagreement_is_local_to_metric_and_time(self):
        self.detail["players"][0]["stats"][4]["net_worth"] += 1
        self.row["players"][6]["stats_kills"][5] += 1
        result = self.confirm((720, 900, 1200))
        self.assertEqual(result["status"], "confirmed")
        first, second, third = result["through_inclusive"]
        self.assertIn("net_worth", first)
        self.assertIn("kills", second)
        self.assertNotIn("net_worth", second)
        self.assertIn("net_worth", third)
        self.assertNotIn("kills", third)

    def test_end_assets_require_both_samples_and_individual_totals(self):
        for source in ("bulk", "detail"):
            with self.subTest(source=source):
                self.row, self.detail = sources()
                if source == "bulk":
                    self.row["players"][0]["stats_net_worth"][-1] += 1
                else:
                    self.detail["players"][0]["net_worth"] += 1
                    self.detail["players"][1]["net_worth"] -= 1
                result = self.confirm()
                self.assertEqual(result["status"], "confirmed")
                end = result["through_inclusive"][-1]
                self.assertIn("kills", end)
                self.assertNotIn("net_worth", end)


class RequestTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.topic = Path(tmp.name)
        row, detail = sources()
        self.day = json.dumps([dict(row, match_id=i) for i in range(60, 0, -1)]).encode()
        self.detail = json.dumps({"match_info": dict(detail, match_id=60)}).encode()
        self.args = [self.topic, DAY, [720], 2, None]
        self.url = discovery.day_path(DAY)

    def test_one_call_and_reuse_in_either_direction(self):
        with patch.object(discovery.matches.api, "get_json", side_effect=[self.day, self.detail]) as get:
            miss = discovery.search(*self.args, False)
            self.assertEqual((miss["status"], miss["requests"]), ("sample_unavailable", 0))
            result = discovery.search(*self.args, True)
            self.assertEqual((result["status"], result["requests"]), ("confirmed", 2))
            self.assertNotIn("players", json.dumps(result))
            self.assertIn("min_unix_timestamp=1767225600&max_unix_timestamp=1767311999", self.url)
            self.assertEqual(get.call_args_list[0].args, (self.url, discovery.LIMIT))
            self.assertEqual(get.call_args_list[1].args,
                             (discovery.matches.detail_path(60), discovery.matches.DETAIL_LIMIT))
            folder = self.topic / "match-state-v1-60"
            self.assertEqual(discovery.matches.state(folder, 60, [900], True)["source"], "cache")
            self.assertEqual(discovery.search(self.topic, DAY, [900], 3, None, False)["requests"], 0)
            self.assertEqual(discovery.search(self.topic, DAY, [720], 9, None, True)["status"], "none_in_sample")
            self.assertEqual(get.call_count, 2)

    def test_partial_response_throttle_and_resume(self):
        short = json.dumps(json.loads(self.day)[:-1]).encode()
        with patch.object(discovery.matches.api, "get_json", side_effect=[
                short, self.day, discovery.matches.api.Failure("http_429"), self.detail]) as get:
            self.assertEqual(discovery.search(*self.args, True)["status"], "sample_unavailable")
            self.assertFalse(list(self.topic.rglob("*.snapshot")))
            result = discovery.search(*self.args, True)
            self.assertEqual(result["detail"]["error"], "http_429")
            self.assertEqual(result["status"], "detail_unavailable")
            self.assertEqual(get.call_count, 3)
            self.assertEqual(discovery.search(*self.args, False)["requests"], 0)
            self.assertEqual(discovery.search(*self.args, True)["requests"], 1)

    def test_readonly_bad_digest_and_expiry(self):
        with patch.object(discovery.matches.api, "get_json", side_effect=[self.day, self.detail]):
            result = discovery.search(*self.args, True)
        with patch.object(discovery.matches.time, "time", return_value=result["fetched_at"] + 86400):
            self.assertEqual(discovery.search(*self.args, False)["expired_snapshots"], 1)
        file, = self.topic.glob(f"match-discovery-v1-{DAY}/*.snapshot")
        file.write_bytes(file.read_bytes()[:-1])
        self.assertEqual(discovery.search(*self.args, False)["invalid_snapshots"], 1)
        with (patch.object(Path, "open", side_effect=PermissionError),
              patch.object(discovery.matches.api, "get_json") as get):
            with self.assertRaises(PermissionError):
                discovery.search(*self.args, True)
            get.assert_not_called()

    def test_bad_query_never_fetches(self):
        for opts in (["10:00", "--assets-behind", "1"], ["12:00", "--assets-behind", "0"], ["end"], ["20:00"]):
            argv = ["match_discovery.py", str(self.topic), str(DAY), "--kills-behind", "1", "--fetch", "--at", *opts]
            with self.subTest(opts=opts), patch.object(sys, "argv", argv), patch.object(sys, "stderr", StringIO()), \
                    patch.object(discovery.matches.api, "get_json") as get, self.assertRaises(SystemExit) as err:
                discovery.main()
            self.assertEqual(err.exception.code, 2)
            get.assert_not_called()
