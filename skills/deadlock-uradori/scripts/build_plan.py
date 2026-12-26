# SPDX-License-Identifier: PolyForm-Strict-1.0.0
"""Resolve an authored plan against one catalog version and an optional public build."""

import re
from collections import Counter


def require(ok, message):
    if not ok:
        raise ValueError(message)


def positive(value):
    return type(value) is int and 0 < value < 0xffffffff


def purchase_routes(plan):
    if "routes" not in plan:
        return []
    routes = plan["routes"]
    require(isinstance(routes, list) and 1 <= len(routes) <= 8, "specify one to eight routes")
    return routes


def validate_route(route, selected):
    require(isinstance(route, list) and 1 <= len(route) <= len(selected), "invalid purchase route")
    remaining = set(selected)
    for i, name in enumerate(route, 1):
        require(isinstance(name, str) and name.casefold() in remaining,
                f"purchase {i}: unknown or repeated item")
        remaining.remove(name.casefold())


def validate(plan):
    required = {"hero", "name", "groups"}
    optional = {"client", "build", "version", "description", "unlocks", "upgrades", "notes", "routes"}
    require(isinstance(plan, dict) and required <= plan.keys() <= required | optional, "invalid plan fields")
    require(all(isinstance(plan[k], str) and plan[k].strip() for k in ("hero", "name")), "expected hero and name")
    require(("build" in plan) == ("version" in plan)
            and all(positive(plan[k]) for k in ("client", "build", "version") if k in plan),
            "use a public build ID with its revision and a separate client version")
    require(all(v is not None for v in plan.values()), "omit unused fields")
    text = plan.get("description", "")
    require(isinstance(text, str) and ("description" not in plan or text.strip())
            and text.replace("\u3000", " ").isprintable() and len(text.encode()) <= 512
            and not set(text).intersection("<>"), "invalid separate description")
    groups = plan["groups"]
    require(isinstance(groups, list) and 1 <= len(groups) <= 8, "expected 1 to 8 groups")
    selected = set()
    for i, group in enumerate(groups, 1):
        require(isinstance(group, dict) and {"name", "items"} <= group.keys()
                <= {"name", "description", "optional", "items"}
                and type(group.get("optional", False)) is bool and None not in group.values()
                and isinstance(group["items"], list) and 1 <= len(group["items"]) <= 4,
                f"invalid group {i}")
        for j, spec in enumerate(group["items"], 1):
            if isinstance(spec, dict):
                details = spec.keys() - {"name", "note"}
                require("name" in spec and None not in spec.values(), f"group {i}, item {j}: invalid item")
                if details:
                    require(details == {"slot", "property"}
                            and type(spec["slot"]) is int and 1 <= spec["slot"] <= 4
                            and isinstance(spec["property"], str) and spec["property"].strip(),
                            f"group {i}, item {j}: use slot (1-4) and property together")
                spec = spec["name"]
            require(isinstance(spec, str) and spec.strip(), f"group {i}, item {j}: expected item name")
            selected.add(spec.casefold())
    for route in purchase_routes(plan):
        validate_route(route, selected)


def catalog(doc):
    require(isinstance(doc, list) and doc and all(isinstance(x, dict) and positive(x.get("id")) for x in doc),
            "invalid catalog")
    return doc


def unique(rows, reason):
    require(len(rows) == 1, reason)
    return rows[0]


def resolve_hero(name, heroes):
    hero = unique([h for h in heroes if isinstance(h.get("name"), str)
                   and h["name"].casefold() == name.casefold()], "unknown or ambiguous hero")
    require(hero.get("player_selectable") is True and hero.get("disabled") is False
            and hero.get("development_state") == "release" and isinstance(hero.get("items"), dict)
            and sum(h["id"] == hero["id"] for h in heroes) == 1, "unavailable hero")
    return hero


def abilities(hero, items, counts):
    result = []
    for slot in range(1, 5):
        key = hero["items"].get(f"signature{slot}")
        require(isinstance(key, str) and key, "missing signature")
        skill = unique([a for a in items if a.get("type") == "ability" and a.get("class_name") == key],
                       "unknown or ambiguous signature")
        owners = skill.get("heroes")
        require(isinstance(skill.get("name"), str) and skill["name"].strip()
                and type(skill.get("hero")) is int and skill["hero"] == hero["id"]
                and isinstance(owners, list) and all(positive(x) for x in owners) and hero["id"] in owners
                and skill.get("ability_type") == ("ultimate" if slot == 4 else "signature")
                and skill.get("disabled", False) is False and counts[skill["id"]] == 1,
                "mismatched or disabled signature")
        result.append(skill)
    require(len({a["id"] for a in result}) == 4, "repeated signature")
    return result


