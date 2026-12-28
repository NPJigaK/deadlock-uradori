# SPDX-License-Identifier: PolyForm-Strict-1.0.0
"""Read public match headers, team snapshots, hero timelines and net worth swings."""

import argparse
from collections import Counter
from contextlib import contextmanager, nullcontext
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import time
from datetime import datetime
from itertools import batched

SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS))
for name in ("deadlock_api", "match_state", "match_hero", "asset_catalog"):
    if name in sys.modules and getattr(sys.modules[name], "__file__", None) != str(SCRIPTS / f"{name}.py"):
        raise ImportError(f"Conflicting {name} module. Run this CLI in an isolated Python process.")
import deadlock_api as api
import match_state

PATH = "/v1/matches/metadata?include_info=true&match_ids="
ENDPOINT = "https://" + api.HOST + PATH
BATCH = 30
MAX_BYTES = 256 * 1024
MAX_AGE = 24 * 3600
DETAIL_LIMIT = 4 * 1024 * 1024


def detail_path(key):
    return f"/v1/matches/{key}/metadata?disable_steam=true"


def request(ids):
    return api.get_json(PATH + ",".join(map(str, ids)), MAX_BYTES)


def valid_id(value):
    return type(value) is int and 0 < value < 2**63


def match_id(text):
    if not re.fullmatch("[1-9][0-9]{0,18}", text) or not valid_id(int(text)):
        raise argparse.ArgumentTypeError("expected a positive decimal match ID")
    return int(text)


def hero_arg(text):
    text = text.strip()
    if re.fullmatch(r"[1-9][0-9]{0,9}", text):
        from match_hero import valid_asset_id
        if valid_asset_id(int(text)):
            return int(text)
    if not text.isprintable() or len(text) > 100 or not any(c.isalpha() for c in text):
        raise argparse.ArgumentTypeError("expected an English hero name or positive hero ID")
    return text


def unique_fields(pairs):
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError("duplicate JSON field")
    return fields


def reject_constant(value):
    raise ValueError("non-standard JSON number")


def decode_json(body):
    return json.loads(body.decode("utf-8"), object_pairs_hook=unique_fields, parse_constant=reject_constant)


def header_fields(row):
    if (type(row.get("duration_s")) is not int or row["duration_s"] < 0
            or (row.get("not_scored") is not None and type(row["not_scored"]) is not bool)
            or not all(isinstance(row.get(k), str) and row[k].strip()
                       for k in ("start_time", "game_mode", "match_mode", "match_outcome"))
            or not re.match(r"^\d{4}-\d\d-\d\d[ T]\d\d:\d\d:\d\d", row["start_time"])
            or row.get("winning_team") not in (None, "Team0", "Team1", "Spectator")):
        raise ValueError("invalid match header")
    datetime.fromisoformat(row["start_time"])
    fields = {k: row.get(k) for k in (
        "match_id", "start_time", "game_mode", "match_mode", "match_outcome",
        "duration_s", "not_scored", "winning_team", "average_badge",
    )}
    badge = fields["average_badge"]
    if badge is None or (type(badge) is int and badge == 0):
        fields["rank_status"] = "unknown"
    elif type(badge) is int and 11 <= badge <= 116 and 1 <= badge % 10 <= 6:
        fields["rank_status"] = "known"
    else:
        fields["rank_status"] = "invalid"
        fields["average_badge"] = None
    fields["has_scored_winner"] = (
        fields["duration_s"] > 0 and fields["not_scored"] is False and fields["match_outcome"] == "TeamWin"
        and fields["winning_team"] in ("Team0", "Team1")
    )
    return fields


def parse(body, ids):
    """Join by ID, never by position. Reject ambiguous batches before saving."""
    rows = decode_json(body)
    if not isinstance(rows, list):
        raise ValueError("expected array")
    found, invalid = {}, set()
    for row in rows:
        key = row.get("match_id") if isinstance(row, dict) else None
        if not valid_id(key) or key not in ids or key in found or key in invalid:
            raise ValueError("unexpected or duplicate match")
        try:
            found[key] = header_fields(row)
        except ValueError:
            invalid.add(key)
    return found, invalid


def save(folder, ids, body, timestamp, endpoint=None):
    # Commit the query and exact response together. No mutable index to repair after a crash.
    header = {"endpoint": ENDPOINT if endpoint is None else endpoint, "ids": ids, "fetched_at": timestamp}
    data = json.dumps(header).encode() + b"\n" + body
    digest = hashlib.sha256(data).hexdigest()
    api.atomic_write_bytes(folder / (digest + ".snapshot"), data)
    return digest


