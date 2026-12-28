# SPDX-License-Identifier: PolyForm-Strict-1.0.0
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_match_state import record
from match_hero import add_items, compare, item_window, report, swings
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

    def test_window_uses_adjacent_samples_and_inclusive_end(self):
        self.target["death_details"] = [{"game_time_s": t, "killer_player_slot": 1}
                                       for t in (540, 720, 721, 1350)]
        result = report(self.info, 12, 107, {}, window=(540, 720))
        self.assertEqual(result["interval"], self.query()["intervals"][2])
        self.assertEqual(result["log_status"], {"kills": "complete", "deaths": "complete"})
        self.assertEqual([e["time"] for e in result["events"]], ["10:00", "10:00", "12:00"])
        self.assertEqual([e.get("order") for e in result["events"]], ["unknown", "unknown", None])
        self.assertEqual(result["events"][-1]["kind"], "death")
        self.assertFalse({"samples", "totals", "intervals", "sample_status"} & result.keys())
        self.assertNotIn("order", self.query()["events"][1])
        final = report(self.info, 12, 107, {}, window=(1200, "end"))
        self.assertEqual(final["interval"], self.query()["intervals"][-1])
        self.assertEqual([e["time"] for e in final["events"]], ["22:30"])
        for pair in ((540, 900), (720, 540), (360, "end"), (0, 180)):
            self.assertEqual(report(self.info, 12, 107, {}, window=pair), compare(self.info, 12, *pair))
        self.assertEqual(report(self.info, 12, 999, {}, window=(540, 900))["status"], "not_found")

    def test_window_retains_conflicting_final_totals(self):
        self.target["net_worth"] += 1
        self.target["kills"] += 1
        result = report(self.info, 12, 107, {}, window=(1200, "end"))
        self.assertEqual(result["totals"], self.query()["totals"])
        self.assertEqual(result["end_sample"], self.query()["samples"][-1])
        self.assertEqual(result["totals"]["checks"]["net_worth"], "conflict")
        self.assertEqual(result["totals"]["log_checks"]["kills"], "conflict")

    def test_window_missing_samples_and_credit_gaps(self):
        self.rows.pop(3)
        del self.target["death_details"]
        self.players[3]["death_details"] = [{"game_time_s": 540}, {"game_time_s": 900}]
        result = report(self.info, 12, 107, {}, window=(540, 720))
        self.assertEqual(result["log_status"], {"kills": "complete", "deaths": "missing"})
        self.assertEqual(result["interval"]["kills"], {"sample": None, "log": 2, "check": "missing"})
        self.assertIsNone(result["interval"]["net_worth"])
        result = report(self.info, 12, 107, {}, window=(720, 900))
        self.assertEqual(result["log_status"]["kills"], "invalid")
        self.assertEqual(result["interval"]["kills"]["check"], "invalid")

    def test_items_merge_with_combat_without_guessing_order(self):
        self.players.reverse()
        self.target["items"] = [
            {"item_id": i, "game_time_s": t, "account_id": 987654321, "name": "private"}
            for i, t in ((1, 720), (1, 540), (2, 600), (1, 600), (3, 599), (3, 599), (4, 599), (2, 721))
        ]
        catalog = [dict(id=1, type="upgrade", name="Old", in_shop=False, disabled=True),
                   dict(id=2, type="upgrade", name="Old"), dict(id=3, type="ability", name="Skill"),
                   dict(id=4, type="weapon", name="Gun")]
        result = report(self.info, 12, 107, {}, window=(540, 720))
        add_items(result, item_window(result, self.info), catalog)
        self.assertEqual(result["items_status"], "complete")
        events = result["events"]
        self.assertEqual([e["time"] for e in events], ["10:00"] * 4 + ["12:00"])
        self.assertTrue(all(e["order"] == "unknown" for e in events[:4]))
        self.assertCountEqual([e["item"] for e in events[:4] if e["kind"] == "item"],
                              [{"id": 1, "name": "Old"}, {"id": 2, "name": "Old"}])
        self.assertEqual(events[-1], {"kind": "item", "item": {"id": 1, "name": "Old"}, "time": "12:00"})
        for field in ("private", "account_id", "987654321", "player_slot"):
            self.assertNotIn(field, json.dumps(result))

    def test_invalid_item_identifiers_are_never_echoed(self):
        for invalid in (True, 0, -1, 0xffffffff, 76561198000000001):
            self.target["items"] = [dict(game_time_s=601, item_id=invalid)]
            result = report(self.info, 12, 107, {}, window=(540, 720))
            add_items(result, item_window(result, self.info), None)
            self.assertEqual([e["kind"] for e in result["events"]], ["kill", "kill"])
            self.assertNotEqual(result["items_status"], "complete")

    def test_items_keep_known_rows_and_mark_uncertainty(self):
        row = {"game_time_s": 610, "item_id": 1}
        self.target["items"] = [row, dict(row), dict(row, item_id=2), dict(row, item_id=3),
                                dict(row, item_id=4), dict(row, item_id=True), {"game_time_s": 610}]
        catalog = [dict(id=i, type="upgrade", name="Item") for i in (1, 2, 2)]
        catalog.append(dict(id=4, type="upgrade", name=""))
        result = report(self.info, 12, 107, {}, window=(540, 720))
        add_items(result, item_window(result, self.info), catalog)
        self.assertEqual(result["items_status"], "partial")
        items = [e for e in result["events"] if e["time"] == "10:10"]
        self.assertCountEqual([(e["kind"], e["item"]) for e in items],
                              [("item", {"id": 1, "name": "Item"}),
                               *[("unclassified", {"id": i}) for i in (2, 3, 4)]])
        self.assertTrue(all(e["order"] == "unknown" for e in items))

    def test_items_missing_invalid_and_bad_times(self):
        catalog = [dict(id=1, type="upgrade", name="Item")]
        for rows, status in ((None, "missing"), ({}, "invalid"), ([], "complete")):
            self.target["items"] = rows
            result = report(self.info, 12, 107, {}, window=(540, 720))
            add_items(result, item_window(result, self.info), catalog)
            self.assertEqual(result["items_status"], status)
            self.assertEqual(len(result["events"]), 2)
        for t in (None, True, -1, 1351, "600", 600.0):
            self.target["items"] = [{"game_time_s": t, "item_id": 1}]
            result = report(self.info, 12, 107, {}, window=(540, 720))
            add_items(result, item_window(result, self.info), catalog)
            self.assertEqual(result["items_status"], "partial")
            self.assertEqual(len(result["events"]), 2)
        self.target["items"] = [{"game_time_s": 601, "item_id": 1}]
        for definitions, status in ((None, "missing"), ([], "invalid"), ([{"id": True}], "invalid")):
            result = report(self.info, 12, 107, {}, window=(540, 720))
            add_items(result, item_window(result, self.info), definitions)
            self.assertEqual(result["items_status"], status)
            self.assertEqual(result["events"][-1], {"kind": "unclassified", "item": {"id": 1}, "time": "10:01"})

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


