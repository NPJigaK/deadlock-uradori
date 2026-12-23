"""Offline contract tests for the installed match reader. All matches are fictional."""

import argparse
import io
from email.message import Message
import json
from pathlib import Path
import runpy
import sys
from tempfile import TemporaryDirectory
import time
import unittest
from unittest.mock import patch

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/deadlock-uradori/scripts"))
import matches


def row(key, **extra):
    return dict({
        "match_id": key, "start_time": "2026-01-01 12:00:00", "duration_s": 1350,
        "game_mode": "Normal", "match_mode": "Unranked", "winning_team": "Team0",
        "not_scored": False, "match_outcome": "TeamWin",
    }, **extra)


def body(*rows):
    return json.dumps(rows).encode()


class TransportTests(unittest.TestCase):
    def test_conflicting_preloaded_modules_are_rejected(self):
        for name in ("fetch", "_core"):
            with self.subTest(name=name), patch.dict(sys.modules, {name: object()}):
                with self.assertRaisesRegex(ImportError, f"Conflicting {name} module"):
                    runpy.run_path(matches.api.__file__)

    def test_bundled_transport_rejects_private_resolution_before_connecting(self):
        with (
            patch.dict("os.environ", IMOZURU_ALLOW_PRIVATE="", IMOZURU_ALLOW_FAKE_IP=""),
            patch.object(matches.api.fetch, "resolve", return_value=["127.0.0.1"]) as resolve,
            patch("socket.getaddrinfo", side_effect=AssertionError("unexpected DNS")),
            patch("socket.create_connection", side_effect=AssertionError("unexpected connection")),
            self.assertRaisesRegex(matches.api.Failure, "destination_unavailable"),
        ):
            matches.request([123])
        resolve.assert_called_once_with("api.deadlock-api.com")


