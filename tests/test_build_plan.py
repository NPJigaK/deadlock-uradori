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


class PlanTestCase(unittest.TestCase):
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
                         groups=[dict(name="Core", items=["echo"])])
        self.mod = dict(ability_id=25, imbue_target_ability_id=12, annotation="Old")

    def resolve(self, plan, src=None):
        build_plan.validate(plan)
        return build_plan.resolve(plan, self.hero, self.skills + self.items, src)


class BuildPlanTests(PlanTestCase):
    def test_only_unique_target_is_inherited(self):
        groups, skills, info = self.resolve(self.plan, source(self.mod))
        self.assertEqual(skills, [11, 12, 13, 14])
        self.assertEqual(groups, [dict(name="Core", items=[dict(id=25, note="→ 2", target=12)])])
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


def scaled(value, unit, stat):
    return dict(value=value, postfix=unit, scale_function=dict(
        class_name="scale_function_single_stat", specific_stat_scale_type=stat))


def bonus(value, kind):
    return dict(value=value, postfix="%", provided_property_type="MODIFIER_VALUE_" + kind)


def modifier(key, name, cost, **properties):
    return item(key, name, cost, activation="passive", imbue="imbue_modifier_value", properties=properties)


class ProposedImbueTests(PlanTestCase):
    def setUp(self):
        super().setUp()
        self.skills[0]["properties"] = {"Radius": scaled("9m", "m", "ETechRadius")}
        self.skills[1]["properties"] = {"AbilityDuration": scaled("3.5", "s", "ETechDuration")}
        self.skills[2]["properties"] = {"AbilityCooldown": scaled(12, "s", "ETechCooldown")}
        self.skills[3]["properties"] = {"AbilityCastRange": scaled("20m", "m", "ETechRange")}
        self.expansion = modifier(754480263, "Mystic Expansion", 800,
                                  TechRadiusMultiplier=bonus("20", "TECH_RADIUS_PERCENT"),
                                  TechRangeMultiplier=bonus("20", "TECH_RANGE_PERCENT"))
        self.cooldown = modifier(380806748, "Compress Cooldown", 1600,
                                 CooldownReduction=bonus("18", "COOLDOWN_REDUCTION_PERCENTAGE"))
        duration = modifier(2951612397, "Duration Extender", 1600,
                            BonusAbilityDurationPercent=bonus("22", "BONUS_ABILITY_DURATION_PERCENTAGE"))
        self.items.extend([self.expansion, duration, self.cooldown])
        self.spec = dict(name="Compress Cooldown", slot=3, property="AbilityCooldown")

    def draft(self, *specs):
        return dict(hero="Hero", name="Draft", groups=[dict(name="Core", items=list(specs))])

    def test_three_proposals_resolve_to_signature_ids_and_catalog_evidence(self):
        plan = self.draft(dict(name="mystic expansion", slot=1, property="Radius"),
                          dict(name="Duration Extender", slot=2, property="AbilityDuration"),
                          self.spec, dict(name="A", note="Save for the next purchase"))
        groups, _, info = self.resolve(plan)
        self.assertEqual(groups[0]["items"], [dict(id=754480263, target=11, note="→ 1"),
                                               dict(id=2951612397, target=12, note="→ 2"),
                                               dict(id=380806748, target=13, note="→ 3"),
                                               dict(id=21, note="Save for the next purchase")])
        self.assertEqual(info["imbues"], {
            "Mystic Expansion": dict(slot=1, ability="Skill", ability_id=11, basis="proposed",
                                     property="Radius", base=9, unit="m", modifiers={"TechRadiusMultiplier": 20}),
            "Duration Extender": dict(slot=2, ability="Skill", ability_id=12, basis="proposed",
                                      property="AbilityDuration", base=3.5, unit="s",
                                      modifiers={"BonusAbilityDurationPercent": 22}),
            "Compress Cooldown": dict(slot=3, ability="Skill", ability_id=13, basis="proposed",
                                      property="AbilityCooldown", base=12, unit="s",
                                      modifiers={"CooldownReduction": 18})})

    def test_distance_uses_scaling_and_requires_a_listed_secondary_radius(self):
        spec = dict(name="Mystic Expansion", slot=4, property="AbilityCastRange")
        skill = self.skills[3]
        cast_range = skill["properties"]["AbilityCastRange"]
        cast_range["display_units"] = "EDisplayUnit_Meters"
        link = self.resolve(self.draft(spec))[2]["imbues"]["Mystic Expansion"]
        self.assertEqual((link["ability_id"], link["modifiers"]), (14, {"TechRangeMultiplier": 20}))
        cast_range["scale_function"]["specific_stat_scale_type"] = "ETechRadius"
        link = self.resolve(self.draft(spec))[2]["imbues"]["Mystic Expansion"]
        self.assertEqual(link["modifiers"], {"TechRadiusMultiplier": 20})
        for fields in (dict(value="20"), dict(value=20), dict(display_units="EDisplayUnit_Seconds")):
            skill["properties"]["AbilityCastRange"] = cast_range | fields
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                self.resolve(self.draft(spec))
        skill["properties"]["ImpactRadius"] = dict(
            value="4m", postfix="m", scale_function=dict(class_name="scale_function_tech_range"))
        plan = self.draft(dict(spec, property="ImpactRadius"))
        with self.assertRaises(ValueError):
            self.resolve(plan)
        section = dict(basic_properties=["ImpactRadius"], property_upgrade_required="BlastUpgrade")
        skill["tooltip_details"] = dict(info_sections=[section])
        with self.assertRaises(ValueError):
            self.resolve(plan)
        del section["property_upgrade_required"]
        link = self.resolve(plan)[2]["imbues"]["Mystic Expansion"]
        self.assertEqual(link["modifiers"], {"TechRangeMultiplier": 20, "TechRadiusMultiplier": 20})
        self.expansion["properties"]["TechRadiusMultiplier"]["value"] = "10"
        with self.assertRaises(ValueError):
            self.resolve(plan)

    def test_preview_separates_secondary_timers_and_omits_ambiguous_items(self):
        self.skills[1]["properties"].update(FuseTime=dict(value="3.5", postfix="s"),
                                            FlagDuration=dict(value="12", postfix="s"))
        self.items.append(dict(self.cooldown, id=123, class_name="other"))
        result = build_plan.imbue_options(self.hero, self.skills + self.items)
        _, second, third, _ = result["signatures"]
        self.assertEqual(set(second["options"]), {"AbilityDuration"})
        self.assertEqual(second["other_fields"], {"FuseTime": "3.5s", "FlagDuration": "12s"})
        self.assertNotIn("Compress Cooldown", result["items"])
        self.assertNotIn("AbilityCooldown", third["options"])
        with self.assertRaises(ValueError):
            self.resolve(self.draft(self.spec))

    def test_proposals_require_both_fields_and_exclude_external_ids(self):
        for spec in (dict(name="Compress Cooldown", slot=3),
                     dict(name="Compress Cooldown", property="AbilityCooldown"),
                     dict(self.spec, property=" "), dict(self.spec, property=13),
                     dict(self.spec, id=380806748), dict(self.spec, ability_id=13),
                     dict(self.spec, target=13), dict(self.spec, imbue_target_ability_id=13)):
            with self.subTest(spec=spec), self.assertRaises(ValueError):
                self.resolve(self.draft(spec))
        for slot in (True, 0, 5, 3.0, "3", None):
            with self.subTest(slot=slot), self.assertRaises(ValueError):
                self.resolve(self.draft(dict(self.spec, slot=slot)))
        src = source(dict(ability_id=380806748, imbue_target_ability_id=12))
        with self.assertRaises(ValueError):
            self.resolve(self.draft(self.spec), src)
        with self.assertRaises(ValueError):
            self.resolve(self.draft("Compress Cooldown"))
        _, _, info = self.resolve(dict(self.draft("Compress Cooldown"), build=2, version=3), src)
        self.assertEqual(info["imbues"]["Compress Cooldown"], dict(
            slot=2, ability="Skill", ability_id=12, group=2, item=1))

    def test_changes_follow_item_ids_not_the_new_group_or_position(self):
        src = source(self.mod, dict(ability_id=380806748, imbue_target_ability_id=11),
                     dict(ability_id=754480263, imbue_target_ability_id=14),
                     dict(ability_id=2951612397, imbue_target_ability_id=13))
        plan = self.draft(self.spec, dict(name="Duration Extender", slot=2, property="AbilityDuration"),
                          "Echo", dict(name="Mystic Expansion", slot=1, property="Radius"))
        groups, _, info = self.resolve(dict(plan, build=2, version=3), src)
        self.assertEqual([m["target"] for m in groups[0]["items"]], [13, 12, 12, 11])
        self.assertEqual([m["note"] for m in groups[0]["items"]], ["→ 3", "→ 2", "→ 2", "→ 1"])
        for name, pos, slot in (("Compress Cooldown", 2, 1), ("Duration Extender", 4, 3),
                                ("Mystic Expansion", 3, 4)):
            link = info["imbues"][name]
            self.assertEqual(link["original"], dict(group=2, item=pos, slot=slot,
                                                     ability="Skill", ability_id=10 + slot))
            self.assertEqual(link["basis"], "proposed")
        self.assertNotIn("original", info["imbues"]["Echo"])

    def test_change_needs_both_a_valid_source_and_a_valid_new_target(self):
        original = dict(ability_id=380806748, imbue_target_ability_id=11)
        change = dict(self.draft(self.spec), build=2, version=3)
        for src in (source(), source(original, original), source(dict(ability_id=380806748)),
                    source(dict(original, imbue_target_ability_id=71)), source(original, version=4),
                    source(original, hero_id=2), source(dict(original, imbue_target_ability_id=13))):
            with self.subTest(src=src), self.assertRaises(ValueError):
                self.resolve(change, src)
        for spec in (dict(self.spec, name="Echo"), dict(self.spec, name="A"), dict(self.spec, slot=2),
                     dict(self.spec, property="ChargeInterval")):
            with self.subTest(spec=spec), self.assertRaises(ValueError):
                self.resolve(dict(self.draft(spec), build=2, version=3), source(original, self.mod))
        self.skills[2]["properties"]["AbilityCooldown"]["postfix"] = "m"
        with self.assertRaises(ValueError):
            self.resolve(change, source(original))

    def test_handwritten_target_notes_never_compete_with_the_resolved_slot(self):
        src = source(self.mod, dict(ability_id=380806748, imbue_target_ability_id=11))
        for spec, public in ((dict(name="Echo", note="Original"), True),
                             (dict(name="Compress Cooldown", note="4番に付与"), True),
                             (dict(self.spec, note="→ 3"), True), (dict(self.spec, note="Slot 1"), False)):
            plan = self.draft(spec)
            if public:
                plan.update(build=2, version=3)
            with self.subTest(spec=spec), self.assertRaisesRegex(ValueError, "group 1, item 1: omit note"):
                self.resolve(plan, src if public else None)

    def test_missing_modifier_type_cannot_turn_a_public_imbue_into_an_ordinary_item(self):
        del self.cooldown["imbue"]
        for src in (source(), source(dict(ability_id=380806748, imbue_target_ability_id=0))):
            for spec in ("Compress Cooldown", self.spec):
                with self.subTest(spec=spec, src=src), self.assertRaisesRegex(ValueError, "missing modifier"):
                    self.resolve(dict(self.draft(spec), build=2, version=3), src)

    def test_missing_imbue_type_is_detected_by_id_or_case_insensitive_name(self):
        del self.cooldown["imbue"]
        for key, name in ((380806748, "Compress cooldown"), (380806748, "Renamed"),
                          (33, "Compress cooldown")):
            self.cooldown.update(id=key, name=name)
            plan = self.draft(name.title())
            for src in (None, source(), source(dict(ability_id=key)),
                        source(dict(ability_id=key, imbue_target_ability_id=0))):
                with self.subTest(key=key, name=name, src=src), self.assertRaisesRegex(
                        ValueError, "group 1, item 1: missing modifier imbue type"):
                    if src is None:
                        self.resolve(plan)
                    else:
                        self.resolve(dict(plan, build=2, version=3), src)

    def test_rejects_wrong_item_or_effect_and_unsupported_scaling(self):
        for name in ("A", "Echo", "Duration Extender", "Mystic Expansion"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.resolve(self.draft(dict(self.spec, name=name)))
        properties = self.skills[2]["properties"]
        properties["ChargeInterval"] = properties["AbilityCooldown"]
        for field in ("ChargeInterval", "abilitycooldown", "AbilityDuration"):
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.resolve(self.draft(dict(self.spec, property=field)))
        plan = self.draft(self.spec)
        original = self.cooldown.copy()
        for fields in (dict(id=33), dict(name="Other"), dict(activation="active"), dict(is_active_item=True),
                       dict(imbue="imbue_active"), dict(properties={})):
            self.cooldown.update(fields)
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                self.resolve(self.draft(dict(self.spec, name=self.cooldown["name"])))
            self.cooldown.update(original)
        effects = self.cooldown["properties"]
        effect = effects["CooldownReduction"]
        for kind in (None, "MODIFIER_VALUE_BONUS_ABILITY_DURATION_PERCENTAGE"):
            effects["CooldownReduction"] = dict(effect, provided_property_type=kind)
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                self.resolve(plan)
        effects["CooldownReduction"] = dict(effect, scale_function={"stat_scale": 1})
        with self.assertRaises(ValueError):
            self.resolve(plan)
        effects["CooldownReduction"] = effect
        scale = properties["AbilityCooldown"]["scale_function"]
        for invalid in (None, {}, dict(scale, stat_scale=0), dict(scale, scaling_stats=["ETechPower"]),
                        dict(scale, specific_stat_scale_type="ETechDuration")):
            properties["AbilityCooldown"]["scale_function"] = invalid
            with self.subTest(scale=invalid), self.assertRaises(ValueError):
                self.resolve(plan)

    def test_rejects_missing_conditional_or_invalid_values_on_either_side(self):
        plan = self.draft(self.spec)
        for properties, key in ((self.skills[2]["properties"], "AbilityCooldown"),
                                (self.cooldown["properties"], "CooldownReduction")):
            original = properties[key]
            for fields in (dict(value=True), dict(value=0), dict(value=-1), dict(value=float("inf")),
                           dict(value=float("nan")), dict(value="1m"), dict(postfix="m"),
                           dict(conditional=True), dict(required_upgrade_bits=["TRAINED"]),
                           dict(usage_flags=["ON_USE"]), dict(negative_attribute=True)):
                properties[key] = original | fields
                with self.subTest(fields=fields, key=key), self.assertRaises(ValueError):
                    self.resolve(plan)
            for missing in ("value", "postfix"):
                properties[key] = original.copy()
                del properties[key][missing]
                with self.subTest(missing=missing, key=key), self.assertRaises(ValueError):
                    self.resolve(plan)
            properties[key] = original


if __name__ == "__main__":
    unittest.main()