class IntervalTests(unittest.TestCase):
    def setUp(self):
        self.info = record()["match_info"]
        self.players = self.info["players"]
        for p in self.players:
            p.update(hero_id=100+p["player_slot"], account_id=987654321, name="private")
            for r in p["stats"]:
                r.update(assists=0, neutral_kills=0, creep_kills=0, player_damage=0)
        self.target = self.players[6]

    def query(self, a=540, b=720):
        return compare(self.info, 12, a, b)

    def test_deltas_ties_order_and_privacy(self):
        self.target["stats"][3].update(net_worth=52, assists=3, player_damage=200)
        for p in self.players[:2]:
            p["stats"][2].update(neutral_kills=10, creep_kills=7)
            p["stats"][3].update(neutral_kills=30, creep_kills=14)
        result = self.query()
        self.players.reverse()
        self.target["stats"].reverse()
        self.assertEqual(self.query(), result)
        self.assertEqual(result["leaders"]["neutral_kills"], {"value": 20, "hero_ids": [101, 102]})
        self.assertEqual(result["leaders"]["creep_kills"]["value"], 7)
        self.assertEqual(result["leaders"]["assists"], {"value": 3, "hero_ids": [107]})
        self.assertEqual(result["rows"][6]["net_worth"], -55)
        self.assertEqual(result["rows"][6]["player_damage"], 200)
        for text in ("private", "987654321", "slot", "account_id", "death_details"):
            self.assertNotIn(text, json.dumps(result))

    def test_leader_overlap_and_count_disagreement(self):
        self.players[7]["stats"][3]["kills"] = 2
        kills = self.query()["leaders"]["kills"]
        self.assertEqual(kills["sample"], {"value": 2, "hero_ids": [107, 108]})
        self.assertEqual(kills["log"], {"value": 2, "hero_ids": [107]})
        self.target["stats"][3]["kills"] = 3
        kills = self.query()["leaders"]["kills"]
        self.assertEqual(kills["sample"], {"value": 3, "hero_ids": [107]})
        self.assertEqual(kills["log"], {"value": 2, "hero_ids": [107]})

    def test_gap_scope_and_full_tie(self):
        self.players[3]["death_details"] = [{"game_time_s": 900}]
        self.assertEqual(self.query()["leaders"]["kills"]["log"]["value"], 2)
        during = self.query(720, 900)["leaders"]["kills"]
        self.assertIsNone(during["log"])
        self.assertEqual(during["sample"], {"value": 1, "hero_ids": [107]})
        after = self.query(900, 1200)
        self.assertEqual(after["rows"][6]["kills"]["check"], "only_delta_agrees")
        self.assertEqual(after["leaders"]["kills"]["log"], {"value": 0, "hero_ids": list(range(101, 113))})

    def test_incomplete_fields_do_not_rank_partial_counts(self):
        del self.players[0]["death_details"]
        self.target["stats"][2]["assists"] = 1
        self.target["stats"][3].update(player_damage=True, creep_kills=17)
        self.assertEqual(self.query()["rows"][6]["kills"], {"sample": 2, "log": 1, "check": "missing"})
        result = self.query()["leaders"]
        for key in ("kills", "deaths"):
            self.assertIsNone(result[key]["log"])
        self.assertEqual(result["kills"]["sample"], {"value": 2, "hero_ids": [107]})
        for key in ("player_damage", "assists"):
            self.assertIsNone(result[key])
        self.assertEqual(result["creep_kills"], {"value": 17, "hero_ids": [107]})

    def test_missing_sample_keeps_complete_log_but_never_ranks_partial_logs(self):
        del self.target["stats"][3]["kills"]
        self.assertEqual(self.query()["leaders"]["kills"],
                         {"sample": None, "log": {"value": 2, "hero_ids": [107]}})
        self.players[0]["death_details"] = [{}]
        self.assertEqual(self.query()["leaders"]["kills"], {"sample": None, "log": None})

    def test_missing_and_duplicate_observations(self):
        for p in self.players:
            p["stats"].pop(3)
        self.assertEqual(self.query()["status"], "no_paired_samples")
        self.assertEqual(self.query(540, 900)["status"], "not_adjacent")
        self.target["stats"].append(dict(self.target["stats"][2]))
        partial = self.query(360, 540)
        self.assertEqual(partial["rows"][6]["kills"]["check"], "invalid")
        self.assertIsNone(partial["leaders"]["net_worth"])
        self.assertEqual(partial["rows"][0]["net_worth"], 0)

    def test_no_final_total_substitution(self):
        self.target["net_worth"] = 1000
        row = self.query(1200, "end")["rows"][6]
        self.assertEqual(row["net_worth"], 0)
        self.assertEqual((row["end_check"], row["end_sample"], row["final_total"]), ("conflict", 107, 1000))
        self.target["stats"].pop()
        result = self.query(1200, "end")
        self.assertIsNone(result["leaders"]["net_worth"])
        self.assertEqual(result["rows"][6]["end_check"], "missing")

    def test_reject_ambiguous_or_unusable_roster(self):
        for bad in (101, None, True, [], 0xffffffff):
            self.target["hero_id"] = bad
            self.assertEqual(self.query(), {"status": "ambiguous_roster"})


