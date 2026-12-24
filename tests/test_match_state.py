# SPDX-License-Identifier: PolyForm-Strict-1.0.0
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/deadlock-uradori/scripts"))
import matches
from match_state import clock_arg, report


def record():
    players = []
    for s in range(1, 13):
        death_time = {1: 600, 2: 600, 3: 900, 8: 148}.get(s)
        deaths = [] if not death_time else [
            {"game_time_s": death_time, "killer_player_slot": 0 if s == 8 else 7}]
        stats = []
        for t in (180, 360, 540, 720, 900, 1200, 1350):
            kills = (2 * (t >= 600) + (t >= 900)) if s == 7 else 0
            stats.append(dict(time_stamp_s=t, kills=kills,
                              deaths=int(bool(death_time and death_time <= t)), net_worth=100+s))
        players.append(dict(player_slot=s, team=int(s > 6), kills=stats[-1]["kills"],
                            deaths=len(deaths), death_details=deaths, stats=stats, net_worth=100+s))
    return dict(match_info=dict(match_id=12, winning_team=1, duration_s=1350, not_scored=False,
                                match_mode=4, game_mode=1, match_outcome=0, players=players))


class StateTests(unittest.TestCase):
    def setUp(self):
        self.raw = record()
        self.ps = self.raw["match_info"]["players"]

    def query(self, *times):
        return report(self.raw, 12, times)["through_inclusive"]

    def test_clock(self):
        self.assertEqual(clock_arg("10:00"), 600)
        for invalid in ("1:60", "-1:12", "11:3", "600", "NaN", "1:02.9", "９:02"):
            with self.assertRaises(ValueError):
                clock_arg(invalid)

    def test_inclusive_and_between(self):
        self.ps.reverse()
        early, before, at, exact, last, beyond = self.query(1, 599, 600, 900, "end", 1351)
        self.assertEqual(early["score_status"], "before_first_sample")
        self.assertEqual(before["kills"]["team1"], 0)
        self.assertEqual(at["kills"]["team1"], 2)
        self.assertEqual(at["score_status"], "log_between_samples")
        self.assertNotIn("net_worth", at)
        self.assertEqual(exact["kills"]["winner_minus_other"], 3)
        self.assertEqual(exact["net_worth"]["winner_minus_other"], 36)
        self.assertEqual(last["kills"]["team1"], 3)
        self.assertEqual(beyond["status"], "after_end")
        self.assertEqual(report(self.raw, 12, [900])["deaths_without_credit"], ["2:28"])

    def test_later_disagreement_is_local(self):
        self.ps[6]["stats"][5]["kills"] += 1
        ok, conflict = self.query(900, 1200)
        self.assertEqual(ok["kills"]["team1"], 3)
        self.assertNotIn("kills", conflict)
        self.assertEqual(conflict["score_status"], "conflict")
        self.assertEqual(conflict["asset_status"], "sample")

    def test_do_not_bridge_missing_sample(self):
        for p in self.ps:
            del p["stats"][2]
        for row in self.query(540, 600):
            self.assertEqual(row["score_status"], "missing")
            self.assertNotIn("kills", row)
        self.assertEqual(self.query(540)[0]["asset_status"], "missing")

    def test_missing_vs_totals_conflict(self):
        self.ps[2]["kills"] = None
        self.assertEqual(self.query(900)[0]["score_status"], "totals_missing")
        self.ps[2]["kills"] = 2
        self.assertEqual(self.query(900)[0]["score_status"], "totals_conflict")

    def test_no_unsafe_numbers(self):
        for invalid in (True, -1, 2**63, 10**4299):
            self.ps[0]["stats"][4]["net_worth"] = invalid
            self.assertNotIn("net_worth", self.query(900)[0])

    def test_end_assets_need_individual_agreement(self):
        self.ps[0]["net_worth"] += 1
        self.ps[1]["net_worth"] -= 1
        end = self.query("end")[0]
        self.assertEqual(end["asset_status"], "conflict")
        self.assertNotIn("net_worth", end)
        self.assertIn("kills", end)

    def test_bad_match_and_bad_events(self):
        for field, value in [("match_id", 11), ("not_scored", True), ("match_mode", False),
                             ("match_outcome", False), ("winning_team", True)]:
            with patch.dict(self.raw["match_info"], {field: value}), self.assertRaises(ValueError):
                self.query(900)
        event = self.ps[0]["death_details"][0]
        for slot in (True, 1.0, 2, 13):
            with patch.dict(event, killer_player_slot=slot), self.assertRaises(ValueError):
                self.query(900)
        self.ps[0]["death_details"].append(event)
        with self.assertRaises(ValueError):
            self.query(900)

    def test_self_kill_preserves_only_checked_assets(self):
        event = self.ps[0]["death_details"][0]
        event["killer_player_slot"] = 1
        self.ps[0]["net_worth"] += 1
        result = report(self.raw, 12, [540, 600, 900, "end"])
        self.assertEqual(result["deaths_without_credit"], ["2:28"])
        before, between, later, end = result["through_inclusive"]
        for point in result["through_inclusive"]:
            self.assertNotIn("kills", point)
            self.assertEqual(point["score_status"], "unsupported")
            self.assertEqual(set(point["kd_checks"].values()), {"unsupported"})
        for point in (before, later):
            self.assertEqual(point["net_worth"]["winner_minus_other"], 36)
        self.assertNotIn("net_worth", between)
        self.assertNotIn("net_worth", end)
        self.assertEqual(end["asset_status"], "conflict")
        self.ps[0]["death_details"].append(event)
        with self.assertRaises(ValueError):
            self.query(900)

    def test_cache_across_times_and_expiry(self):
        with TemporaryDirectory() as d, patch.object(matches.api, "get_json", return_value=json.dumps(self.raw).encode()) as get:
            folder = Path(d)
            self.assertEqual(matches.state(folder, 12, [600], False)["error"], "offline_miss")
            first = matches.state(folder, 12, [600], True)
            other = matches.state(folder, 12, [900], True)
            self.assertEqual((first["requests"], other["requests"]), (1, 0))
            self.assertEqual(first["snapshot"], other["snapshot"])
            self.assertEqual(other["through_inclusive"][0]["kills"]["team1"], 3)
            get.assert_called_once_with("/v1/matches/12/metadata?disable_steam=true", matches.DETAIL_LIMIT)
            self.assertEqual(matches.state(folder, 13, [900], False)["error"], "offline_miss")
            with patch.object(matches.time, "time", return_value=first["fetched_at"]+86400):
                self.assertEqual(matches.state(folder, 12, [600], False)["expired_snapshots"], 1)
            p = next(folder.glob("*.snapshot"))
            p.write_bytes(p.read_bytes()[:-3])
            self.assertEqual(matches.state(folder, 12, [600], False)["invalid_snapshots"], 1)

    def test_no_failed_or_misdirected_save(self):
        with TemporaryDirectory() as d:
            folder = Path(d)
            with patch.object(matches.api, "get_json", side_effect=matches.api.Failure("http_429")) as get:
                self.assertEqual(matches.state(folder, 12, [600], True)["error"], "http_429")
                self.assertEqual(get.call_count, 1)
            with patch.object(matches.api, "get_json", return_value=json.dumps(self.raw).encode()):
                self.assertEqual(matches.state(folder, 99, [600], True)["error"], "invalid_or_unsupported_match")
            self.assertFalse(list(folder.glob("*.snapshot")))

    def test_cli_repeated_at(self):
        with TemporaryDirectory() as d, patch.object(matches.api, "get_json", return_value=json.dumps(self.raw).encode()):
            args = ["matches.py",d,"12","--at","10:00","--at","15:00","end","--fetch"]
            with patch.object(sys, "argv", args), redirect_stdout(StringIO()) as stdout:
                self.assertEqual(matches.main(), 0)
            self.assertEqual(len(json.loads(stdout.getvalue())["through_inclusive"]), 3)