def snapshots(folder, endpoint, limit, max_ids, report):
    """Verify the envelope here. Callers still check the payload against its IDs."""
    now = int(time.time())
    # glob can suppress access errors. Only an absent cache is an ordinary miss.
    try:
        with os.scandir(folder) as entries:
            paths = [folder / e.name for e in entries if e.name.endswith(".snapshot")]
    except FileNotFoundError:
        return
    for path in paths:
        try:
            if path.is_symlink() or not path.is_file():
                raise ValueError
            with path.open("rb") as stream:
                data = stream.read(limit + 2049)
            if len(data) > limit + 2048 or hashlib.sha256(data).hexdigest() != path.stem:
                raise ValueError
            header, body = data.split(b"\n", 1)
            meta = decode_json(header)
            ids, stamp = meta["ids"], meta["fetched_at"]
            if (meta["endpoint"] != endpoint or not isinstance(ids, list)
                    or len(body) > limit
                    or not 1 <= len(ids) <= max_ids or not all(map(valid_id, ids))
                    or len(set(ids)) != len(ids) or type(stamp) is not int or stamp > now):
                raise ValueError
            if now - stamp >= MAX_AGE:
                report["expired_snapshots"] += 1
                continue
            yield ids, body, stamp, path.stem
        except (ValueError, TypeError, KeyError, RecursionError):
            report["invalid_snapshots"] += 1


def cached(folder, wanted):
    hits = {}
    report = dict(invalid_snapshots=0, expired_snapshots=0)
    for ids, body, stamp, digest in snapshots(folder, ENDPOINT, MAX_BYTES, BATCH, report):
        if not wanted.intersection(ids):
            continue
        try:
            rows, _ = parse(body, ids)
        except (ValueError, TypeError, KeyError, RecursionError):
            report["invalid_snapshots"] += 1
            continue
        for key, row in rows.items():
            if key in wanted and (key not in hits or stamp > hits[key]["fetched_at"]):
                hits[key] = dict(row, source="cache", fetched_at=stamp, snapshot=digest)
    return hits, report["invalid_snapshots"], report["expired_snapshots"]


def record(folder, path, limit, max_ids, online, decode, *, tie_rank=None):
    """Read the newest valid full response for one fixed query, or fetch it once."""
    url = "https://" + api.HOST + path
    report = dict(endpoint=url, requests=0, invalid_snapshots=0, expired_snapshots=0)

    hit = None
    ambiguous = False
    for ids, body, stamp, digest in snapshots(folder, url, limit, max_ids, report):
        try:
            actual, result = decode(decode_json(body))
            if ids != actual:
                raise ValueError("unexpected IDs")
        except (ValueError, TypeError, KeyError, RecursionError):
            report["invalid_snapshots"] += 1
            continue
        if hit is None or stamp > hit["fetched_at"]:
            hit = dict(result, source="cache", fetched_at=stamp, snapshot=digest)
            ambiguous = False
        elif tie_rank and stamp == hit["fetched_at"]:
            # A partial personal record and a team refresh may share a second.
            rank, current = tie_rank(result), tie_rank(hit)
            if rank > current:
                hit = dict(result, source="cache", fetched_at=stamp, snapshot=digest)
                ambiguous = False
            elif rank == current and digest != hit["snapshot"]:
                ambiguous = True
    if ambiguous:
        return dict(report, error="ambiguous_snapshots")
    if hit is not None:
        return dict(report, **hit)
    if not online:
        return dict(report, error="offline_miss", hint="For a public match, retry with --fetch.")
    try:
        api.check_environment()
        report["requests"] = 1
        body = api.get_json(path, limit)
        ids, result = decode(decode_json(body))
        stamp = int(time.time())
        digest = save(folder, ids, body, stamp, url)
        return dict(report, **result, source="api", fetched_at=stamp, snapshot=digest)
    except api.Failure as exc:
        return dict(report, error=str(exc))
    except (ValueError, TypeError, KeyError, RecursionError):
        return dict(report, error="invalid_or_unsupported_match")
    except OSError:
        return dict(report, error="cache_write_failed")


def state(folder, key, times, online):
    def decode(doc):
        return [key], match_state.report(doc, key, times)
    return record(folder, detail_path(key), DETAIL_LIMIT, 1, online, decode)


@contextmanager
def catalog_errors(catalog):
    """Keep usable match evidence when a catalog lookup fails."""
    try:
        yield
    except api.Failure as exc:
        catalog.setdefault("error", str(exc))
    except (OSError, ValueError, RuntimeError):
        catalog.setdefault("error", "catalog_unavailable")