class SwingTests(unittest.TestCase):
    def setUp(self):
        self.info = record()["match_info"]
        self.players = self.info["players"]
        for player in self.players:
            player["hero_id"] = 100 + player["player_slot"]
            del player["death_details"]

    def test_lead_changes_through_tie_and_shared_maxima(self):
        for index, start, gain in ((0, 0, 72), (6, 1, 36), (6, 2, 18), (7, 2, 18),
                                   (0, 3, 72), (6, 4, 72)):
            player = self.players[index]
            for sample in player["stats"][start:]:
                sample["net_worth"] += gain
            player["net_worth"] += gain
        self.players.reverse()
        result = swings(self.info, 12)
        self.assertEqual((result["status"], result["winner"], result["end_check"]),
                         ("ok", "team1", "agrees"))
        points = result["points"]
        self.assertEqual([p["gap"] for p in points], [-36, 0, 36, -36, 36, 36, 36])
        self.assertEqual([p["change"] for p in points], [None, 36, 36, -72, 72, 0, 0])
        self.assertEqual([p["time"] for p in points if p.get("overtake")], ["9:00", "12:00", "15:00"])
        self.assertEqual([p["time"] for p in points if p.get("largest")], ["12:00", "15:00"])
        self.assertEqual((points[2]["gain"], points[2]["heroes"]), (18, [{"id": 107}, {"id": 108}]))
        self.assertEqual((points[3]["gaining_team"], points[3]["heroes"]), ("team0", [{"id": 101}]))
        for point in (points[0], points[-1]):
            self.assertFalse({"gaining_team", "gain", "heroes"} & point.keys())

    def test_missing_or_duplicate_sample_breaks_both_intervals(self):
        samples = self.players[0]["stats"]
        for sample in samples[2:]:
            sample["net_worth"] += 40
        self.players[0]["net_worth"] += 40
        samples.append(dict(samples[1]))
        samples[4].pop("net_worth")
        points = swings(self.info, 12)["points"]
        self.assertEqual([p["gap"] for p in points], [36, None, -4, -4, None, -4, -4])
        self.assertEqual([p["change"] for p in points], [None, None, None, 0, None, None, 0])
        self.assertFalse(any(p.get("overtake") for p in points))
        self.assertFalse(any(p.get("largest") for p in points))

    def test_gaining_side_can_also_lose_net_worth(self):
        self.info["winning_team"] = 0
        for player in self.players:
            loss = 10 if player["team"] == 0 else 1
            for sample in player["stats"][1:]:
                sample["net_worth"] -= loss
            player["net_worth"] -= loss
        point = swings(self.info, 12)["points"][1]
        self.assertEqual((point["change"], point["gaining_team"], point["gain"]), (-54, "team1", -1))
        self.assertEqual(point["heroes"], [{"id": i} for i in range(107, 113)])

    def test_only_totals_reveal_a_lead_switch_after_a_flat_sample(self):
        for row in self.players[6]["stats"][1:]:
            row["net_worth"] += 10
        self.players[6]["net_worth"] += 10
        self.players[0]["net_worth"] += 100
        result = swings(self.info, 12)
        self.assertEqual([p["time"] for p in result["points"] if p.get("largest")], ["6:00"])
        self.assertEqual(result["unverified_end"], {"time": "22:30", "gap": 46, "change": 0})
        self.assertEqual(result["end_from_totals"], {
            "time": "22:30", "gap": -54, "change": -100, "overtake": True,
            "gaining_team": "team0", "gain": 100, "heroes": [{"id": 101}]})

    def test_same_gap_can_have_different_leaders(self):
        self.players[0]["stats"][-1]["net_worth"] += 90
        for p in self.players[1:3]:
            p["net_worth"] += 45
        result = swings(self.info, 12)
        sample, totals = result["unverified_end"], result["end_from_totals"]
        self.assertEqual(sample["heroes"], [{"id": 101}])
        self.assertEqual(totals["heroes"], [{"id": 102}, {"id": 103}])
        for point in (sample, totals):
            self.assertEqual((point["change"], point["gap"], point["overtake"]), (-90, -54, True))
            self.assertNotIn("largest", point)
        self.assertFalse(any(p.get("largest") for p in result["points"]))

    def test_both_endings_start_from_the_same_tie(self):
        self.players[0]["stats"][-2]["net_worth"] += 36
        self.players[0]["stats"][-1]["net_worth"] += 40
        result = swings(self.info, 12)
        self.assertTrue(result["unverified_end"]["overtake"])
        totals = result["end_from_totals"]
        self.assertEqual((totals["gap"], totals["change"]), (36, 36))
        self.assertNotIn("overtake", totals)

    def test_conflict_cannot_fill_missing_or_invalid_records(self):
        self.players[0]["net_worth"] += 100
        p = self.players[1]
        for row in (p, *p["stats"][-2:]):
            for value in (None, True):
                with self.subTest(value=value, time=row.get("time_stamp_s")):
                    original = row["net_worth"]
                    row["net_worth"] = value
                    result = swings(self.info, 12)
                    self.assertEqual(result["end_check"], "conflict")
                    self.assertNotIn("end_from_totals", result)
                    row["net_worth"] = original

    def test_unverified_end_excluded_even_if_totals_cancel(self):
        first, second = self.players[:2]
        first["stats"][-1]["net_worth"] += 90
        for status, first_total, second_total in (("conflict", 192, 101), ("missing", 191, None),
                                                  ("invalid", 191, True)):
            with self.subTest(status=status):
                first["net_worth"] = first_total
                second["net_worth"] = second_total
                result = swings(self.info, 12)
                self.assertEqual(result["end_check"], status)
                self.assertEqual(result["points"][-1]["time"], "20:00")
                end = result["unverified_end"]
                self.assertEqual((end["time"], end["gap"], end["change"]), ("22:30", -54, -90))
                self.assertNotIn("largest", end)

    def test_only_possible_pair_is_unverified(self):
        for player in self.players:
            player["stats"] = player["stats"][-2:]
        self.players[0]["stats"][-1]["net_worth"] += 100
        result = swings(self.info, 12)
        self.assertTrue(all(p["change"] is None for p in result["points"]))
        self.assertTrue(result["unverified_end"]["overtake"])
        self.assertNotIn("largest", result["unverified_end"])

    def test_unusable_roster_or_no_pairs(self):
        self.players[0]["hero_id"] = 102
        self.assertEqual(swings(self.info, 12)["status"], "ambiguous_roster")
        self.players[0]["hero_id"] = 101
        for player in self.players:
            player["stats"] = player["stats"][:1]
        self.assertEqual(swings(self.info, 12)["status"], "no_paired_samples")


if __name__ == "__main__":
    unittest.main()