def public_builds(doc, key):
    # Even only_latest=true can return the same numeric ID for several heroes.
    require(isinstance(doc, list), "invalid public build response")
    rows = []
    for entry in doc:
        src = entry.get("hero_build") if isinstance(entry, dict) else None
        require(isinstance(src, dict) and all(positive(src.get(k)) for k in ("hero_id", "hero_build_id", "version"))
                and src["hero_build_id"] == key, "invalid public build")
        rows.append(src)
    return rows


def references(src):
    require(isinstance(src.get("details"), dict), "missing public build details")
    groups = src["details"].get("mod_categories")
    require(isinstance(groups, list) and groups, "invalid public build groups")
    rows = {}
    for i, group in enumerate(groups, 1):
        require(isinstance(group, dict) and isinstance(group.get("mods"), list), "invalid public build group")
        for j, mod in enumerate(group["mods"], 1):
            require(isinstance(mod, dict) and positive(mod.get("ability_id")), "invalid public build item")
            rows.setdefault(mod["ability_id"], []).append((i, j, mod.get("imbue_target_ability_id")))
    return rows


# Scope new recommendations and explicit changes to known passive modifiers.
MODIFIERS = {
    "Mystic Expansion": (754480263, {"TechRangeMultiplier": "TECH_RANGE_PERCENT",
                                     "TechRadiusMultiplier": "TECH_RADIUS_PERCENT"}),
    "Compress Cooldown": (380806748, {"CooldownReduction": "COOLDOWN_REDUCTION_PERCENTAGE"}),
    "Duration Extender": (2951612397, {"BonusAbilityDurationPercent": "BONUS_ABILITY_DURATION_PERCENTAGE"}),
}
MODIFIER_IDS = {key for key, _ in MODIFIERS.values()}
MODIFIER_NAMES = {name.casefold() for name in MODIFIERS}


def amount(row, unit):
    require(isinstance(row, dict) and row.get("postfix") == unit
            and not any(row.get(k) for k in ("conditional", "required_upgrade_bits", "usage_flags",
                                             "negative_attribute")), "missing or conditional value")
    raw = row.get("value")
    if unit == "m":
        require(isinstance(raw, str) and raw.endswith("m")
                and row.get("display_units", "EDisplayUnit_Meters") == "EDisplayUnit_Meters",
                "expected a distance in meters")
        raw = raw[:-1]
    else:
        require("display_units" not in row, "unexpected display units")
    if isinstance(raw, str) and re.fullmatch(r"[0-9]+(?:\.[0-9]+)?", raw):
        raw = float(raw)
    require(type(raw) in (int, float) and 0 < raw < float("inf"), "expected a positive catalog value")
    return raw


def bonuses(item):
    require(item["name"] in MODIFIERS and item.get("imbue") == "imbue_modifier_value"
            and item.get("activation") == "passive" and item.get("is_active_item") is False,
            "unsupported new imbue")
    key, effects = MODIFIERS[item["name"]]
    props = item.get("properties")
    require(item["id"] == key and isinstance(props, dict), "unexpected imbue identity or properties")
    result = {}
    for effect, kind in effects.items():
        row = props.get(effect)
        require(isinstance(row, dict) and row.get("provided_property_type") == "MODIFIER_VALUE_" + kind
                and "scale_function" not in row,
                "missing or mismatched modifier")
        result[effect] = amount(row, "%")
    return result


def scaling(skill, field):
    """Return the named base value and the item properties that support this link."""
    props = skill.get("properties")
    prop = props.get(field) if isinstance(props, dict) else None
    scale = prop.get("scale_function") if isinstance(prop, dict) else None
    require(isinstance(scale, dict) and "stat_scale" not in scale and not scale.get("scaling_stats"),
            "missing or nonstandard scaling")
    stat = scale.get("specific_stat_scale_type")
    direct = scale.get("class_name") == "scale_function_single_stat"
    if direct and field == "AbilityCooldown" and stat == "ETechCooldown":
        return amount(prop, "s"), "s", ("CooldownReduction",)
    if direct and field == "AbilityDuration" and stat == "ETechDuration":
        return amount(prop, "s"), "s", ("BonusAbilityDurationPercent",)
    if field not in ("AbilityCastRange", "Radius"):
        details = skill.get("tooltip_details")
        sections = details.get("info_sections") if isinstance(details, dict) else None
        require(field.endswith("Radius") and isinstance(sections, list) and any(
            isinstance(s, dict) and s.get("property_upgrade_required") in (None, "")
            and isinstance(s.get("basic_properties"), list) and field in s["basic_properties"]
            for s in sections), "unsupported or unlisted ability property")
    # A radius can scale with range and vice versa. Follow the stat, not the label.
    if direct and stat in ("ETechRadius", "ETechRange"):
        effects = ("TechRadiusMultiplier",) if stat == "ETechRadius" else ("TechRangeMultiplier",)
    elif scale.get("class_name") == "scale_function_tech_range" and "specific_stat_scale_type" not in scale:
        effects = ("TechRangeMultiplier", "TechRadiusMultiplier")
    else:
        raise ValueError("unsupported distance scaling")
    return amount(prop, "m"), "m", effects


