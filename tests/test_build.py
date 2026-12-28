# SPDX-License-Identifier: PolyForm-Strict-1.0.0
"""Run the import-code CLI with a private topic and fixed API responses."""

import contextlib
import io
import json
import os
from pathlib import Path
import stat
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / "skills/deadlock-uradori/scripts"
sys.path.insert(0, str(SCRIPTS))
import asset_catalog
import build


class BuildTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.topic, self.file = root / "topic", root / "plan.json"
        self.plan = dict(hero="Hero", name="Private", description="手順", client=10,
                         groups=[dict(name="Core", items=["A"])])
        hero = dict(id=1, name="Hero", player_selectable=True, disabled=False, development_state="release",
                    items={f"signature{i}": f"s{i}" for i in range(1, 5)})
        self.item = dict(id=20, type="upgrade", class_name="u", name="A", shopable=True,
                         item_tier=1, cost=100, is_active_item=False)
        skills = [dict(id=i + 10, name="Spell", class_name=f"s{i}", type="ability", hero=1, heroes=[1],
                       ability_type="ultimate" if i == 4 else "signature") for i in range(1, 5)]
        self.versions = "/v1/assets/client-versions"
        self.heroes = "/v1/assets/heroes?client_version=10&language=english"
        self.items = "/v1/assets/items?client_version=10&language=english"
        self.key = "/v1/builds?build_id=55&only_latest=true"
        self.public = dict(hero_build_id=55, hero_id=1, version=6, author_account_id=777,
                           details={"mod_categories": [{"mods": [dict(ability_id=20, imbue_target_ability_id=11)]}]})
        self.data = {self.versions: [10], self.heroes: [hero], self.items: skills + [self.item],
                     self.key: [{"hero_build": dict(self.public, hero_id=2, version=9)},
                                {"hero_build": self.public}]}
        self.calls = []

        def get(path, limit):
            self.calls.append(path)
            return json.dumps(self.data[path]).encode()

        mock = patch.object(build.api, "get_json", side_effect=get)
        self.get = mock.start()
        self.addCleanup(mock.stop)

    def invoke(self, fetch=True, *, ok=True, content=None, inspect=None, guide=None):
        self.calls.clear()
        self.file.write_text(content if content is not None else json.dumps(self.plan), encoding="utf-8")
        request = [str(self.file)] if inspect is None else ["--imbues", inspect]
        argv = ["build", str(self.topic), *request] + (["--fetch"] if fetch else [])
        if guide is not None:
            argv.extend(["--guide-file", guide])
        output = io.StringIO()
        with patch.object(sys, "argv", argv), contextlib.redirect_stdout(output):
            result = build.main()
        self.assertEqual(result, 0 if ok else 1, output.getvalue())
        self.assertNotIn("Private", output.getvalue())
        report = json.loads(output.getvalue())
        self.assertEqual(report["requests"], len(self.calls))
        if not ok:
            self.assertNotIn("code_file", report)
            self.assertNotIn("guide_file", report)
        return report

    def add_cooldown_modifier(self):
        bonus = dict(value="18", postfix="%", provided_property_type="MODIFIER_VALUE_COOLDOWN_REDUCTION_PERCENTAGE")
        self.item.update(id=380806748, name="Compress Cooldown", activation="passive", imbue="imbue_modifier_value",
                         properties={"CooldownReduction": bonus})
        field = dict(value="12", postfix="s", scale_function=dict(
            class_name="scale_function_single_stat", specific_stat_scale_type="ETechCooldown"))
        skills = self.data[self.items]
        skills[1].update(description={"desc": "<b>Two</b> tools"},
                         properties={"AbilityCooldown": dict(field, label="Cooldown", street_brawl_value="8"),
                                     "AbilityCooldownBetweenCharge": dict(value="7", postfix="s")})
        skills[2]["properties"] = {"AbilityCooldown": dict(field, conditional=True)}

    def test_inspect_then_generate_from_the_same_three_catalogs(self):
        self.add_cooldown_modifier()
        self.assertEqual(self.invoke(False, inspect="Hero", ok=False)["error"], "offline_miss")
        result = self.invoke(inspect="Hero", content="not a plan")
        self.assertEqual(self.calls, [self.versions, self.heroes, self.items])
        self.assertNotIn("code_file", result)
        self.assertFalse(list(self.topic.glob("*.txt")))
        self.assertEqual(result["items"], {"Compress Cooldown": dict(cost=100, percent={"CooldownReduction": 18})})
        first, second, third, last = result["signatures"]
        self.assertFalse(first["options"] or third["options"] or last["options"])
        self.assertEqual(result["mode"], "standard")
        option = dict(item="Compress Cooldown", base=12, unit="s", label="Cooldown")
        self.assertEqual(second, dict(slot=2, ability_id=12, ability="Spell", description="Two tools",
                                      options={"AbilityCooldown": option}, other_fields={"AbilityCooldownBetweenCharge": "7s"}))
        prop, option = next(iter(second["options"].items()))
        spec = dict(name=option["item"], slot=second["slot"], property=prop)
        self.plan["client"] = result["client"]
        self.plan["groups"][0]["items"] = [spec]
        spec["slot"] = 3
        self.invoke(False, ok=False)
        self.assertFalse(list(self.topic.glob("*.txt")))
        spec["slot"] = 2
        spec["note"] = "manual"
        self.invoke(False, ok=False)
        self.assertFalse(list(self.topic.glob("*.txt")))
        del spec["note"]
        created = self.invoke(False)
        self.assertEqual(self.calls, [])
        groups = [dict(name="Core", items=[dict(id=self.item["id"], target=12, note="→ 2")])]
        expected = build.build_code.encode(1, self.plan["name"], groups, [11, 12, 13, 14])
        self.assertEqual((self.topic / created["code_file"]).read_bytes(), expected.encode("ascii"))
        self.assertEqual(created["imbues"][spec["name"]]["ability_id"], second["ability_id"])

    def test_reject_invalid_proposals_before_fetch(self):
        self.invoke(inspect=" ", ok=False)
        self.assertEqual(self.calls, [])
        spec = dict(name="Compress Cooldown", slot=1, property="AbilityCooldown")
        self.plan["groups"][0]["items"] = [dict(spec, slot=True)]
        self.invoke(ok=False)
        self.assertEqual(self.calls, [])
        self.plan.update(build=55, version=6)
        for incomplete in (dict(name=spec["name"], slot=1), dict(name=spec["name"], property=spec["property"])):
            self.plan["groups"][0]["items"] = [incomplete]
            self.invoke(ok=False)
            self.assertEqual(self.calls, [])
        self.assertFalse(self.topic.exists())

    def test_public_retarget_and_inheritance_use_the_same_cached_catalogs(self):
        self.add_cooldown_modifier()
        skills = self.data[self.items]
        skills[0]["properties"] = skills[1]["properties"]
        skills[0]["name"], skills[1]["name"] = "First", "Second"
        self.data[self.items].extend([
            dict(self.item, id=21, name="Active", class_name="active", imbue="imbue_active",
                 is_active_item=True, activation="active"),
            dict(self.item, id=22, name="Ordinary", class_name="ordinary", imbue=None),
        ])
        self.public["details"]["mod_categories"] = [
            dict(mods=[dict(ability_id=21, imbue_target_ability_id=14)]),
            dict(mods=[dict(ability_id=22), dict(ability_id=self.item["id"], imbue_target_ability_id=11)]),
        ]
        self.plan.update(build=55, version=6)
        spec = dict(name=self.item["name"], slot=2, property="AbilityCooldown")
        ordinary = dict(name="Ordinary", note="Buy first")
        group = self.plan["groups"][0]
        for invalid, active in (
            (dict(spec, slot=1), "Active"),
            (dict(spec, slot=3), "Active"),
            (dict(spec, property="AbilityCooldownBetweenCharge"), "Active"),
            (dict(spec, note="manual"), "Active"),
            (spec, dict(name="Active", note="manual")),
        ):
            with self.subTest(invalid=invalid, active=active):
                group["items"] = [invalid, active, ordinary]
                self.invoke(ok=False)
                self.assertFalse(list(self.topic.glob("*.txt")))
        self.assertEqual([call.args[0] for call in self.get.call_args_list],
                         [self.versions, self.heroes, self.key, self.items])
        group["items"] = [spec, "Active", ordinary]
        report = self.invoke()
        self.assertEqual(self.calls, [])
        self.assertEqual(report["imbues"], {
            self.item["name"]: dict(slot=2, ability="Second", ability_id=12, basis="proposed",
                                    property="AbilityCooldown", base=12, unit="s", modifiers={"CooldownReduction": 18},
                                    original=dict(slot=1, ability="First", ability_id=11, group=2, item=2)),
            "Active": dict(slot=4, ability="Spell", ability_id=14, group=1, item=1),
        })
        groups = [dict(name="Core", items=[dict(id=self.item["id"], target=12, note="→ 2"),
                                           dict(id=21, target=14, note="→ 4"), dict(id=22, note="Buy first")])]
        expected = build.build_code.encode(1, self.plan["name"], groups, [11, 12, 13, 14])
        self.assertEqual((self.topic / report["code_file"]).read_bytes(), expected.encode("ascii"))
        self.assertEqual(self.invoke(False), report)
        self.assertEqual(self.calls, [])

    def test_guide_requires_routes_and_a_plan_before_fetch(self):
        self.invoke(guide="ja", ok=False)
        self.assertFalse(self.calls)
        self.plan["routes"] = [["A"]]
        self.invoke(guide="en", inspect="Hero", ok=False)
        self.assertFalse(self.calls)

    def test_invalid_routes_fail_before_cache_or_fetch_with_or_without_guide(self):
        self.plan["groups"][0]["items"] = ["A", {"name": "B"}]
        invalid = ([], "A", [["A"]] * 9, [[]], ["A"], [["A"], []], [[None]],
                   [["unknown"]], [["A", "a"]], [["A", "B", "A"]])
        for routes in invalid:
            self.plan["routes"] = routes
            for guide in (None, "en"):
                with self.subTest(routes=routes, guide=guide):
                    online = self.invoke(guide=guide, ok=False)
                    self.assertEqual(online["sources"], [])
                    self.assertFalse(self.calls)
                    self.assertEqual(self.invoke(False, guide=guide, ok=False), online)
                    self.assertFalse(self.topic.exists())

    def test_list_prices_without_routes_and_eight_independent_routes(self):
        self.plan["groups"][0]["items"] = [{"name": "a"}]
        report = self.invoke()
        self.assertEqual(report["list_prices"], {"A": 100})
        self.assertEqual(report["purchases"], [])
        self.assertNotIn("guide_file", report)
        self.plan["routes"] = [["A"], ["a"]] * 4
        guided = self.invoke(False, guide="ja")
        self.assertEqual(guided["purchases"], [[dict(name="A", pay=100, total=100)]] * 8)
        self.assertEqual(guided["code_file"], report["code_file"])

    def test_guide_is_opt_in_and_tracks_payments_and_order_independently_of_code(self):
        self.data[self.items].extend([
            dict(self.item, id=21, name="B", class_name="b"),
            dict(self.item, id=22, name="Mix", class_name="mix", item_tier=2, cost=1500,
                 component_items=["u", "b"]),
        ])
        self.plan["groups"][0]["items"] = ["A", "B", "Mix"]
        self.plan["routes"] = [["A", "B", "Mix"], ["Mix"]]
        normal = self.invoke()
        self.assertEqual(self.calls, [self.versions, self.heroes, self.items])
        self.assertNotIn("guide_file", normal)
        self.assertEqual({p.name for p in self.topic.glob("*.txt")},
                         {normal["code_file"], normal["description_file"]})
        code = self.topic / normal["code_file"]
        original = code.read_bytes()
        cached = self.invoke(False)
        self.assertEqual(cached["purchases"][-1], [dict(name="Mix", pay=1500, total=1500)])
        guides = {}
        for language, title, uses in (("ja", "購入ガイド", "消費"), ("en", "Purchase guide", "Uses")):
            with self.subTest(language=language):
                report = self.invoke(False, guide=language)
                self.assertEqual(report, cached | {"guide_file": report["guide_file"]})
                guides[language] = report["guide_file"]
                path = self.topic / report["guide_file"]
                lines = path.read_text(encoding="utf-8").splitlines()
                self.assertIn(title, lines[0])
                self.assertIn(code.name, lines[1])
                self.assertIn("03  Mix  +1,300 / 1,500", lines)
                self.assertIn(f"    {uses}  A + B", lines)
                self.assertIn("01  Mix  +1,500 / 1,500", lines)
                self.assertEqual(self.invoke(False, guide=language), report)
                self.assertFalse(self.calls)
        self.plan["routes"][0] = ["B", "A", "Mix"]
        changed = self.invoke(False, guide="en")
        self.assertEqual(changed["code_file"], code.name)
        self.assertEqual(code.read_bytes(), original)
        self.assertNotEqual(changed["guide_file"], guides["en"])
        self.assertIn("01  B  +100 / 100", (self.topic / changed["guide_file"]).read_text(encoding="utf-8"))
        self.assertFalse(self.calls)
        self.plan["routes"] = [["Mix"]]
        self.assertNotIn("guide_file", self.invoke(False))
        self.assertEqual({p.name for p in self.topic.glob("guide-*.txt")},
                         {*guides.values(), changed["guide_file"]})

    def test_guide_shows_final_and_original_targets_only_on_the_purchased_component(self):
        self.add_cooldown_modifier()
        skills = self.data[self.items]
        skills[0]["name"], skills[1]["name"] = "First", "Second"
        skills[0]["properties"] = skills[1]["properties"]
        self.public["details"]["mod_categories"][0]["mods"][0]["ability_id"] = self.item["id"]
        skills.extend([
            dict(self.item, id=21, name="Mix", class_name="mix", imbue=None, item_tier=2,
                 cost=500, component_items=["u"]),
            dict(self.item, id=22, name="Unused", class_name="unused", imbue=None),
        ])
        spec = dict(name=self.item["name"], slot=2, property="AbilityCooldown")
        self.plan["groups"][0]["items"] = [spec, "Mix", "Unused"]
        self.plan.update(build=55, version=6, routes=[[spec["name"], "Mix"], ["Mix"]],
                         unlocks=[2, 1, 3, 4], upgrades=[4, 1, 2, 3] * 3)
        report = self.invoke(guide="en")
        guide = (self.topic / report["guide_file"]).read_text(encoding="utf-8")
        self.assertEqual(guide.count("2 → 1 → 3 → 4"), 1)
        self.assertEqual(guide.count("4 → 1 → 2 → 3 → 4 → 1 → 2 → 3 → 4 → 1 → 2 → 3"), 1)
        self.assertNotIn("Unused", guide)
        lines = guide.splitlines()
        target, = [i for i, line in enumerate(lines) if line.startswith("    Imbue")]
        self.assertIn("Compress Cooldown", lines[target - 1])
        self.assertEqual(lines[target], "    Imbue  2  Second  (was 1  First)")
        self.assertIn("    Uses  Compress Cooldown", guide)

    def test_unsafe_catalog_name_blocks_all_artifacts_before_writing(self):
        self.plan.update(build=55, version=6, routes=[["A"]])
        self.item["imbue"] = "imbue_active"
        self.data[self.items][0]["name"] = "Spell\nInjected"
        with patch.object(build, "artifact", wraps=build.artifact) as write:
            self.invoke(guide="ja", ok=False)
            write.assert_not_called()
        self.assertFalse(list(self.topic.glob("*.txt")))
        self.assertIn("code_file", self.invoke(False))

    def test_guide_conflict_preserves_existing_file_and_reports_no_success(self):
        self.plan["routes"] = [["A"]]
        path = self.topic / self.invoke(guide="ja")["guide_file"]
        path.write_bytes(b"unrelated")
        self.invoke(False, guide="ja", ok=False)
        self.assertEqual(path.read_bytes(), b"unrelated")

    def test_offline_first_fetch_reuse_and_conflict(self):
        self.assertEqual(self.invoke(False, ok=False)["error"], "offline_miss")
        self.assertFalse(self.topic.exists())
        report = self.invoke()
        self.assertEqual(self.calls, [self.versions, self.heroes, self.items])
        code = self.topic / report["code_file"]
        self.assertTrue(code.read_bytes().startswith(b"KLUv"))
        self.assertEqual((self.topic / report["description_file"]).read_text(encoding="utf-8"), "手順")
        self.assertEqual(self.invoke(False)["code_file"], code.name)
        self.assertEqual(self.calls, [])
        code.write_bytes(b"unrelated")
        self.invoke(False, ok=False)
        self.assertEqual(code.read_bytes(), b"unrelated")

    @unittest.skipUnless(os.name == "posix", "POSIX permission bits")
    def test_new_topic_and_both_outputs_are_owner_only(self):
        old = os.umask(0o022)
        try:
            report = self.invoke()
        finally:
            os.umask(old)
        self.assertEqual(stat.S_IMODE(self.topic.stat().st_mode), 0o700)
        for key in ("code_file", "description_file"):
            path = self.topic / report[key]
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)

    def test_write_and_close_failures_leave_no_partial_output_and_can_retry(self):
        new_temp = tempfile.NamedTemporaryFile
        for operation in ("write", "close"):
            with self.subTest(operation=operation):
                folder = self.topic / operation
                folder.mkdir(parents=True)

                def interrupted(**kwargs):
                    out = new_temp(**kwargs)
                    write = out.write

                    def fail(*args):
                        if args:
                            write(args[0][:1])
                        raise OSError("disk full")

                    setattr(out, operation, fail)
                    return out

                with patch.object(tempfile, "NamedTemporaryFile", interrupted), self.assertRaises(OSError):
                    build.artifact(folder, "build", b"complete")
                self.assertEqual(list(folder.iterdir()), [])
                name = build.artifact(folder, "build", b"complete")
                self.assertEqual((folder / name).read_bytes(), b"complete")

    def test_concurrent_output_is_never_overwritten_or_removed(self):
        self.topic.mkdir()
        operation = "rename" if os.name == "nt" else "link"
        publish = getattr(os, operation)

        def race(src, dest):
            self.assertEqual(Path(src).read_bytes(), b"draft")
            dest.write_bytes(b"other")
            publish(src, dest)

        with patch.object(os, operation, race), self.assertRaisesRegex(OSError, "output conflict"):
            build.artifact(self.topic, "description", b"draft")
        remaining, = self.topic.iterdir()
        self.assertEqual(remaining.read_bytes(), b"other")

    def test_same_id_on_two_heroes_refresh_changed_revision(self):
        self.plan.update(build=55, version=6)
        self.item["imbue"] = "imbue_active"
        report = self.invoke()
        self.assertEqual(self.calls, [self.versions, self.heroes, self.key, self.items])
        self.assertEqual(report["imbues"]["A"]["ability_id"], 11)
        self.assertEqual(report["version"], 6)
        self.plan["version"] = self.public["version"] = 7
        self.invoke(False, ok=False)
        self.assertEqual(self.calls, [])
        self.assertEqual(self.invoke()["version"], 7)
        self.assertEqual(self.calls, [self.key])
        self.plan["version"] = 8
        self.assertIn("revision", self.invoke(ok=False)["error"])
        self.assertEqual(self.calls, [self.key])

    def test_ambiguous_hero_or_wrong_public_id(self):
        self.plan.update(build=55, version=6)
        self.data[self.key][0]["hero_build"]["hero_id"] = 1
        self.assertIn("one public build", self.invoke(ok=False)["error"])
        self.plan["version"] = 8
        self.public["hero_build_id"] = 99
        self.assertEqual(self.invoke(ok=False)["error"], "invalid_public_data")
        self.assertFalse(list(self.topic.glob("*.txt")))

    def test_match_and_build_share_only_versions_and_heroes(self):
        self.data[self.heroes].append(dict(id=2, name="Old Hero", disabled=True))
        report = dict(requests=0, sources=[])
        self.assertEqual(asset_catalog.hero_names(self.topic.resolve(), True, report), {1: "Hero", 2: "Old Hero"})
        self.assertEqual(self.calls, [self.versions, self.heroes])
        build_report = self.invoke()
        self.assertEqual(self.calls, [self.items])
        self.assertEqual(build_report["client"], report["client"])
        self.assertEqual(build_report["sources"][:2], [source | {"source": "cache"} for source in report["sources"]])

        cached = dict(requests=0, sources=[])
        asset_catalog.hero_names(self.topic.resolve(), False, cached)
        self.assertEqual(cached["sources"], build_report["sources"][:2])
        self.assertEqual(cached["requests"], 0)

    def test_match_name_checks_do_not_change_build_selection(self):
        self.data[self.heroes].append(dict(id=2, name="Unrelated\nName"))
        self.assertEqual(self.invoke()["hero_id"], 1)
        with self.assertRaisesRegex(build.api.Failure, "offline_miss"):
            asset_catalog.hero_names(self.topic.resolve(), False, dict(requests=0, sources=[]))
        self.assertEqual(self.invoke(False)["hero_id"], 1)

    def test_snapshot_corruption_expiry_and_version_refresh(self):
        self.invoke()
        path = next(p for p in (self.topic / "build-v1").glob("*.snapshot") if self.items.encode() in p.read_bytes())
        path.write_bytes(path.read_bytes() + b" ")
        self.invoke(False, ok=False)
        self.invoke()
        self.assertEqual(self.calls, [self.items])
        self.plan["client"] = 11
        self.invoke(ok=False)
        self.assertEqual(self.calls, [self.versions])
        self.plan["client"] = 10
        with patch.object(asset_catalog.time, "time", return_value=asset_catalog.time.time() + 901):
            self.invoke()
            self.assertEqual(self.calls, [self.versions])

    def test_do_not_follow_linked_cache_or_output(self):
        self.topic.mkdir()
        other = self.file.parent / "outside"
        other.mkdir()
        cache = self.topic / "build-v1"
        try:
            cache.symlink_to(other, target_is_directory=True)
        except OSError:
            self.skipTest("symlink creation is unavailable")
        self.invoke(ok=False)
        self.assertFalse(self.calls)
        self.assertFalse(list(other.iterdir()))
        cache.unlink()
        code = self.topic / self.invoke()["code_file"]
        code.unlink()
        code.symlink_to(other / "unrelated")
        self.invoke(False, ok=False)
        self.assertFalse(list(other.iterdir()))

    def test_private_plan_and_io_failures(self):
        for content in ('{"hero":1,"hero":2}', '{"client":NaN}', 'x' * 65537, json.dumps(self.plan | {"url": "x"})):
            self.invoke(ok=False, content=content)
            self.assertFalse(self.calls)
        self.topic = build.api.SKILL
        self.invoke(ok=False)
        self.assertFalse(self.calls)
        self.topic = self.file.parent / "other"

        def timeout(path, limit):
            self.calls.append(path)
            raise build.api.Failure("timeout")

        self.get.side_effect = timeout
        self.assertEqual(self.invoke(ok=False)["error"], "timeout")
        self.assertFalse(list(self.topic.glob("*.txt")))


if __name__ == "__main__":
    unittest.main()
