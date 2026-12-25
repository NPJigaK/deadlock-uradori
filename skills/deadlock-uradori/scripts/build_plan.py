# SPDX-License-Identifier: PolyForm-Strict-1.0.0
"""Resolve an authored plan against one catalog version and an optional public build."""

from collections import Counter


def require(ok, message):
    if not ok:
        raise ValueError(message)


def positive(value):
    return type(value) is int and 0 < value < 0xffffffff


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
    for i, group in enumerate(groups, 1):
        require(isinstance(group, dict) and {"name", "items"} <= group.keys()
                <= {"name", "description", "optional", "items"}
                and type(group.get("optional", False)) is bool and None not in group.values()
                and isinstance(group["items"], list) and 1 <= len(group["items"]) <= 4,
                f"invalid group {i}")
        for j, spec in enumerate(group["items"], 1):
            if isinstance(spec, dict):
                require({"name"} <= spec.keys() <= {"name", "note"} and None not in spec.values(),
                        f"group {i}, item {j}: expected name and optional note only")
                spec = spec["name"]
            require(isinstance(spec, str) and spec.strip(), f"group {i}, item {j}: expected item name")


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


def target(item, refs, skills):
    positions = refs.get(item["id"], [])
    kind = item.get("imbue")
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
    require(isinstance(route, list) and 1 <= len(route) <= len(selected), "invalid purchase route")
    held, bought, steps = {}, set(), []
    total = 0
    for i, name in enumerate(route, 1):
        require(isinstance(name, str) and name.casefold() in selected and name.casefold() not in bought,
                f"purchase {i}: unknown or repeated item")
        bought.add(name.casefold())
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


def resolve(plan, hero, items, source=None):
    counts = Counter(it["id"] for it in items)
    skills = abilities(hero, items, counts)
    require(("build" in plan) == (source is not None), "expected one source for the requested build")
    if source is not None:
        require(source["hero_build_id"] == plan["build"]
                and source["version"] == plan["version"] and source["hero_id"] == hero["id"],
                "public hero, build ID or revision changed")
    refs = references(source) if source is not None else {}
    shop = [x for x in items if x.get("type") == "upgrade" and x.get("shopable") is True
            and x.get("disabled", False) is False and type(x.get("item_tier")) is int
            and 1 <= x["item_tier"] <= 4 and isinstance(x.get("name"), str)
            and not x["name"].startswith("upgrade_")]
    classes = {x["class_name"]: x for x in shop}
    require(len(classes) == len(shop) and all(isinstance(k, str) and k for k in classes), "ambiguous shop class")
    groups, selected, targets = [], {}, {}
    for i, group in enumerate(plan["groups"], 1):
        mods = []
        for j, spec in enumerate(group["items"], 1):
            spec = {"name": spec} if isinstance(spec, str) else spec
            key = spec["name"].casefold()
            try:
                row = unique([x for x in shop if x["name"].casefold() == key], "unavailable or ambiguous item")
                require(not any(it.get("type") == "upgrade" and it["id"] in refs and it["id"] != row["id"]
                                and isinstance(it.get("name"), str) and it["name"].casefold() == key
                                for it in items), "public build uses a different item with that name")
                require(key not in selected and counts[row["id"]] == 1, "repeated item or ambiguous ID")
                require(positive(row.get("cost")) and type(row.get("is_active_item")) is bool,
                        "missing item price or activity")
                link = target(row, refs, skills)
            except ValueError as exc:
                raise ValueError(f"group {i}, item {j}: {exc}") from None
            selected[key] = row
            mod = {"id": row["id"]}
            if "note" in spec:
                mod["note"] = spec["note"]
            if link:
                mod["target"] = link["ability_id"]
                targets[row["name"]] = link
            mods.append(mod)
        groups.append(dict(group, items=mods))

    routes = plan.get("routes", [])
    require(isinstance(routes, list) and (routes or "routes" not in plan) and len(routes) <= 8,
            "specify one to eight routes")
    costs = [prices(route, selected, classes) for route in routes]
    return groups, [x["id"] for x in skills], dict(
        list_prices={x["name"]: x["cost"] for x in selected.values()}, purchases=costs, imbues=targets)