def matching(values, effects):
    modifiers = {k: values[k] for k in effects if k in values}
    if len(modifiers) == len(effects) and len(set(modifiers.values())) == 1:
        return modifiers
    return None


def public_target(item, refs, skills):
    kind = item.get("imbue")
    positions = refs.get(item["id"], [])
    if kind is None:
        require(all(a is None or (type(a) is int and a == 0) for _, _, a in positions),
                "public target on an ordinary item")
        return None
    require(kind in ("imbue_modifier_value", "imbue_active", "imbue_active_non_ult"), "unsupported imbue type")
    i, j, key = unique(positions, "need a unique public build row for this imbue")
    ids = [s["id"] for s in skills]
    require(positive(key) and key in ids, "missing or stale public imbue target")
    slot = ids.index(key) + 1
    require(slot != 4 or kind != "imbue_active_non_ult", "cannot target ultimate")
    return dict(slot=slot, ability=skills[slot - 1]["name"], ability_id=key, group=i, item=j)


def target(item, refs, skills, spec):
    # An incomplete catalog must not turn a known modifier into an ordinary purchase.
    if item.get("imbue") is None:
        require(item["id"] not in MODIFIER_IDS and item["name"].casefold() not in MODIFIER_NAMES,
                "missing modifier imbue type")
    # Validate the original even when replacing it. Never fall back to it on a bad request.
    original = public_target(item, refs, skills) if refs is not None else None
    if "slot" not in spec:
        require(refs is not None or item.get("imbue") is None, "new imbue needs slot and property or a public source")
        return original

    slot, field = spec["slot"], spec["property"]
    skill = skills[slot - 1]
    values = bonuses(item)
    base, unit, effects = scaling(skill, field)
    modifiers = matching(values, effects)
    require(modifiers, "item does not match that property or has ambiguous bonuses")
    link = dict(slot=slot, ability=skill["name"], ability_id=skill["id"], basis="proposed",
                property=field, base=base, unit=unit, modifiers=modifiers)
    if original is not None:
        require(original["slot"] != slot, "omit slot and property to inherit this existing target")
        link["original"] = original
    return link


def recipe(row):
    parts = row.get("component_items")
    if parts is None:
        return []
    require(isinstance(parts, list) and all(isinstance(x, str) and x for x in parts)
            and len(set(parts)) == len(parts) and row["class_name"] not in parts, "invalid recipe")
    return parts


def check_missing(part, classes, held, tier):
    require(part in classes and classes[part]["item_tier"] < tier, "unknown or cyclic ingredient")
    require(part not in held, "skipped intermediate upgrade, specify the intermediate step")
    for child in recipe(classes[part]):
        check_missing(child, classes, held, classes[part]["item_tier"])


def prices(route, selected, classes):
    """Start empty each time. Never spend an ingredient twice or price a skipped tier."""
    validate_route(route, selected)
    held, steps = {}, []
    total = 0
    for i, name in enumerate(route, 1):
        row = selected[name.casefold()]
        used, missing = [], []
        for part in recipe(row):
            if part in held:
                require(held[part]["item_tier"] < row["item_tier"], "invalid ingredient tier")
                used.append(held.pop(part))
            else:
                missing.append(part)
        # Only ingredients left after direct consumption can indicate a skipped upgrade.
        for part in missing:
            check_missing(part, classes, held, row["item_tier"])
        pay = row["cost"] - sum(x["cost"] for x in used)
        require(pay >= 0, "inconsistent recipe prices")
        total += pay
        held[row["class_name"]] = row
        require(len(held) <= 12 and sum(x["is_active_item"] for x in held.values()) <= 4,
                f"purchase {i}: split alternatives into separate routes")
        step = dict(name=row["name"], pay=pay, total=total)
        if used:
            step["consumed"] = [x["name"] for x in used]
        steps.append(step)
    return steps