def item_report(topic, online, catalog, info, key, hero, window):
    """Select by ID before touching the network. Names are optional for IDs."""
    import asset_catalog
    import match_hero

    names, items, view, selection = {}, None, None, None
    by_id = isinstance(hero, int)
    if by_id:
        view = match_hero.report(info, key, hero, {}, window=window)
        if view["status"] != "ok":
            return view
        selection = match_hero.item_window(view, info)
        # With nothing to label, reuse cached names only.
        if not selection.candidates and not view["events"]:
            online = False
    else:
        schedule = match_state.sample_times(info["duration_s"])
        if match_hero.adjacent(schedule, *window) is None:
            return {"status": "not_adjacent", "scheduled": list(map(match_state.clock, schedule))}

    with catalog_errors(catalog), asset_catalog.catalog_version(topic, online, catalog) as (directory, client):
        if not by_id:
            names = asset_catalog.assets(directory, catalog, online, client, "heroes", asset_catalog.names)
            view = match_hero.report(info, key, hero, names, window=window)
            if view.get("status") == "ok":
                selection = match_hero.item_window(view, info)
        if selection and selection.candidates:
            with catalog_errors(catalog):
                items = asset_catalog.assets(directory, catalog, online, client, "items")
        if by_id:
            # Labels are optional here. After a failed GET, especially 429,
            # only use cached names and preserve the original failure.
            fetch = online and "error" not in catalog
            names = asset_catalog.assets(directory, catalog, fetch, client, "heroes", asset_catalog.names)

    if view is None:
        return {"error": "catalog_unavailable"}
    if selection is None:
        return view
    if by_id and names:
        view["hero"] = match_hero.identity(hero, names)
        for event in view["events"]:
            if event["opponent"]:
                event["opponent"] = match_hero.identity(event["opponent"]["id"], names)
    match_hero.add_items(view, selection, items)
    return view


def player_report(topic, folder, key, online, *, hero=None, interval=None, swings=False, window=None):
    import asset_catalog
    import match_hero

    # Select by roster validity, not by whether this hero is present.
    # Keep the existing, stricter team and discovery cache checks separate.
    def decode(doc):
        match_state.roster(doc["match_info"], key)
        return [key], {"info": doc["match_info"]}

    def supports_team(candidate):
        try:
            match_state.timeline(candidate["info"], key)
            return True
        except (KeyError, TypeError, ValueError, AttributeError, IndexError):
            return False

    with cache_lock(topic, folder, online):
        result = record(folder, detail_path(key), DETAIL_LIMIT, 1, online, decode, tie_rank=supports_team)
    info = result.pop("info", None)
    if info is None:
        return result
    result["match_id"] = key
    catalog = {"requests": 0, "sources": []}
    if window is not None:
        result.update(item_report(topic, online, catalog, info, key, hero, window))
        result.update(catalog=catalog, requests=result["requests"] + catalog["requests"])
        return result
    if swings or interval is not None:
        result.update(match_hero.swings(info, key) if swings else match_hero.compare(info, key, *interval))
        if result["status"] != "ok":
            return result
        if swings:
            points = [*result["points"], result.get("unverified_end", {}), result.get("end_from_totals", {})]
            targets = [hero_ref for point in points for hero_ref in point.get("heroes", [])]
        else:
            targets = [row["hero"] for row in result["rows"]]
        if not targets:
            return result

    names = {}
    with catalog_errors(catalog):
        need_names = swings or interval is not None or isinstance(hero, str)
        names = asset_catalog.hero_names(topic, online and need_names, catalog)
    result.update(catalog=catalog, requests=result["requests"] + catalog["requests"])
    if swings or interval is not None:
        for target in targets:
            target.update(match_hero.identity(target["id"], names))
    else:
        result.update(match_hero.report(info, key, hero, names))
    return result


def cache_lock(topic, folder, online):
    if topic.is_relative_to(api.SKILL) or folder.is_symlink() or folder.is_junction():
        raise ValueError("use a private topic outside the skill without a linked cache")
    if topic.is_file() or folder.is_file():
        raise ValueError("topic and cache must be directories")
    if not online:
        return nullcontext()
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    return api.topic_lock(folder / ".lock", timeout=2)


