"""Offline research demonstration. Every mechanic and source here is fictional.

Run from the repository root with:
    python -B -m unittest discover -s tests -v
"""

from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

# The bundled scripts are standalone modules that import their siblings.
sys.dont_write_bytecode = True
scripts = Path(__file__).resolve().parents[1] / "skills" / "deadlock-uradori" / "scripts" / "imozuru"
sys.path.insert(0, str(scripts))
import frontier
import ingest


class SaturationProbeTest(unittest.TestCase):
    def test_probe_before_logging_fresh_hits(self):
        hits = [{"route": route, "url": f"https://{route}.example/{i}"}
                for route in ("guide", "retest") for i in range(4)]
        stamp = "2026-01-01T00:00:01Z"
        failures = "".join(
            json.dumps({"name": f"hit-{i}", "url": hit["url"], "status": "FAIL", "at": stamp}) + "\n"
            for i, hit in enumerate(hits)
        )

        # Each probe records its own hits, so compare independent topics.
        for case, log, cutoff, known in (
            ("probe first", "", None, 0),
            ("fetch first", failures, None, 8),
            ("earlier cutoff", failures, "2026-01-01T00:00:00Z", 0),
            ("same second", failures, stamp, 8),
        ):
            with self.subTest(case=case), TemporaryDirectory() as directory:
                topic = Path(directory)
                state = frontier.init_frontier(topic, "Any new leads?", gear=2, no_auto_gear3=True)
                # Isolate the known-URL decision from unresolved issues.
                state["issues"][0]["status"] = "satisfied"
                frontier.save_frontier(topic, state)
                if log:
                    (topic / "fetch-log.jsonl").write_text(log, encoding="utf-8")
                result = frontier.run_saturation_probe(topic, hits, fetch_cutoff=cutoff)
                self.assertEqual(result["total_hits"], len(hits))
                self.assertEqual(result["known_hits"], known)
                self.assertEqual(result["stop_candidate"], known == len(hits))


class RescueTargetTest(unittest.TestCase):
    def test_repeat_on_one_ally_leaves_two_target_question_open(self):
        with (
            TemporaryDirectory() as directory,
            patch("socket.socket", side_effect=AssertionError("Network access")),
            patch("socket.getaddrinfo", side_effect=AssertionError("DNS lookup")),
            patch("subprocess.Popen", side_effect=AssertionError("External command")),
        ):
            root = Path(directory)
            topic = root / "case"
            sources = topic / "sources"
            sources.mkdir(parents=True)
            frontier.init_frontier(
                topic, "Can one cast rescue two allies?", gear=2, no_auto_gear3=True,
                issues=[
                    {"id": "I1", "question": "Can two casts rescue the same ally twice?"},
                    {"id": "I2", "question": "Can one cast rescue two different allies?"},
                ],
                roots=[
                    {"node_id": "R1", "issue_id": "I1", "route": "repeat",
                     "lang": "en", "target_aspect": "Test repeated casts"},
                    {"node_id": "R2", "issue_id": "I2", "route": "group",
                     "lang": "en", "target_aspect": "Test two distinct targets"},
                ],
            )

            # A host's visual note alone gives the tool no grounded origin.
            before = frontier.set_issue_status(topic, "I1", status="satisfied")
            self.assertFalse(before["ok"])
            self.assertEqual(before["reason"], "no_grounded_origin")

            # Import a separate fictional first-hand account of the two casts.
            attempt = {"job_id": "repeat", "attempt_id": "a1"}
            lease = frontier.acquire_lease(topic, "R1", **attempt)
            self.assertTrue(lease["ok"], lease)
            quote = "The first cast rescued ally A. The second cast rescued ally A again."
            document = root / "repeat.md"
            document.write_text(quote + "\n", encoding="utf-8")
            url = "https://rescue.example/repeat"
            with redirect_stdout(StringIO()) as log:
                code = ingest.main([
                    str(sources), "--file", str(document), "--name", "repeat",
                    "--short-ok", "--url", url, "--origin", url,
                ])
            self.assertEqual(code, 0, log.getvalue())
            result = frontier.record_observation(topic, "R1", {"grounded": [{
                "url": url, "issue_id": "I1",
                "quote": {"file": "repeat.md", "line": 1, "text": quote},
            }]}, **attempt)
            self.assertTrue(result["ok"], result)
            self.assertEqual(result["earned"]["grounded"], 1)
            self.assertTrue(frontier.set_issue_status(topic, "I1", status="satisfied")["ok"])

            missing = frontier.set_issue_status(topic, "I2", status="satisfied")
            self.assertFalse(missing["ok"])
            self.assertEqual(missing["reason"], "no_grounded_origin")
            state = frontier.load_frontier(topic)
            remaining = frontier.rank_nodes(state, state["updated_at"])
            self.assertEqual([row["issue_id"] for row in remaining], ["I2"])

            plan = frontier.select_next(topic)
            self.assertFalse(plan["budget_exhausted"])
            self.assertEqual([row["node_id"] for row in plan["nodes"]], ["R2"])

            # Exhaust the budget in memory only. R2 still ranks but cannot be selected.
            state["budget"]["max_workers"] = frontier.budget_status(state)["used"]
            exhausted = frontier.plan_next(state, now=state["updated_at"])
            self.assertTrue(exhausted["budget_exhausted"])
            self.assertEqual(exhausted["nodes"], [])
            self.assertEqual(frontier.rank_nodes(state, state["updated_at"]), remaining)


