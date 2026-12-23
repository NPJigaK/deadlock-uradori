"""Offline contract tests for the installed match reader. All matches are fictional."""

import argparse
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
                    runpy.run_path(matches.__file__)

    def test_bundled_transport_rejects_private_resolution_before_connecting(self):
        with (
            patch.dict("os.environ", IMOZURU_ALLOW_PRIVATE="", IMOZURU_ALLOW_FAKE_IP=""),
            patch.object(matches.fetch, "resolve", return_value=["127.0.0.1"]) as resolve,
            patch("socket.getaddrinfo", side_effect=AssertionError("unexpected DNS")),
            patch("socket.create_connection", side_effect=AssertionError("unexpected connection")),
            self.assertRaisesRegex(matches.Failure, "destination_unavailable"),
        ):
            matches.request([123])
        resolve.assert_called_once_with("api.deadlock-api.com")


class MatchTests(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch("socket.socket", side_effect=AssertionError("unexpected connection")))
        self.enterContext(patch("socket.getaddrinfo", side_effect=AssertionError("unexpected DNS")))
        self.enterContext(patch.dict("os.environ", IMOZURU_ALLOW_PRIVATE="", IMOZURU_ALLOW_FAKE_IP=""))
        conn = self.enterContext(patch.object(matches.fetch, "_PinnedHTTPSConnection"))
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
        self.assertEqual(first["scored_wins"], 1)
        self.assertEqual(first["errors"], [
            {"match_id": key, "reason": "invalid_header"} for key in (3, 4)
        ])
        self.response.read.return_value = body(row(3), row(4))
        resumed = matches.collect(self.folder, [1, 2, 3, 4, 5], True)
        self.assertEqual(resumed["cached"], 3)
        self.assertEqual(resumed["scored_wins"], 3)
        self.assertEqual(self.connection.request.call_args.args[1], matches.PATH + "3,4")

    def test_unknown_badges_excluded_without_discarding_winners(self):
        badges = [-1, 99, 110, 117, True, "92", 11, 116]
        self.response.read.return_value = body(*(row(i, average_badge=b) for i, b in enumerate(badges, 1)))
        report = matches.collect(self.folder, list(range(1, 9)), True)
        self.assertEqual(report["rank_known"], 2)
        self.assertEqual(report["scored_wins"], 8)
        self.assertEqual([m["average_badge"] for m in report["matches"]], [None]*6 + [11, 116])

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
        with patch.object(matches._core, "atomic_write_bytes", side_effect=OSError):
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