def collect(folder, ids, online=False):
    unique = list(dict.fromkeys(ids))
    hits, invalid, expired = cached(folder, set(unique))
    reused = len(hits)
    pending = [key for key in unique if key not in hits]
    errors = {}
    calls = 0
    stop = None if online else "offline_miss"
    if online:
        try:
            api.check_environment()
        except api.Failure as error:
            stop = str(error)
    for batch in batched(pending, BATCH):
        if stop:
            errors.update(dict.fromkeys(batch, stop))
            continue
        try:
            calls += 1
            body = request(batch)
            found, bad_rows = parse(body, batch)
            if found:
                stamp = int(time.time())
                digest = save(folder, batch, body, stamp)
                for key, row in found.items():
                    hits[key] = dict(row, source="api", fetched_at=stamp, snapshot=digest)
            for key in batch:
                if key not in found:
                    errors[key] = "invalid_header" if key in bad_rows else "not_returned"
        except api.Failure as error:
            errors.update(dict.fromkeys(batch, str(error)))
            stop = "not_attempted"
        except (ValueError, RecursionError):
            errors.update(dict.fromkeys(batch, "invalid_response"))
            stop = "not_attempted"
        except OSError:
            errors.update(dict.fromkeys(batch, "cache_write_failed"))
            stop = "not_attempted"

    ranks = Counter(row["rank_status"] for row in hits.values())
    return {
        "endpoint": ENDPOINT, "requested": len(ids), "unique": len(unique),
        "requests": calls, "cached": reused, "fetched": len(hits) - reused,
        "failed": len(errors), "invalid_snapshots": invalid, "expired_snapshots": expired,
        "rank_known": ranks["known"], "rank_unknown": ranks["unknown"], "rank_invalid": ranks["invalid"],
        "matches_with_scored_winner": sum(row["has_scored_winner"] for row in hits.values()),
        "matches": [hits[key] for key in unique if key in hits],
        "errors": [{"match_id": key, "reason": reason} for key, reason in errors.items()],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("topic", type=Path, help="private working directory outside the skill")
    parser.add_argument("ids", type=match_id, nargs="+", help="up to 180 public match IDs")
    parser.add_argument("--fetch", action="store_true", help="GET missing data from Deadlock API")
    view = parser.add_mutually_exclusive_group()
    view.add_argument("--at", nargs="+", action="extend", type=match_state.clock_arg, metavar="M:SS",
                      help="one public ID only: up to 12 game times or end, inclusive")
    view.add_argument("--details", action="store_true", help="include match records and per-ID errors")
    view.add_argument("--hero", type=hero_arg, metavar="NAME_OR_ID", action="append",
                      help="one public ID only: personal net worth and kill/death timeline")
    parser.add_argument("--items", type=match_state.clock_arg, nargs=2, action="append",
                        metavar=("START", "STOP"), help="with --hero: item and combat events between adjacent samples")
    view.add_argument("--interval", type=match_state.clock_arg, nargs=2, action="append",
                      metavar=("START", "STOP"), help="compare 12 heroes between consecutive samples")
    view.add_argument("--swings", action="store_true", help="find net worth lead changes and heroes to review")
    args = parser.parse_args()
    single = args.at or args.hero or args.interval or args.swings
    if single and len(args.ids) != 1:
        parser.error("--at, --hero, --interval and --swings each need one match ID")
    if args.hero and len(args.hero) != 1:
        parser.error("specify one hero")
    if args.at and len(args.at) > 12:
        parser.error("--at accepts up to 12 times")
    if args.items and not args.hero:
        parser.error("--items requires --hero")
    pair = args.items or args.interval
    if pair:
        start, stop = pair[0]
        if len(pair) != 1 or start == "end" or (stop != "end" and stop <= start):
            parser.error("specify one increasing pair of game times")
    if len(args.ids) > 180:
        parser.error("split requests into groups of at most 180 IDs")
    try:
        topic = args.topic.resolve()
        folder = topic / (f"match-state-v1-{args.ids[0]}" if single else "match-info-v1")
        if args.hero or args.interval or args.swings:
            report = player_report(topic, folder, args.ids[0], args.fetch,
                                   hero=args.hero[0] if args.hero else None,
                                   window=args.items[0] if args.items else None,
                                   interval=args.interval[0] if args.interval else None, swings=args.swings)
        else:
            with cache_lock(topic, folder, args.fetch):
                if args.at:
                    report = state(folder, args.ids[0], args.at, args.fetch)
                else:
                    report = collect(folder, args.ids, args.fetch)
    except ValueError as exc:
        parser.error(str(exc))
    except (OSError, RuntimeError):
        parser.error("cannot access or lock the match cache")
    if single:
        print(json.dumps(report, allow_nan=False, separators=(",", ":")))
        return int("error" in report or report.get("status", "ok") != "ok")
    if not args.details:
        del report["matches"]
        report["error_counts"] = Counter(e["reason"] for e in report.pop("errors"))
    print(json.dumps(report, allow_nan=False, separators=(",", ":")))
    return 1 if report["failed"] else 0


if __name__ == "__main__":
    sys.exit(main())
