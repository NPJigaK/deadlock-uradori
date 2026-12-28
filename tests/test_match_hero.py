# SPDX-License-Identifier: PolyForm-Strict-1.0.0
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_match_state import record
from match_hero import report
from match_state import roster


class HeroTests(unittest.TestCase):
    def setUp(self):
        self.info = record()["match_info"]
        self.players = self.info["players"]
        for player in self.players:
            player.update(hero_id=100 + player["player_slot"], account_id=987654321, name="private")
        self.target = self.players[6]
        self.rows = self.target["stats"]

    def query(self, hero=107, names=None):
        return report(self.info, 12, hero, names or {})

    def test_roster_and_identity(self):
        self.assertEqual(roster(self.info, 12)[7], 1)
        with self.assertRaises(ValueError):
            self.players[1]["player_slot"] = 1
            self.query()
        self.players[1]["player_slot"] = 2
        with self.assertRaises(ValueError):
            report(self.info, 13, 107, {})
        self.assertEqual(self.query(999)["status"], "not_found")
        self.players[1]["hero_id"] = 107
        self.assertEqual(self.query()["status"], "ambiguous")
        for invalid in (None, True, 0, -1, 0xffffffff, 2**63, [], "107"):
            self.players[1]["hero_id"] = invalid
            self.assertEqual(self.query(999)["status"], "unknown")
            result = self.query()
            self.assertEqual(result["status"], "ok")
            self.assertIsNone(result["events"][1]["opponent"])
        self.players[1]["hero_id"] = 101
        self.assertTrue(all(e["opponent"] is None for e in self.query()["events"][:2]))
        self.assertEqual(self.query(999)["status"], "unknown")

    def test_missing_id_before_target_and_bool_is_not_one(self):
        self.target["hero_id"] = 1
        del self.players[0]["hero_id"]
        self.players[1]["hero_id"] = True
        result = self.query(1)
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["team"], "team1")
        self.assertTrue(all(e["opponent"] is None for e in result["events"][:2]))
        for invalid in (True, 0, 0xffffffff):
            with self.assertRaises(ValueError):
                self.query(invalid)

    def test_shuffled_slots_same_second_and_boundaries(self):
        self.players.reverse()
        self.rows.reverse()
        result = self.query(names={107: "Silver", 102: "Haze"})
        self.assertEqual(result["hero"], {"id": 107, "name": "Silver"})
        self.assertEqual(result["team"], "team1")
        self.assertEqual(result["winner"], "team1")
        self.assertCountEqual(result["events"], [
            {"time": "10:00", "kind": "kill", "opponent": {"id": 101}},
            {"time": "10:00", "kind": "kill", "opponent": {"id": 102, "name": "Haze"}},
            {"time": "15:00", "kind": "kill", "opponent": {"id": 103}},
        ])
        self.assertEqual([row["kills"]["log"] for row in result["intervals"]], [0, 0, 2, 1, 0, 0])
        self.assertEqual(result["samples"][4]["kills"], {"sample": 3, "log": 3, "check": "agrees"})
        for private in ("slot", "private", "987654321", "account_id"):
            self.assertNotIn(private, json.dumps(result))

    def test_early_zero_and_final_death(self):
        self.target["death_details"] = [
            {"game_time_s": 0, "killer_player_slot": 0},
            {"game_time_s": 600, "killer_player_slot": 1},
            {"game_time_s": 1350, "killer_player_slot": 3},
        ]
        result = self.query()
        self.assertEqual(result["events"][0], {"kind": "uncredited_death", "time": "0:00", "opponent": None})
        self.assertCountEqual([e["kind"] for e in result["events"] if e["time"] == "10:00"],
                              ["kill", "kill", "death"])
        self.assertEqual(result["samples"][0]["deaths"]["log"], 1)
        self.assertEqual(result["samples"][-1]["deaths"]["log"], 3)
        self.assertEqual(result["intervals"][-1]["deaths"]["log"], 1)
        self.assertEqual(result["samples"][-1]["deaths"]["check"], "conflict")

    def test_counts_and_deltas_are_independent(self):
        self.rows[0]["kills"] = 1
        self.rows[1]["kills"] = 1
        self.rows[2]["deaths"] = 1
        self.rows[-1]["net_worth"] = 90
        result = self.query()
        first, second = result["intervals"][:2]
        self.assertEqual(first["kills"]["check"], "only_delta_agrees")
        self.assertEqual(first["deaths"]["check"], "agrees")
        self.assertEqual(second["deaths"]["check"], "conflict")
        self.assertEqual(second["kills"]["check"], "invalid")
        self.assertEqual(result["intervals"][-1]["net_worth"], -17)
        self.assertEqual(result["totals"]["checks"]["net_worth"], "conflict")

    def test_missing_sample_never_bridged_or_replaced(self):
        del self.rows[1]
        self.rows.pop()
        result = self.query()
        self.assertEqual(result["sample_status"], "missing")
        self.assertIsNone(result["samples"][-1]["net_worth"])
        self.assertEqual(result["totals"]["net_worth"], 107)
        self.assertEqual(result["totals"]["checks"]["net_worth"], "missing")
        for row in result["intervals"][:2]:
            self.assertIsNone(row["net_worth"])
            self.assertEqual(row["kills"]["check"], "missing")
            self.assertIsNone(row["kills"]["sample"])

    def test_totals_check_logs_independently_of_end_sample(self):
        self.rows.pop()
        self.target["kills"] = 4
        self.target["deaths"] = 1
        totals = self.query()["totals"]
        self.assertEqual(totals["checks"], {"net_worth": "missing", "kills": "missing", "deaths": "missing"})
        self.assertEqual(totals["log_checks"], {"kills": "conflict", "deaths": "conflict"})
        self.target["kills"] = 3
        self.target["deaths"] = 0
        self.assertEqual(self.query()["totals"]["log_checks"], {"kills": "agrees", "deaths": "agrees"})
        del self.players[0]["death_details"]
        self.target["death_details"] = [None]
        self.assertEqual(self.query()["totals"]["log_checks"], {"kills": "missing", "deaths": "invalid"})

    def test_partial_logs_keep_observed_events_and_unrelated_metrics(self):
        del self.players[0]["death_details"]
        self.players[8]["stats"] = None
        result = self.query()
        self.assertEqual(result["log_status"], {"kills": "missing", "deaths": "complete"})
        last = result["samples"][-1]
        self.assertEqual(last["kills"], {"sample": 3, "log": 2, "check": "missing"})
        self.assertEqual(last["deaths"]["check"], "agrees")
        self.assertEqual(last["net_worth"], 107)
        del self.target["death_details"]
        self.assertEqual(self.query()["log_status"]["deaths"], "missing")

    def test_late_unknown_credit_does_not_invalidate_earlier_kills(self):
        self.players[3]["death_details"] = [{"game_time_s": 1320}]
        result = self.query()
        self.assertEqual(result["intervals"][2]["kills"], {"sample": 2, "log": 2, "check": "agrees"})
        self.assertEqual(result["samples"][-2]["kills"]["check"], "agrees")
        self.assertEqual(result["samples"][-1]["kills"]["check"], "invalid")
        self.assertEqual(result["intervals"][-1]["kills"]["check"], "invalid")
        self.assertEqual(result["log_status"], {"kills": "invalid", "deaths": "complete"})
        self.assertEqual(result["totals"]["log_checks"], {"kills": "invalid", "deaths": "agrees"})
        self.assertEqual(result["totals"]["checks"]["kills"], "agrees")

    def test_unknown_credit_at_boundaries_and_between_gaps(self):
        self.players[3]["death_details"] = [
            {"game_time_s": 540, "killer_player_slot": 4},  # self-death
            {"game_time_s": 900, "killer_player_slot": True},
        ]
        result = self.query()
        self.assertEqual([s["kills"]["check"] for s in result["samples"]],
                         ["agrees", "agrees"] + ["invalid"] * 5)
        self.assertEqual([s["kills"]["check"] for s in result["intervals"]],
                         ["agrees", "invalid", "only_delta_agrees", "invalid",
                          "only_delta_agrees", "only_delta_agrees"])
        self.rows[3]["kills"] = 1
        self.assertEqual(self.query()["intervals"][2]["kills"]["check"], "conflict")
        self.rows[3]["kills"] = None
        self.assertEqual(self.query()["intervals"][2]["kills"]["check"], "missing")
        self.rows[3]["kills"] = True
        self.assertEqual(self.query()["intervals"][2]["kills"]["check"], "invalid")

    def test_unknown_credit_does_not_clear_unbounded_log_gaps(self):
        self.players[3]["death_details"] = [{"game_time_s": 540}]
        for rows, status in ((None, "missing"), ([{}], "invalid")):
            self.players[4]["death_details"] = rows
            intervals = self.query()["intervals"]
            self.assertEqual(intervals[0]["kills"]["check"], status)
            self.assertEqual(intervals[1]["kills"]["check"], "invalid")
            self.assertEqual(intervals[2]["kills"]["check"], status)

    def test_unknown_credit_at_zero_and_end(self):
        self.players[3]["death_details"] = [{"game_time_s": 0}, {"game_time_s": 1350}]
        result = self.query()
        self.assertEqual(result["samples"][0]["kills"]["check"], "invalid")
        self.assertEqual([s["kills"]["check"] for s in result["intervals"]],
                         ["only_delta_agrees"] * 5 + ["invalid"])
        self.assertTrue(all(s["deaths"]["check"] == "agrees" for s in result["intervals"]))

    def test_bad_attribution_and_duplicate_times(self):
        row = self.players[0]["death_details"][0]
        for invalid in (True, 1.0, 2, 1, 13, -1, None):
            with patch.dict(row, killer_player_slot=invalid):
                result = self.query()
                self.assertEqual(result["log_status"]["kills"], "invalid")
                self.assertEqual(result["samples"][-1]["kills"]["log"], 2)
                self.assertEqual(result["samples"][-1]["deaths"]["check"], "agrees")
        self.players[0]["death_details"].append(row)
        result = self.query()
        self.assertEqual(result["log_status"]["kills"], "invalid")
        self.assertEqual(result["samples"][-1]["kills"]["log"], 2)

    def test_self_death_has_no_opponent(self):
        self.target["death_details"] = [{"game_time_s": 1, "killer_player_slot": 7}]
        result = self.query(names={107: "Silver"})
        self.assertEqual(result["events"][0], {"time": "0:01", "kind": "self_death", "opponent": None})
        self.assertEqual(result["samples"][0]["deaths"]["log"], 1)
        self.assertEqual(result["samples"][0]["kills"]["log"], 0)

    def test_bad_times_and_unresolved_credit_preserve_valid_deaths(self):
        self.target["death_details"] = [
            {"game_time_s": 12, "killer_player_slot": 8},
            {"game_time_s": 1351, "killer_player_slot": 2},
            {"game_time_s": True, "killer_player_slot": 2},
            {"game_time_s": 40, "killer_player_slot": 2},
        ]
        result = self.query()
        self.assertEqual(result["log_status"], {"deaths": "invalid", "kills": "complete"})
        self.assertEqual(result["events"][:2], [
            {"time": "0:12", "kind": "unknown_death", "opponent": None},
            {"time": "0:40", "kind": "death", "opponent": {"id": 102}},
        ])
        self.assertEqual(result["samples"][0]["deaths"]["log"], 2)
        self.assertEqual(result["samples"][0]["kills"]["check"], "agrees")

    def test_malformed_values_do_not_leak_or_replace_valid_data(self):
        self.rows.append(dict(self.rows[0]))
        self.rows.append({"time_stamp_s": 999, "net_worth": 333})
        self.rows[2]["net_worth"] = True
        self.rows[2]["kills"] = 2**63
        self.rows[2]["deaths"] = None
        self.target["net_worth"] = "private"
        result = self.query()
        self.assertEqual(result["sample_status"], "invalid")
        self.assertEqual(result["samples"][0]["kills"]["check"], "invalid")
        row = result["samples"][2]
        self.assertIsNone(row["net_worth"])
        self.assertEqual(row["net_worth_status"], "invalid")
        self.assertEqual(row["kills"]["check"], "invalid")
        self.assertEqual(row["deaths"]["check"], "missing")
        self.assertEqual(result["totals"]["checks"]["net_worth"], "invalid")
        self.assertNotIn("private", json.dumps(result))
        self.assertEqual(result["samples"][3]["kills"]["check"], "agrees")


if __name__ == "__main__":
    unittest.main()
