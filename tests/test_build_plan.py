# SPDX-License-Identifier: PolyForm-Strict-1.0.0
"""Offline plan resolution and purchase checks with synthetic catalogs."""

from pathlib import Path
import sys
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / "skills/deadlock-uradori/scripts"
sys.path.insert(0, str(SCRIPTS))
import build_plan


def item(key, name, cost, *parts, **fields):
    return dict(id=key, name=name, class_name=name.lower(), type="upgrade", shopable=True,
                item_tier=1, cost=cost, is_active_item=False, component_items=list(parts)) | fields


def source(*mods, **fields):
    categories = [{"mods": [{"ability_id": 21}]}, {"mods": list(mods)}]
    return dict(hero_id=1, hero_build_id=2, version=3, details={"mod_categories": categories}) | fields


class BuildPlanTests(unittest.TestCase):
    def setUp(self):
        self.hero = dict(id=1, name="Hero", items={f"signature{i}": f"skill{i}" for i in range(1, 5)})
        self.skills = [dict(id=10 + i, name="Skill", type="ability", class_name=f"skill{i}",
                            hero=1, heroes=[1], ability_type="ultimate" if i == 4 else "signature")
                       for i in range(1, 5)]
        self.items = [item(21, "A", 100), item(22, "B", 200),
                      item(23, "Mix", 500, "a", "b", item_tier=2),
                      item(24, "Final", 800, "mix", item_tier=3),
                      item(25, "Echo", 300, imbue="imbue_active_non_ult")]
        self.plan = dict(hero="Hero", name="Draft", build=2, version=3,
                         groups=[dict(name="Core", items=[dict(name="echo", note="New")])])
        self.mod = dict(ability_id=25, imbue_target_ability_id=12, annotation="Old")

    def resolve(self, plan, src=None):
        build_plan.validate(plan)
        return build_plan.resolve(plan, self.hero, self.skills + self.items, src)

    def test_only_unique_target_is_inherited(self):
        groups, skills, info = self.resolve(self.plan, source(self.mod))
        self.assertEqual(skills, [11, 12, 13, 14])
        self.assertEqual(groups, [dict(name="Core", items=[dict(id=25, note="New", target=12)])])
        self.assertEqual(info["imbues"], {"Echo": dict(slot=2, ability="Skill", ability_id=12,
                                                        group=2, item=1)})
        for field in ("target", "imbue"):
            self.plan["groups"][0]["items"] = [dict(name="Echo", **{field: 1})]
            with self.assertRaises(ValueError):
                self.resolve(self.plan, source(self.mod))

    def test_missing_duplicate_or_mismatched_source(self):
        for src in (None, source(), source({"ability_id": 25}), source(self.mod, self.mod),
                    source(self.mod, hero_id=2), source(self.mod, hero_build_id=3),
                    source(self.mod, version=4)):
            with self.assertRaises(ValueError):
                self.resolve(self.plan, src)
        with self.assertRaises(ValueError):
            self.resolve(dict(hero="Hero", name="Draft", groups=self.plan["groups"]), source(self.mod))
        self.plan["groups"][0]["items"] = ["A"]
        with self.assertRaises(ValueError):
            self.resolve(self.plan, source(dict(self.mod, ability_id=21)))

    def test_wrong_owner_same_name_old_skill_and_ultimate(self):
        self.skills.extend([dict(self.skills[1], id=31, class_name="other", hero=2, heroes=[2]),
                            dict(self.skills[1], id=32, class_name="old")])
        for target in (None, 0, 31, 32, 14):
            with self.assertRaises(ValueError):
                self.resolve(self.plan, source(dict(self.mod, imbue_target_ability_id=target)))
        original = self.skills[1]
        for fields in (dict(hero=2), dict(heroes=[2]), dict(disabled=True), dict(name={})):
            with self.subTest(fields=fields):
                self.skills[1] = original | fields
                with self.assertRaises(ValueError):
                    self.resolve(self.plan, source(self.mod))

    def test_unavailable_or_ambiguous_item(self):
        plan = dict(hero="Hero", name="Draft", groups=[dict(name="Core", items=["A"])])
        original = self.items[0]
        for fields in (dict(disabled=True), dict(shopable=False), dict(item_tier=5),
                       dict(cost=None), dict(is_active_item=None)):
            self.items[0] = original | fields
            with self.assertRaises(ValueError):
                self.resolve(plan)
        self.items[0] = original
        with self.assertRaises(ValueError):
            self.resolve(dict(plan, groups=[dict(name="Core", items=["A", "a"])]))
        self.items.append(item(26, "a", 100, class_name="other"))
        with self.assertRaises(ValueError):
            self.resolve(plan)

    def test_no_silent_replacement_of_retired_public_item(self):
        self.items.append(item(28, "A", 100, disabled=True, shopable=False, class_name="retired"))
        self.plan["groups"][0]["items"] = ["A"]
        groups, _, _ = self.resolve(self.plan, source(self.mod))
        self.assertEqual(groups[0]["items"], [{"id": 21}])
        with self.assertRaisesRegex(ValueError, "different item"):
            self.resolve(self.plan, source(dict(ability_id=28)))

    def test_optional_branch_and_independent_ingredients(self):
        plan = dict(hero="Hero", name="Draft", groups=[
            dict(name="Core", items=["A", "B", "Mix"]),
            dict(name="Optional", optional=True, items=["Final"])])
        _, _, info = self.resolve(plan)
        self.assertEqual(info["list_prices"], {"A": 100, "B": 200, "Mix": 500, "Final": 800})
        self.assertEqual(info["purchases"], [])
        plan["routes"] = [["A", "B", "Mix"], ["A", "B", "Mix", "Final"], ["B", "Mix"], ["Final"]]
        _, _, info = self.resolve(plan)
        core, first, second, third = info["purchases"]
        self.assertEqual(core, [dict(name="A", pay=100, total=100),
                                dict(name="B", pay=200, total=300),
                                dict(name="Mix", pay=200, total=500, consumed=["A", "B"])])
        self.assertEqual(first[-1], dict(name="Final", pay=300, total=800, consumed=["Mix"]))
        self.assertEqual(second[-1], dict(name="Mix", pay=300, total=500, consumed=["B"]))
        self.assertEqual(third, [dict(name="Final", pay=800, total=800)])
        for route in (["A", "Final"], ["A", "Mix", "A"], ["B", "Unknown"]):
            with self.assertRaises(ValueError):
                self.resolve(dict(plan, routes=[route]))
        with self.assertRaises(ValueError):
            self.resolve(dict(plan, routes=[]))

    def test_direct_ingredients_take_priority_over_missing_intermediates(self):
        plan = dict(hero="Hero", name="Draft", groups=[dict(name="Core", items=["A", "B", "Mix", "Final"])],
                    routes=[["A", "Final"], ["A", "Mix", "Final"]])
        for parts in (["a", "mix"], ["mix", "a"]):
            with self.subTest(parts=parts):
                self.items[3]["component_items"] = parts
                _, _, info = self.resolve(plan)
                direct, upgraded = info["purchases"]
                self.assertEqual(direct[-1], dict(name="Final", pay=700, total=800, consumed=["A"]))
                self.assertEqual(upgraded[-1], dict(name="Final", pay=300, total=800, consumed=["Mix"]))
                with self.assertRaisesRegex(ValueError, "skipped intermediate"):
                    self.resolve(dict(plan, routes=[["A", "B", "Final"]]))

    def test_consumed_ingredient_cannot_be_credited_again(self):
        self.items[3] = item(24, "Final", 800, "a", item_tier=2)
        route = ["A", "Mix", "Final"]
        plan = dict(hero="Hero", name="Draft", groups=[dict(name="Core", items=route)], routes=[route])
        _, _, info = self.resolve(plan)
        self.assertEqual(info["purchases"][0][-1], dict(name="Final", pay=800, total=1300))

    def test_skipped_ancestors_and_broken_recipes(self):
        self.items.append(item(26, "Top", 1000, "final", item_tier=4))
        plan = dict(hero="Hero", name="Draft", groups=[dict(name="Core", items=["A", "Top"])])
        self.assertEqual(self.resolve(plan)[2]["purchases"], [])
        with self.assertRaises(ValueError):
            self.resolve(dict(plan, routes=[["A", "Top"]]))
        for parts in (["missing"], ["top"], ["a", "a"]):
            self.items[3]["component_items"] = parts
            with self.assertRaises(ValueError):
                self.resolve(dict(plan, routes=[["Top"]]))


if __name__ == "__main__":
    unittest.main()
