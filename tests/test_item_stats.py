"""Synthetic, offline contract tests. No request, credential or player data."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / "skills/deadlock-uradori/scripts"
sys.path.insert(0, str(SCRIPTS))
sys.dont_write_bytecode = True
import item_stats as stats
import deadlock_api as api

DATES = ("2026-12-16", "2026-12-22")
WINDOW = "hero_ids=84&min_unix_timestamp=1797379200&max_unix_timestamp=1797983999"
WPA = stats.BASE + "item-wpa-stats?" + WINDOW + "&half_life_days=0&item_ids=1,2"
ITEMS = stats.BASE + "item-stats?" + WINDOW + "&game_mode=normal&match_mode=ranked,unranked"
ROW = dict(item_id=1, bucket=0, wpa=0.2976565, wpa_low=-0.0745, wpa_high=0.6699,
           purchases=146, hero_wpa_raw=None)
ORDINARY = dict(item_id=1, bucket=0, wins=7, losses=5, matches=12, avg_buy_time_s=120.125)


def record(body, url=WPA):
    return json.dumps(dict(url=url, utc="2026-12-24T00:00:00Z",
                           sha256=hashlib.sha256(body.encode()).hexdigest()))


def check(rows, checks=(), url=WPA, items=("1",)):
    body = json.dumps(rows)
    return stats.verify(body, record(body, url), "84", *DATES, items, checks)


class ItemStatsTests(unittest.TestCase):
    def test_hero_filter_without_hero_bucket(self):
        other = dict(ROW, item_id=2, wpa=-0.014)
        result = check([other, ROW], [
            ("1", "wpa", "+0.298", "pt"), ("1", "wpa_low", "-0.075", "pt"),
            ("1", "wpa_high", "0.670", "pt"), ("1", "purchases", "146", "purchases"),
        ], items=("1", "2"))
        self.assertEqual(result["mismatches"], [])
        self.assertEqual(result["hero_id"], 84)
        self.assertEqual(result["rows"][0]["item_id"], 1)
        self.assertEqual(result["rows"][1]["wpa"], "-0.014 pt")
        self.assertEqual(result["url"], WPA)

    def test_mismatches_are_not_silently_converted(self):
        result = check([ROW], [
            ("1", "wpa", "0.298", "%"), ("1", "purchases", "146", "matches"),
            ("1", "wpa", "-0.298", "pt"), ("1", "wpa", "0.30", "pt"),
            ("1", "wpa_low", "0.298", "pt"),
        ])
        self.assertEqual([d["check"] for d in result["mismatches"]], [1, 2, 3, 4, 5])
        self.assertEqual(result["mismatches"][0]["expected"], "0.298 pt")

    def test_rate_and_time_come_from_different_fields(self):
        result = check([ORDINARY], [
            ("1", "win_rate", "58.33", "%"), ("1", "matches", "12", "matches"),
            ("1", "avg_buy_time_s", "120.13", "s"), ("1", "avg_buy_time_s", "2", "min"),
        ], ITEMS.replace(",", "%2C"))
        self.assertEqual([d["check"] for d in result["mismatches"]], [4])
        self.assertEqual(check([dict(ORDINARY, wins=0, losses=12)], url=ITEMS)["rows"][0]["win_rate"], "0.00 %")

    def test_filter_and_endpoint_mismatches(self):
        for url in (WPA + "&hero_ids=84", WPA + "&bucket=hero", WPA + "&min_average_badge=81",
                    WPA + "&%68ero_ids=84", WPA.replace("=84", "=84,85"),
                    WPA.replace("=84", "=83"), WPA.replace("=1797983999", "=1797984000"),
                    WPA.replace("=0&", "=1&"), WPA.replace("1,2", "2"),
                    WPA.replace("1,2", "1,1"), WPA.replace("https:", "http:"),
                    WPA.replace(".com/", ".com.example/"), WPA.replace("item-wpa-stats", "item-stats"),
                    WPA.replace("&half_life_days=0", ""), WPA + "#fragment"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                check([ROW], url=url)

    def test_ambiguous_or_missing_targets(self):
        for rows in ([], [ROW, ROW], [ROW, dict(ROW, item_id=3)], [dict(ROW, item_id=True)],
                     [dict(ROW, bucket=False)], [dict(ROW, bucket=84)], [None], {"data": [ROW]}):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                check(rows)
        for items in ((), ("1", "1"), ("2",), ("1", "2")):
            with self.subTest(items=items), self.assertRaises(ValueError):
                check([ROW], items=items)

    def test_invalid_values_and_inconsistent_samples(self):
        for delta in (dict(wpa=True), dict(wpa=None), dict(wpa="1"), dict(wpa=float("nan")),
                      dict(hero_weight=0), dict(hero_wpa_raw=0),
                      dict(wpa_low=1), dict(wpa_high=0), dict(purchases=0), dict(purchases=-1),
                      dict(purchases=1.0), dict(purchases=False)):
            with self.subTest(delta=delta), self.assertRaises(ValueError):
                check([dict(ROW, **delta)])
        for delta in (dict(matches=0, wins=0, losses=0), dict(matches=13), dict(avg_buy_time_s=-1),
                      dict(wins=True), dict(losses=None)):
            with self.subTest(delta=delta), self.assertRaises(ValueError):
                check([dict(ORDINARY, **delta)], url=ITEMS)

    def test_unrounded_interval_and_profile(self):
        result = check([dict(ROW, wpa_low=0.0004)])
        self.assertEqual(result["rows"][0]["wpa_low"], "0.000 pt")
        self.assertFalse(result["rows"][0]["interval_contains_zero"])
        self.assertTrue(check([ROW])["rows"][0]["interval_contains_zero"])
        self.assertIn("ranked + unranked", result["scope"])
        self.assertIn("no age decay", result["comparison"])
        self.assertNotIn("comparison", check([ORDINARY], url=ITEMS))

    def test_failed_redirected_or_inconsistent_records(self):
        body = json.dumps([ROW])
        metadata = json.loads(record(body))
        for delta in (dict(status="FAIL"), dict(resolved_url=ITEMS), dict(error="timeout"),
                      dict(size=len(body) + 1), dict(count=0), dict(count=True)):
            with self.subTest(delta=delta), self.assertRaises(ValueError):
                stats.verify(body, json.dumps(metadata | delta), "84", *DATES, ["1"], [])

    def test_optional_filter_is_not_a_direct_comparison(self):
        url = WPA.partition("&item_ids=")[0]
        result = check([ROW], url=url)
        self.assertEqual(result["checks"], 0)
        self.assertIn("Not head-to-head", result["comparison"])
        with self.assertRaises(ValueError):
            stats.scope(url, 84, "2026-12-22", "2026-12-16")
        with self.assertRaises(ValueError):
            stats.scope(url, 84, "2026-01-01", "2026-12-22")

    def test_unverified_fields_and_values(self):
        for claim in (("2", "wpa", "1", "pt"), ("1", "hero_wpa_raw", "0", "pt"),
                      ("1", "matches", "146", "matches"), ("1", "wpa", "NaN", "pt")):
            with self.subTest(claim=claim), self.assertRaises(ValueError):
                check([ROW], [claim])

    def test_trace_requires_the_original_bytes(self):
        body = json.dumps([ROW])
        log = record(body)
        for text, entries in ((body + "\n", log), (body, log + "\n" + log),
                              (body, log.replace("Z", "")), (body, "{}"), (body, "not JSON")):
            with self.subTest(entries=entries), self.assertRaises(ValueError):
                stats.verify(text, entries, "84", *DATES, ["1"], [])
        for text in ('[{"item_id":1,"item_id":1}]', '{"x":1,"x":1}', '[Infinity]'):
            with self.assertRaises(ValueError):
                stats.parse(text)

    def test_cli_checks_and_exit_codes(self):
        with TemporaryDirectory() as root:
            folder = Path(root)
            data = json.dumps([ROW], indent=2).replace("\n", "\r\n")
            (folder / "body").write_bytes(data.encode())
            (folder / "log").write_text(record(data), encoding="utf-8")
            for unit, hero, expected in (("pt", "84", 0), ("%", "84", 1), ("pt", "85", 2)):
                p = subprocess.run(
                    [sys.executable, "-I", "-B", "-X", "utf8", str(SCRIPTS / "item_stats.py"),
                     "--record", "body", "log", hero, *DATES, "1", "--check", "1", "wpa_low", "-0.075", unit],
                    cwd=root, capture_output=True, text=True, timeout=10,
                )
                self.assertEqual(p.returncode, expected, p.stdout + p.stderr)
                if expected == 2:
                    self.assertFalse(p.stdout)
                    self.assertIn("error", json.loads(p.stderr))
                else:
                    self.assertEqual(len(json.loads(p.stdout)["mismatches"]), expected)


class CaptureTests(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(TemporaryDirectory())) / "record"
        self.fetch = self.enterContext(patch.object(api, "get_json"))
        self.fetch.return_value = json.dumps([ROW], indent=2).replace("\n", "\r\n").encode()

    def capture(self, mode="wpa", items=("1",), checks=()):
        return stats.capture(mode, self.folder, "84", *DATES, items, checks)

    def test_one_get_preserves_mismatch_and_exact_bytes_for_offline_use(self):
        checks = [("1", "wpa", "0.298", "%")]
        output = self.capture(checks=checks)
        self.assertEqual(output["mismatches"][0]["expected"], "0.298 pt")
        self.fetch.assert_called_once_with("/v1/analytics/item-wpa-stats?" + WINDOW +
                                           "&half_life_days=0&item_ids=1", stats.MAX_BYTES)
        data = self.folder / "response.json"
        log = self.folder / "request.jsonl"
        self.assertEqual(data.read_bytes(), self.fetch.return_value)
        self.assertEqual(stats.verify(stats.read(data), stats.read(log), "84", *DATES, ["1"], checks), output)
        with self.assertRaises(ValueError):
            self.capture()
        self.assertEqual(self.fetch.call_count, 1)
        self.assertEqual(data.read_bytes(), self.fetch.return_value)

    def test_stats_query_is_not_filtered_by_requested_items(self):
        self.fetch.return_value = json.dumps([ORDINARY]).encode()
        output = self.capture(mode="stats")
        self.assertEqual(output["url"], ITEMS)
        self.assertEqual(output["rows"][0]["win_rate"], "58.33 %")

    def test_snapshot_inherits_windows_sandbox_acl_and_is_private_on_posix(self):
        # Windows treats 0700 specially, removing the sandbox SID needed to write the files.
        with patch.object(Path, "mkdir", autospec=True, side_effect=Path.mkdir) as mkdir:
            self.capture()
        mkdir.assert_called_once_with(self.folder.resolve(), mode=0o777 if sys.platform == "win32" else 0o700)

    def test_bad_requests_rejected_before_get(self):
        for kwargs in [dict(mode="unknown"), dict(items=("1&x",)), dict(items=("1", "1")),
                       dict(checks=[("1", "wins", "2", "wins")]), dict(checks=[("2", "wpa", "0", "pt")]),
                       dict(checks=[("1", "wpa", "NaN", "pt")]), dict(items=tuple(map(str, range(1, 102))))]:
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                self.capture(**kwargs)
        with self.assertRaises(ValueError):
            stats.capture("wpa", SCRIPTS / "blocked", "84", *DATES, ["1"], [])
        self.fetch.assert_not_called()
        self.assertFalse(self.folder.exists())

    def test_missing_item_does_not_lose_the_record(self):
        with self.assertRaisesRegex(ValueError, "missing"):
            self.capture(items=("1", "2"))
        recovered = stats.verify(stats.read(self.folder / "response.json"),
                                 stats.read(self.folder / "request.jsonl"), "84", *DATES, ["1"], [])
        self.assertEqual(recovered["rows"][0]["wpa"], "0.298 pt")
        self.assertEqual(self.fetch.call_count, 1)

    def test_failure_does_not_publish_a_record(self):
        self.fetch.side_effect = api.Failure("http_429")
        with self.assertRaisesRegex(ValueError, "http_429"):
            self.capture()
        self.fetch.assert_called_once()
        self.assertFalse(self.folder.exists())
        self.fetch.side_effect = None
        self.fetch.return_value = b"not JSON"
        with self.assertRaises(ValueError):
            self.capture()
        self.assertFalse(self.folder.exists())

    def test_failed_record_write_is_not_a_success(self):
        write = api.atomic_write_bytes

        def fail_log(path, data):
            if path.suffix == ".jsonl":
                raise OSError("cannot save")
            write(path, data)

        with patch.object(api, "atomic_write_bytes", fail_log), self.assertRaises(OSError):
            self.capture()
        self.assertFalse((self.folder / "request.jsonl").exists())


class OrderTests(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(TemporaryDirectory())) / "snapshot"
        self.get = self.enterContext(patch.object(api, "get_json"))
        # ab only = 1/3, ba only = 3/5, shared = 1/1. Rows are not in request order.
        self.rows = [self.pair(5, 9, 1189, 957), self.pair(2, 4, 489, 657),
                     self.pair(4, 6, 1000, 600), self.pair(1, 1, 300, 300)]

    @staticmethod
    def pair(wins, matches, a, b):
        return [dict(ORDINARY, item_id=item, wins=wins, losses=matches - wins,
                     matches=matches, avg_buy_time_s=seconds / matches)
                for item, seconds in [(2, b), (1, a)]]

    def capture(self, ids=("1", "2"), checks=()):
        self.get.side_effect = [json.dumps(rows).encode() for rows in self.rows]
        return stats.capture("order", self.folder, "84", *DATES, ids, checks)

    def replay(self, ids=("1", "2")):
        return stats.read_order(self.folder, "84", *DATES, ids, ())

    def test_exclusive_rates_weighted_times_and_replay(self):
        for rows in self.rows:
            rows.append(dict(ORDINARY, item_id=3, wins=1, losses=0, matches=1, avg_buy_time_s=120))
        result = self.capture()
        self.assertEqual(self.get.call_count, 4)
        for call, suffix in zip(self.get.call_args_list, (
                "", "&item_order=1,2", "&item_order=2,1", "&item_order=1,2&item_order=2,1")):
            self.assertEqual(call.args[0], ITEMS.removeprefix("https://api.deadlock-api.com") +
                             "&bucket=no_bucket&corrupted_items=exclude&min_matches=1&include_item_ids=1,2" + suffix)
        self.assertEqual(result["common_excluded"], 1)
        self.assertEqual(result["both_items"], 9)
        ab, ba = result["exclusive"]
        self.assertEqual(ab, dict(first_id=1, matches=3, wins=1, win_rate="33.33%",
                                  estimated_mean_mm_ss={1: "1:03", 2: "1:59"}))
        self.assertEqual(ba["win_rate"], "60.00%")
        self.assertEqual(ba["estimated_mean_mm_ss"], {1: "2:20", 2: "1:00"})
        self.assertEqual(result["ba_minus_ab_pp"], "26.67")
        self.get.reset_mock()
        self.assertEqual(result, self.replay())
        with self.assertRaises(ValueError):
            self.replay(("2", "1"))
        self.get.assert_not_called()

    def test_unrelated_rebuy_can_outnumber_the_selected_pair(self):
        rows = self.pair(0, 1, 1117, 1857)
        rows.append(dict(ORDINARY, item_id=3, matches=2, wins=0, losses=2, avg_buy_time_s=1602))
        body = json.dumps(rows)
        self.assertEqual(stats.order_sample(body, [1, 2]), (0, 1, 1117, 1857))
        with self.assertRaisesRegex(ValueError, "different samples"):
            stats.order_sample(body, [1, 3])

    def test_first_purchase_order_can_have_a_subsecond_mean_gap(self):
        # One win with A at 50 and 70, B at 55 and 66. One loss with the IDs reversed.
        # Each direction has two purchases per item but only one second between totals.
        self.rows = [self.pair(2, 4, 241, 241), self.pair(2, 2, 120, 121),
                     self.pair(0, 2, 121, 120), []]
        result = self.capture()
        self.assertEqual(result["ba_minus_ab_pp"], "-100.00")
        self.assertEqual([g["matches"] for g in result["exclusive"]], [2, 2])
        self.assertIn("purchase rows", result["interpretation"])

    def test_rate_difference_at_a_half_tie(self):
        a, b = (7, 68, 75, 150), (245, 2155, 4800, 2400)
        for first, last, expected in [(a, b, "0.88"), (b, a, "-0.88")]:
            if first == b:
                first, last = (b[0], b[1], b[3], b[2]), (a[0], a[1], a[3], a[2])
            total = tuple(x + y for x, y in zip(first, last))
            result = stats.order_result([total, first, last, None], [1, 2], {})
            self.assertEqual(result["ba_minus_ab_pp"], expected)

    def test_reversed_ids_follow_the_item(self):
        self.rows[1], self.rows[2] = self.rows[2], self.rows[1]
        result = self.capture(("2", "1"))
        self.assertEqual(result["ba_minus_ab_pp"], "-26.67")
        self.assertEqual(result["exclusive"][0]["estimated_mean_mm_ss"][2], "1:00")

    def test_empty_common_needs_exact_balance_and_half_up_rounding(self):
        self.rows = [self.pair(2, 4, 239, 360), self.pair(1, 2, 119, 300),
                     self.pair(1, 2, 120, 60), []]
        result = self.capture()
        self.assertTrue(result["common_response_empty"])
        self.assertEqual(result["exclusive"][0]["estimated_mean_mm_ss"][1], "1:00")

    def test_balanced_totals_do_not_prove_a_shared_snapshot(self):
        # Each new win adds a tie at 100 seconds. If both directions lag by
        # one win and the overlap lags by two, every total still balances.
        for total, ab, ba, common, overlap, gap in [
            ((3, 5, 606, 850), (2, 4, 386, 690), (1, 1, 220, 160), None, 0, "16.67"),
            ((4, 5, 706, 950), (3, 4, 486, 790), (2, 1, 320, 260), (1, 0, 100, 100), 1, "16.67"),
            ((3, 5, 606, 850), (3, 4, 486, 790), (2, 1, 320, 260), (2, 0, 200, 200), 2, "-20.00"),
        ]:
            with self.subTest(common=common):
                result = stats.order_result([total, ab, ba, common], [1, 2], {})
                self.assertEqual(result["ba_minus_ab_pp"], gap)
                self.assertEqual(result["common_excluded"], overlap)
                self.assertIn("snapshot", result["interpretation"])
                self.assertIn("reverse", result["interpretation"])

    def test_bad_inputs_before_network(self):
        for args in [(("1",),), (("1", "1"),), (("1", "2", "3"),), (("1", "2"), [("1", "wins", "1", "wins")])]:
            with self.assertRaises(ValueError):
                self.capture(*args)
        self.get.assert_not_called()

    def test_contradiction_or_missing_data_is_not_a_zero(self):
        for replacement in ([], self.rows[3][:1], self.rows[3] * 2, self.pair(0, 1, 300, 300),
                            self.pair(1, 1, 301, 300), self.pair(1, 1, 300.3, 300.3),
                            [dict(self.rows[3][0], matches=2, losses=1), self.rows[3][1]]):
            with self.subTest(rows=replacement), self.assertRaises(ValueError):
                self.rows[3] = replacement
                self.folder = self.folder.with_name(self.folder.name + "x")
                self.capture()

    def test_bad_order_and_no_exclusive_matches(self):
        for data in [((1, 1, 60, 80), (1, 1, 60, 80), (1, 1, 60, 80), (1, 1, 60, 80)),
                     ((2, 2, 80, 80), (1, 1, 60, 20), (1, 1, 20, 60), None)]:
            self.rows = [self.pair(*r) if r else [] for r in data]
            self.folder = self.folder.with_name(self.folder.name + "x")
            with self.assertRaises(ValueError):
                self.capture()

    def test_tampering_and_wrong_filter(self):
        self.capture()
        log = self.folder / "request.jsonl"
        old = log.read_bytes()
        for change in (old.replace(b"min_matches=1", b"min_matches=2"), old.splitlines()[0],
                       old.replace(b"&item_order=2,1", b"")):
            log.write_bytes(change)
            with self.assertRaises(ValueError):
                self.replay()
        log.write_bytes(old)
        (self.folder / "ba.json").write_bytes(b"[]")
        with self.assertRaises(ValueError):
            self.replay()

    def test_second_request_failure_preserves_no_complete_record(self):
        self.get.side_effect = [json.dumps(self.rows[0]).encode(), api.Failure("http_429")]
        with self.assertRaisesRegex(ValueError, "http_429"):
            stats.capture("order", self.folder, "84", *DATES, ("1", "2"), ())
        self.assertEqual(self.get.call_count, 2)
        self.assertFalse((self.folder / "request.jsonl").exists())
        with self.assertRaises(OSError):
            self.replay()


if __name__ == "__main__":
    unittest.main()
