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


if __name__ == "__main__":
    unittest.main()