class WallJumpResearchTest(unittest.TestCase):
    """Follow one synthetic inquiry from local documents to a stopping decision."""

    def test_second_jump_on_same_wall(self):
        with (
            TemporaryDirectory() as directory,
            patch("socket.socket", side_effect=AssertionError("Network access")),
            patch("socket.getaddrinfo", side_effect=AssertionError("DNS lookup")),
            patch("subprocess.Popen", side_effect=AssertionError("External command")),
        ):
            self.run_inquiry(Path(directory))

    def run_inquiry(self, root):
        topic = root / "case"
        sources = topic / "sources"
        sources.mkdir(parents=True)
        question = "Is a second jump on the same wall always possible?"
        roots = [
            {
                "node_id": "R1",
                "route": "enabled",
                "lang": "en",
                "target_aspect": "Check the success claim",
            },
            {
                "node_id": "R2",
                "route": "disabled",
                "lang": "en",
                "target_aspect": "Look for an independent counterexample",
            },
        ]
        frontier.init_frontier(
            topic, question, gear=2, no_auto_gear3=True, roots=roots,
            issues=[{"id": "I1", "question": question}],
        )

        def add_source(name, body, *, origin=None):
            url = f"https://{name}.example/run"
            document = root / f"{name}.md"
            document.write_text(
                f"Fictional movement test\n{body}\n", encoding="utf-8"
            )
            log = StringIO()
            with redirect_stdout(log):
                code = ingest.main([
                    str(sources), "--file", str(document), "--name", name,
                    "--short-ok", "--url", url, "--origin", origin or url,
                ])
            self.assertEqual(code, 0, log.getvalue())
            return {
                "url": url,
                "issue_id": "I1",
                "quote": {"file": f"{name}.md", "line": 2, "text": body},
            }

        def observe(node, kind, claim):
            result = frontier.record_observation(topic, node, {kind: [claim]})
            self.assertTrue(result["ok"], result)
            return result

        def assert_rejected(node, claim, reason):
            result = observe(node, "grounded", claim)
            self.assertEqual(result["earned"]["grounded"], 0)
            self.assertEqual([item["reason"] for item in result["rejected"]], [reason])

        # The first report is explicitly conditional and includes a signed value.
        original = add_source(
            "enabled-report",
            "With the training option enabled, the second jump on the same wall "
            "succeeded. Wall-normal velocity: -5 units/s.",
        )
        frontier.seal_prediction(
            topic, "I1",
            "With the training option enabled, the second jump will succeed.",
            prediction_id="P1",
        )

        # A document already saved at sealing cannot earn prediction credit.
        assert_rejected(
            "R1", dict(original, prediction_id="P1"),
            "prediction_already_saved_before_seal",
        )
        prediction = frontier.load_frontier(topic)["predictions"][0]
        self.assertEqual(prediction["grounded_by"], [])

        # Reject both fabricated wording and an excerpt that drops a minus sign.
        for wrong_quote in ("The second jump always works.", "5 units/s"):
            with self.subTest(wrong_quote=wrong_quote):
                claim = dict(original, quote=dict(original["quote"], text=wrong_quote))
                assert_rejected("R1", claim, "quote_not_verified")
        self.assertEqual(frontier.issue_grounded_origins(
            frontier.load_frontier(topic), "I1"
        ), 0)

        report = observe("R1", "grounded", original)
        self.assertEqual(report["earned"]["grounded"], 1)

        # A translated repost has a new URL but explicitly shares the origin.
        translation = add_source(
            "translated-report",
            "練習用の設定を有効にすると、同じ壁での2回目のジャンプに成功した。"
            "壁の法線方向の速度は-5 units/sだった。",
            origin=original["url"],
        )
        assert_rejected("R2", translation, "origin_not_new")
        self.assertEqual(frontier.issue_grounded_origins(
            frontier.load_frontier(topic), "I1"
        ), 1)

        # A second original contradicts the unconditional claim.
        counterexample = add_source(
            "disabled-report",
            "With the training option disabled, the second jump on the same wall "
            "failed. See Clip X for a separate account.",
        )
        result = frontier.record_observation(topic, "R2", {
            "grounded": [counterexample], "refutes": [counterexample],
        })
        self.assertTrue(result["ok"], result)
        self.assertEqual(result["earned"]["grounded"], 1)
        self.assertEqual(result["earned"]["refutes"], 1)
        state = frontier.load_frontier(topic)
        self.assertEqual(frontier.issue_grounded_origins(state, "I1"), 2)
        self.assertTrue(state["issues"][0]["has_refutes"])
        self.assertTrue(frontier.set_issue_status(
            topic, "I1", status="satisfied"
        )["ok"])

        # Known hits from two routes simulate a saturated search. The URLs are
        # placeholders, are never fetched, and are not evidence of the mechanic.
        hits = {
            route: [
                {"url": f"https://{route}-probe.example/{index}", "route": route}
                for index in range(6)
            ]
            for route in ("enabled", "disabled")
        }
        for node, route in (("R1", "enabled"), ("R2", "disabled")):
            seen = frontier.record_observation(topic, node, {"hits": hits[route]})
            self.assertTrue(seen["ok"], seen)
        probe_hits = hits["enabled"] + hits["disabled"]

        registered = frontier.register_overview_entity(
            topic, "Clip X", source_file=counterexample["quote"]["file"], line=2
        )
        self.assertTrue(registered["ok"] and registered["created"])
        before = frontier.run_saturation_probe(topic, probe_hits)
        self.assertTrue(before["ok"], before)
        self.assertEqual(before["known_rate"], 1.0)
        self.assertFalse(before["stop_candidate"])
        self.assertEqual(before["block_reasons"], ["unverified_overview_entities"])

        # Mere registration or an unsaved link does not finish verification.
        clip_url = "https://clip-account.example/run"
        attempt = frontier.verify_overview_entity(
            topic, "Clip X", evidence_url=clip_url
        )
        self.assertFalse(attempt["ok"], attempt)
        self.assertEqual(attempt["reason"], "evidence_not_saved_verified")

        # The additional text document concerns Clip X. This demonstrates a
        # documented clue being resolved; no clip is played or analyzed.
        clip_account = add_source(
            "clip-account",
            "Clip X is a record of a separate fictional test with the training "
            "option disabled. The account records one failed repeat jump.",
        )
        verified = frontier.verify_overview_entity(
            topic, "Clip X", evidence_url=clip_account["url"]
        )
        self.assertTrue(verified["ok"], verified)
        self.assertEqual(verified["entity"]["status"], "verified")
        self.assertEqual(verified["entity"]["evidence_url"], clip_account["url"])
        after = frontier.run_saturation_probe(topic, probe_hits)
        self.assertTrue(after["ok"], after)
        self.assertEqual(after["known_rate"], before["known_rate"])
        self.assertTrue(after["stop_candidate"])
        self.assertEqual(after["block_reasons"], [])
        self.assertEqual(frontier.load_frontier(topic)["gear"], 2)


if __name__ == "__main__":
    unittest.main()
