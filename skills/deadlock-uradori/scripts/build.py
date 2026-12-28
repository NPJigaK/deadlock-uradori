# SPDX-License-Identifier: PolyForm-Strict-1.0.0
"""Inspect imbue options or create a Deadlock import code in a private topic. Offline unless --fetch is set."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile

SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS))
for name in ("asset_catalog", "build_code", "build_plan", "deadlock_api"):
    if name in sys.modules and getattr(sys.modules[name], "__file__", None) != str(SCRIPTS / f"{name}.py"):
        raise ImportError(f"Conflicting {name} module. Run this CLI in an isolated Python process.")
import asset_catalog
import build_code
import build_plan
import deadlock_api as api


def artifact_name(prefix, data):
    return f"{prefix}-{hashlib.sha256(data).hexdigest()[:16]}.txt"


def artifact(topic, prefix, data):
    # Stable names make reuse cheap. Never replace an unrelated file in the topic.
    path = topic / artifact_name(prefix, data)
    if path.is_symlink():
        raise OSError("linked output")
    if not path.exists():
        # Finish the private file before exposing its stable name. Only the
        # temporary name is ever cleaned up, even if another writer wins.
        with tempfile.NamedTemporaryFile(dir=topic, delete_on_close=False) as out:
            out.write(data)
            out.close()
            try:
                if os.name == "nt":
                    os.rename(out.name, path)  # Windows rename refuses an existing destination.
                else:
                    os.link(out.name, path)  # POSIX rename would overwrite it.
                return path.name
            except FileExistsError:
                pass
    if asset_catalog.read(path, len(data)) != data:
        raise OSError("output conflict")
    return path.name


def purchase_guide(language, hero, plan, client, code_file, summary):
    """Render resolved steps only. The import code does not store purchase routes."""
    def label(ja, en):
        return ja if language == "ja" else en

    def name(value):
        if not value.isprintable() or len(value) > 100 or any(c in value for c in "<>|"):
            raise ValueError("invalid purchase guide name")
        return value

    lines = [name(hero) + label("  /  購入ガイド", "  /  Purchase guide"),
             f"{code_file}  |  client {client}"]
    if "build" in plan:
        lines.append(label("原案 ", "Source ") + f"#{plan['build']} v{plan['version']}")
    lines += ["", label("各ルートは所持品ゼロから。購入順と費用はコード外の目安です。",
                        "Start each route empty. Order and estimated costs are outside the code."),
              label("＋支払い  /  累計ソウル    掲載は購入品のみ",
                    "+Payment  /  Running total (souls)    Purchased items only"),
              label("付与欄がない品にはコード上の指定がありません。素材の指定は引き継ぎません。",
                    "No imbue line means no target set in the code. Component targets are not copied.")]
    if "unlocks" in plan:
        lines += ["", label("全ルート共通", "Shared by all routes"),
                  label("解放  ", "Unlock   ") + " → ".join(map(str, plan["unlocks"])),
                  label("強化  ", "Upgrade  ") + " → ".join(map(str, plan["upgrades"]))]
    for number, steps in enumerate(summary["purchases"], 1):
        lines += ["", label("ルート ", "Route ") + f"{number}  /  {steps[-1]['total']:,}" + label(" ソウル", " souls")]
        for index, row in enumerate(steps, 1):
            item = name(row["name"])
            lines.append(f"{index:02}  {item}  +{row['pay']:,} / {row['total']:,}")
            if "consumed" in row:
                lines.append(label("    消費  ", "    Uses  ") + " + ".join(map(name, row["consumed"])))
            target = summary["imbues"].get(item)
            if target:
                text = label("    付与  ", "    Imbue  ") + f"{target['slot']}  {name(target['ability'])}"
                if "original" in target:
                    old = target["original"]
                    text += label("  (原案 ", "  (was ") + f"{old['slot']}  {name(old['ability'])})"
                lines.append(text)
    return ("\n".join(lines) + "\n").encode("utf-8")


def generate(topic, plan, online, report, *, inspect_hero=None, guide_file=None):
    if inspect_hero is None:
        build_plan.validate(plan)
    elif plan is not None or not inspect_hero.strip():
        raise ValueError("specify one hero to inspect without a plan")
    else:
        plan = {"hero": inspect_hero}
    if guide_file and "routes" not in plan:
        raise ValueError("a purchase guide needs explicit routes")
    with asset_catalog.catalog_version(topic, online, report, plan.get("client")) as (folder, client):
        heroes = asset_catalog.assets(folder, report, online, client, "heroes")
        hero = build_plan.resolve_hero(plan["hero"], heroes)
        if inspect_hero is not None:
            items = asset_catalog.assets(folder, report, online, client, "items")
            report.update(hero=hero["name"], hero_id=hero["id"], **build_plan.imbue_options(hero, items))
            return

        source = None
        if "build" in plan:
            key = plan["build"]
            rows = asset_catalog.load(
                folder, report, online, f"/v1/builds?build_id={key}&only_latest=true",
                4 << 20, lambda doc: build_plan.public_builds(doc, key),
                reusable=lambda rows: any(r["hero_id"] == hero["id"] and r["version"] == plan["version"]
                                          for r in rows))
            source = build_plan.unique([r for r in rows if r["hero_id"] == hero["id"]],
                                       "expected one public build for this hero")
            if source["version"] != plan["version"]:
                raise ValueError("public revision changed, check the source again")
            report.update(build=key, version=source["version"])
        items = asset_catalog.assets(folder, report, online, client, "items")
        groups, skills, summary = build_plan.resolve(plan, hero, items, source)
        code = build_code.encode(hero["id"], plan["name"], groups, skills, plan.get("unlocks"),
                                 plan.get("upgrades"), plan.get("notes")).encode("ascii")
        # Validate the entire guide before publishing any files. Routes can change without changing the code.
        if guide_file:
            guide = purchase_guide(guide_file, hero["name"], plan, client, artifact_name("build", code), summary)
        files = {}
        if "description" in plan:
            files["description_file"] = artifact(topic, "description", plan["description"].encode())
        files["code_file"] = artifact(topic, "build", code)
        if guide_file:
            files["guide_file"] = artifact(topic, "guide", guide)
        report.update(hero=hero["name"], hero_id=hero["id"], **files, **summary)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("topic", type=Path, help="private working directory outside the skill")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("plan", type=Path, nargs="?", help="local UTF-8 JSON plan, see references/build.md")
    mode.add_argument("--imbues", metavar="HERO", help="inspect modifier targets for this hero without writing a code")
    parser.add_argument("--fetch", action="store_true", help="GET missing catalogs and the specified public build")
    parser.add_argument("--guide-file", choices=("ja", "en"),
                        help="save a purchase guide for explicit routes in the private topic")
    args = parser.parse_args()
    report = dict(requests=0, sources=[])
    try:
        try:
            plan = asset_catalog.decode(asset_catalog.read(args.plan, 65536)) if args.plan is not None else None
        except (OSError, ValueError, RecursionError):
            raise api.Failure("invalid_plan_file") from None
        generate(args.topic.resolve(), plan, args.fetch, report, inspect_hero=args.imbues, guide_file=args.guide_file)
    except api.Failure as exc:
        report["error"] = str(exc)
    except (OSError, RuntimeError):
        report["error"] = "cannot read, lock or write private topic"
    except (KeyError, TypeError, UnicodeError, OverflowError):
        report["error"] = "invalid plan or catalog"
    except ValueError as exc:
        report["error"] = str(exc)
    print(json.dumps(report, allow_nan=False, separators=(",", ":")))
    return 1 if "error" in report else 0


if __name__ == "__main__":
    sys.exit(main())