def inventory(hero, items):
    counts = Counter(it["id"] for it in items)
    skills = abilities(hero, items, counts)
    shop = [x for x in items if x.get("type") == "upgrade" and x.get("shopable") is True
            and x.get("disabled", False) is False and type(x.get("item_tier")) is int
            and 1 <= x["item_tier"] <= 4 and isinstance(x.get("name"), str)
            and not x["name"].startswith("upgrade_")]
    classes = {x["class_name"]: x for x in shop}
    require(len(classes) == len(shop) and all(isinstance(k, str) and k for k in classes), "ambiguous shop class")
    return skills, classes, counts


def shop_item(key, classes, counts):
    row = unique([x for x in classes.values() if x["name"].casefold() == key], "unavailable or ambiguous item")
    require(counts[row["id"]] == 1, "ambiguous ID")
    require(positive(row.get("cost")) and type(row.get("is_active_item")) is bool, "missing item price or activity")
    return row


def signature_options(skill, choices):
    options, other = {}, {}
    props = skill.get("properties")
    if not isinstance(props, dict):
        return options, other
    for field, prop in props.items():
        unit = prop.get("postfix") if isinstance(prop, dict) else None
        if unit not in ("s", "m"):
            continue
        try:
            base, unit, effects = scaling(skill, field)
        except ValueError:
            # Similar timers and distances can describe entirely different effects.
            try:
                value = amount(prop, unit)
            except ValueError:
                continue
            other[field] = f"{str(value).removesuffix('.0')}{unit}"
            continue
        for name, info in choices.items():
            if matching(info["percent"], effects):
                option = dict(item=name, base=base, unit=unit)
                if isinstance(prop.get("label"), str):
                    option["label"] = prop["label"]
                options[field] = option
    return options, other


def imbue_options(hero, items):
    """Show only supported links. The author chooses which ones address the player's goal."""
    skills, classes, counts = inventory(hero, items)
    choices = {}
    for name in MODIFIERS:
        try:
            row = shop_item(name.casefold(), classes, counts)
            choices[name] = dict(cost=row["cost"], percent=bonuses(row))
        except ValueError:
            continue  # One missing or changed item need not hide other choices.
    signatures = []
    for slot, skill in enumerate(skills, 1):
        desc = skill.get("description")
        text = desc.get("desc") if isinstance(desc, dict) else None
        if isinstance(text, str):
            text = " ".join(re.sub(r"<[^<>]*>", " ", text).split())[:600]
        else:
            text = None
        options, other = signature_options(skill, choices)
        signatures.append(dict(slot=slot, ability=skill["name"], ability_id=skill["id"],
                               description=text, options=options, other_fields=other))
    return dict(mode="standard", items=choices, signatures=signatures)


def resolve(plan, hero, items, source=None):
    skills, classes, counts = inventory(hero, items)
    require(("build" in plan) == (source is not None), "expected one source for the requested build")
    if source is not None:
        require(source["hero_build_id"] == plan["build"]
                and source["version"] == plan["version"] and source["hero_id"] == hero["id"],
                "public hero, build ID or revision changed")
    refs = references(source) if source is not None else None
    groups, selected, targets = [], {}, {}
    for i, group in enumerate(plan["groups"], 1):
        mods = []
        for j, spec in enumerate(group["items"], 1):
            spec = {"name": spec} if isinstance(spec, str) else spec
            key = spec["name"].casefold()
            try:
                row = shop_item(key, classes, counts)
                if refs is not None:
                    require(not any(it.get("type") == "upgrade" and it["id"] in refs and it["id"] != row["id"]
                                    and isinstance(it.get("name"), str) and it["name"].casefold() == key
                                    for it in items), "public build uses a different item with that name")
                require(key not in selected, "repeated item")
                link = target(row, refs, skills, spec)
                require(link is None or "note" not in spec,
                        "omit note on all imbues (the target slot is added automatically)")
            except ValueError as exc:
                raise ValueError(f"group {i}, item {j}: {exc}") from None
            selected[key] = row
            mod = {"id": row["id"]}
            if link:
                mod["target"] = link["ability_id"]
                mod["note"] = f"→ {link['slot']}"
                targets[row["name"]] = link
            elif "note" in spec:
                mod["note"] = spec["note"]
            mods.append(mod)
        groups.append(dict(group, items=mods))

    costs = [prices(route, selected, classes) for route in purchase_routes(plan)]
    return groups, [x["id"] for x in skills], dict(
        list_prices={x["name"]: x["cost"] for x in selected.values()}, purchases=costs, imbues=targets)