class MatchTests(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch("socket.socket", side_effect=AssertionError("unexpected connection")))
        self.enterContext(patch("socket.getaddrinfo", side_effect=AssertionError("unexpected DNS")))
        self.enterContext(patch.dict("os.environ", IMOZURU_ALLOW_PRIVATE="", IMOZURU_ALLOW_FAKE_IP=""))
        conn = self.enterContext(patch.object(matches.api.fetch, "_PinnedHTTPSConnection"))
        self.connection = conn.return_value
        self.response = self.connection.getresponse.return_value.__enter__.return_value
        self.response.status = 200
        self.response.length = 0
        self.response.headers = Message()
        self.response.headers["Content-Type"] = "application/json"
        self.response.read.return_value = body(row(1))

    def test_id_validation(self):
        for text in ("0", "-1", "3,4", "1&x=2", " 1", "１２", str(2**63)):
            with self.subTest(text=text), self.assertRaises(argparse.ArgumentTypeError):
                matches.match_id(text)

    def test_join_deduplicate_rank_coverage_and_replay(self):
        missing = matches.collect(self.folder, [1])
        self.assertEqual(missing["errors"], [{"match_id": 1, "reason": "offline_miss"}])
        self.connection.request.assert_not_called()
        self.response.read.return_value = body(
            row(3, average_badge_team0=82), row(2, average_badge=0),
            row(1, average_badge=None), row(4, average_badge=83),
        )
        report = matches.collect(self.folder, [1, 2, 1, 3, 4], True)
        self.assertEqual(report["unique"], 4)
        self.assertEqual(report["rank_known"], 1)
        self.assertEqual((report["rank_unknown"], report["rank_invalid"]), (3, 0))
        self.assertEqual([m["average_badge"] for m in report["matches"]], [None, 0, None, 83])
        self.assertEqual(self.connection.request.call_args.args, ("GET", matches.PATH + "1,2,3,4"))
        replay = matches.collect(self.folder, [4, 1], True)
        self.assertEqual((replay["requests"], replay["cached"]), (0, 2))
        self.assertEqual(replay["matches"][0], dict(report["matches"][-1], source="cache"))
        self.connection.request.assert_called_once()

    def test_missing_ids_are_retried_on_next_run_only(self):
        self.response.read.side_effect = [body(row(2)), b"[]", body(row(1))]
        first = matches.collect(self.folder, [1, 2], True)
        self.assertEqual(first["errors"], [{"match_id": 1, "reason": "not_returned"}])
        for expected in (1, 0):
            result = matches.collect(self.folder, [1, 2], True)
            self.assertEqual(result["failed"], expected)
            self.assertEqual(self.connection.request.call_args.args[1], matches.PATH + "1")

    def test_reject_bad_batches(self):
        for data in (b"null", b"invalid", b"{}", body(row(2)), body(row(1), row(1)),
                     body(row(True)), body(row(1)).replace(b'"match_id":', b'"match_id":999,"match_id":')):
            with self.subTest(data=data):
                self.response.read.return_value = data
                result = matches.collect(self.folder, [1], True)
                self.assertEqual(result["errors"][0]["reason"], "invalid_response")
        self.assertFalse(list(self.folder.iterdir()))

    def test_missing_attributes_do_not_block_other_ids(self):
        self.response.read.return_value = body(
            row(1, not_scored=None), row(2, winning_team="Spectator", match_outcome="Draw"),
            row(3, duration_s=False), row(4, winning_team="unknown"), row(5),
        )
        first = matches.collect(self.folder, [1, 2, 3, 4, 5], True)
        self.assertEqual(first["matches_with_scored_winner"], 1)
        self.assertEqual(first["errors"], [
            {"match_id": key, "reason": "invalid_header"} for key in (3, 4)
        ])
        self.response.read.return_value = body(row(3), row(4))
        resumed = matches.collect(self.folder, [1, 2, 3, 4, 5], True)
        self.assertEqual(resumed["cached"], 3)
        self.assertEqual(resumed["matches_with_scored_winner"], 3)
        self.assertEqual(self.connection.request.call_args.args[1], matches.PATH + "3,4")

    def test_invalid_badges_excluded_without_discarding_winners(self):
        badges = [-1, 99, 110, 117, True, "92", 11, 116]
        self.response.read.return_value = body(*(row(i, average_badge=b) for i, b in enumerate(badges, 1)))
        report = matches.collect(self.folder, list(range(1, 9)), True)
        self.assertEqual(report["rank_known"], 2)
        self.assertEqual((report["rank_unknown"], report["rank_invalid"]), (0, 6))
        self.assertEqual(report["matches_with_scored_winner"], 8)
        self.assertEqual([m["rank_status"] for m in report["matches"]], ["invalid"]*6 + ["known"]*2)
        self.assertEqual([m["average_badge"] for m in report["matches"]], [None]*6 + [11, 116])

    def test_scored_matches_are_not_side_wins(self):
        self.response.read.return_value = body(
            row(1, winning_team="Team1"), row(2), row(3, not_scored=True),
            row(4, duration_s=0), row(5, winning_team=None), row(6, match_outcome="Draw"),
        )
        result = matches.collect(self.folder, [1, 2, 1, 3, 4, 5, 6], True)
        self.assertEqual(result["failed"], 0)
        self.assertEqual(result["matches_with_scored_winner"], 2)
        eligible = [m for m in result["matches"] if m["has_scored_winner"]]
        self.assertEqual([m["winning_team"] for m in eligible], ["Team1", "Team0"])
        self.assertNotIn("scored_wins", result)
        self.assertNotIn("scored_win", eligible[0])

    def test_dates_require_time_and_preserve_valid_rows(self):
        dates = ["20260101", "2026-01-01", "2026-02-30 00:00:00", "2026-01-01T00:00:00.123Z",
                 "2026-01-01 09:00:00+09:00"]
        self.response.read.return_value = body(*(row(i, start_time=d) for i, d in enumerate(dates, 1)))
        result = matches.collect(self.folder, [1, 2, 3, 4, 5], True)
        self.assertEqual([r["start_time"] for r in result["matches"]], dates[3:])
        self.assertEqual([e["match_id"] for e in result["errors"]], [1, 2, 3])

    def test_nonstandard_numbers_reject_entire_batch_before_saving(self):
        for number in (float("nan"), float("inf"), float("-inf")):
            self.response.read.return_value = body(row(1), row(2, extra=number))
            result = matches.collect(self.folder, [1, 2], True)
            self.assertEqual([e["reason"] for e in result["errors"]], ["invalid_response"]*2)
        self.assertFalse(list(self.folder.iterdir()))

    def cli(self, topic, *args):
        with (patch.object(sys, "argv", ["matches", str(topic), *args]),
              patch.object(sys, "stdout", new_callable=io.StringIO) as out,
              patch.object(sys, "stderr", new_callable=io.StringIO)):
            try:
                code = matches.main()
            except SystemExit as error:
                self.assertEqual(out.getvalue(), "")
                return error.code, None
            return code, json.loads(out.getvalue())

    def test_summary_and_details_agree_on_partial_results(self):
        ids = ["1", "1", "2", "3"]
        self.assertEqual(self.cli(self.folder, *ids, "--fetch")[0], 1)
        code, summary = self.cli(self.folder, *ids)
        self.assertEqual(code, 1)
        code, details = self.cli(self.folder, *ids, "--details")
        self.assertEqual(code, 1)
        self.assertEqual(summary.pop("error_counts"), {"offline_miss": 2})
        self.assertEqual([e["match_id"] for e in details.pop("errors")], [2, 3])
        self.assertEqual(details.pop("matches")[0]["winning_team"], "Team0")
        self.assertEqual(summary, details)
        self.assertEqual(self.cli(self.folder, "1")[0], 0)
        self.connection.request.assert_called_once()

    def test_absent_cache_and_inaccessible_paths_are_distinct(self):
        topic = self.folder / "new"
        self.assertEqual(self.cli(topic, "1")[0], 1)
        self.assertFalse(topic.exists())
        topic.touch()
        cache = self.folder / "match-info-v1"
        cache.touch()
        for options in ([], ["--fetch"]):
            for path in (topic, self.folder):
                self.assertEqual(self.cli(path, "1", *options)[0], 2)
        cache.unlink()
        cache.mkdir()
        with patch.object(matches.os, "scandir", side_effect=PermissionError):
            for options in ([], ["--fetch"]):
                self.assertEqual(self.cli(self.folder, "1", *options)[0], 2)
        (cache / "unreadable.snapshot").touch()
        with patch.object(Path, "open", side_effect=PermissionError):
            self.assertEqual(self.cli(self.folder, "1")[0], 2)
        self.connection.request.assert_not_called()

    def test_connection_errors_do_not_mask_the_cause(self):
        with patch.object(matches.api.fetch, "_PinnedHTTPSConnection", side_effect=OSError):
            result = matches.collect(self.folder, [1], True)
            self.assertEqual(result["errors"][0]["reason"], "network_error")
        self.connection.close.side_effect = OSError
        self.response.status = 429
        result = matches.collect(self.folder, [1], True)
        self.assertEqual(result["errors"][0]["reason"], "http_429")

    def test_response_limits(self):
        self.response.length = 5
        self.assertEqual(matches.collect(self.folder, [1], True)["errors"][0]["reason"], "invalid_size")
        self.response.length = 0
        self.response.headers.replace_header("Content-Type", "text/html")
        result = matches.collect(self.folder, [1], True)
        self.assertEqual(result["errors"][0]["reason"], "unexpected_content_type")
        self.assertFalse(list(self.folder.iterdir()))

    def test_expiry_identity_and_corruption(self):
        clock = int(time.time())
        matches.save(self.folder, [1], body(row(1)), clock - matches.MAX_AGE)
        matches.save(self.folder, [1], body(row(2)), clock)
        with patch.object(matches, "ENDPOINT", "different-projection"):
            matches.save(self.folder, [1], body(row(1)), clock)
        digest = matches.save(self.folder, [1], body(row(1)), clock)
        path = self.folder / (digest + ".snapshot")
        path.write_bytes(path.read_bytes().replace(b"Team0", b"Team1"))
        self.response.status = 503
        result = matches.collect(self.folder, [1], True)
        self.assertEqual(result["expired_snapshots"], 1)
        self.assertEqual(result["invalid_snapshots"], 3)
        self.assertEqual(result["matches"], [])
        self.assertEqual(result["errors"][0]["reason"], "http_503")
        self.assertEqual(len(list(self.folder.iterdir())), 4)

    def test_resume_after_interruption(self):
        ids = list(range(1, matches.BATCH + 2))
        self.response.read.side_effect = [
            body(*(row(i) for i in ids[:-1])), KeyboardInterrupt, body(row(ids[-1])),
        ]
        with self.assertRaises(KeyboardInterrupt):
            matches.collect(self.folder, ids, True)
        resumed = matches.collect(self.folder, ids, True)
        self.assertEqual(resumed["cached"], matches.BATCH)
        self.assertEqual(resumed["fetched"], 1)
        self.assertEqual(self.connection.request.call_args.args[1], matches.PATH + str(ids[-1]))

    def test_no_redirect_or_retries_after_http_failure(self):
        for status in (206, 302, 403, 429, 500):
            with self.subTest(status=status):
                self.response.status = status
                result = matches.collect(self.folder, list(range(1, 61)), True)
                self.assertEqual(result["requests"], 1)
                self.assertEqual(result["failed"], 60)
                self.assertEqual(result["errors"][0]["reason"], f"http_{status}")
                self.assertEqual(result["errors"][-1]["reason"], "not_attempted")
        self.response.read.assert_not_called()

    def test_network_and_storage_errors(self):
        for error, reason in [(TimeoutError, "timeout"), (OSError, "network_error")]:
            self.response.read.side_effect = error
            result = matches.collect(self.folder, [1], True)
            self.assertEqual(result["errors"][0]["reason"], reason)
        self.response.read.side_effect = None
        with patch.object(matches.api, "atomic_write_bytes", side_effect=OSError):
            result = matches.collect(self.folder, [1], True)
            self.assertEqual(result["errors"][0]["reason"], "cache_write_failed")
            self.assertEqual(result["matches"], [])
        self.assertFalse(list(self.folder.iterdir()))

    def test_relaxed_destination_checks_block_network(self):
        for setting in ("IMOZURU_ALLOW_PRIVATE", "IMOZURU_ALLOW_FAKE_IP"):
            with patch.dict("os.environ", {setting: "1"}):
                result = matches.collect(self.folder, [1], True)
                self.assertEqual(result["errors"][0]["reason"], "unsafe_environment")
                self.assertEqual(result["requests"], 0)
        self.connection.request.assert_not_called()
