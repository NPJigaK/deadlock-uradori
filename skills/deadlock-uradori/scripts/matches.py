# SPDX-License-Identifier: PolyForm-Strict-1.0.0
"""Read public match headers into a private, resumable research topic."""

import argparse
from collections import Counter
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
if "deadlock_api" in sys.modules and getattr(sys.modules["deadlock_api"], "__file__", None) != str(SCRIPTS / "deadlock_api.py"):
    raise ImportError("Conflicting deadlock_api module. Run this CLI in an isolated Python process.")
import deadlock_api as api
if "match_state" in sys.modules and getattr(sys.modules["match_state"], "__file__", None) != str(SCRIPTS / "match_state.py"):
    raise ImportError("Conflicting match_state module. Run this CLI in an isolated Python process.")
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


def unique_fields(pairs):
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError("duplicate JSON field")
    return fields


def reject_constant(value):
    raise ValueError("non-standard JSON number")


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
    rows = json.loads(body.decode("utf-8"), object_pairs_hook=unique_fields, parse_constant=reject_constant)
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


def facts(body, key, times):
    doc = json.loads(body.decode("utf-8"), object_pairs_hook=unique_fields, parse_constant=reject_constant)
    return match_state.report(doc, key, times)


def cached(folder, wanted, times=()):
    if times:
        key, = wanted
        endpoint = "https://" + api.HOST + detail_path(key)
    else:
        endpoint = ENDPOINT
    limit = DETAIL_LIMIT if times else MAX_BYTES
    hits = {}
    invalid = expired = 0
    now = int(time.time())
    # glob can suppress access errors. Only an absent cache is an ordinary miss.
    try:
        with os.scandir(folder) as entries:
            paths = [folder / e.name for e in entries if e.name.endswith(".snapshot")]
    except FileNotFoundError:
        return hits, invalid, expired
    for path in paths:
        try:
            if path.is_symlink() or not path.is_file():
                raise ValueError
            with path.open("rb") as stream:
                data = stream.read(limit + 2049)
            if len(data) > limit + 2048 or hashlib.sha256(data).hexdigest() != path.stem:
                raise ValueError
            header, body = data.split(b"\n", 1)
            meta = json.loads(header, object_pairs_hook=unique_fields, parse_constant=reject_constant)
            ids, stamp = meta["ids"], meta["fetched_at"]
            if (meta["endpoint"] != endpoint or not isinstance(ids, list)
                    or (times and (ids != [key] or len(body) > limit))
                    or not 1 <= len(ids) <= BATCH or not all(map(valid_id, ids))
                    or len(set(ids)) != len(ids) or type(stamp) is not int or stamp > now):
                raise ValueError
            if now - stamp >= MAX_AGE:
                expired += 1
                continue
            if not wanted.intersection(ids):
                continue
            if times:
                rows = {key: facts(body, key, times)}
            else:
                rows, _ = parse(body, ids)
            for key, row in rows.items():
                if key in wanted and (key not in hits or stamp > hits[key]["fetched_at"]):
                    hits[key] = dict(row, source="cache", fetched_at=stamp, snapshot=path.stem)
        except (ValueError, TypeError, KeyError, RecursionError):
            invalid += 1
    return hits, invalid, expired


def state(folder, key, times, online):
    path = detail_path(key)
    url = "https://" + api.HOST + path
    hits, invalid, expired = cached(folder, {key}, times)
    report = dict(endpoint=url, requests=0, invalid_snapshots=invalid, expired_snapshots=expired)
    if key in hits:
        return dict(report, **hits[key])
    if not online:
        return dict(report, error="offline_miss", hint="For a public match, retry with --fetch.")
    try:
        api.check_environment()
        report["requests"] = 1
        body = api.get_json(path, DETAIL_LIMIT)
        row = facts(body, key, times)
        stamp = int(time.time())
        digest = save(folder, [key], body, stamp, url)
        return dict(report, **row, source="api", fetched_at=stamp, snapshot=digest)
    except api.Failure as exc:
        return dict(report, error=str(exc))
    except (ValueError, RecursionError):
        return dict(report, error="invalid_or_unsupported_match")
    except OSError:
        return dict(report, error="cache_write_failed")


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
    parser.add_argument("--at", nargs="+", action="extend", type=match_state.clock_arg, metavar="M:SS",
                        help="one public ID only: up to 12 game times or end, inclusive")
    parser.add_argument("--details", action="store_true", help="include match records and per-ID errors")
    args = parser.parse_args()
    if args.at and (len(args.ids) != 1 or len(args.at) > 12 or args.details):
        parser.error("--at needs one ID, up to 12 times and no --details")
    if len(args.ids) > 180:
        parser.error("split requests into groups of at most 180 IDs")
    try:
        topic = args.topic.resolve()
        folder = topic / (f"match-state-v1-{args.ids[0]}" if args.at else "match-info-v1")
        def read(online):
            if args.at:
                return state(folder, args.ids[0], args.at, online)
            return collect(folder, args.ids, online)
        if topic.is_relative_to(api.SKILL) or folder.is_symlink() or folder.is_junction():
            parser.error("use a private topic outside the skill without a linked cache")
        if topic.is_file() or folder.is_file():
            parser.error("topic and cache must be directories")
        if args.fetch:
            folder.mkdir(mode=0o700, parents=True, exist_ok=True)
            with api.topic_lock(folder / ".lock", timeout=2):
                report = read(True)
        else:
            report = read(False)
    except (OSError, RuntimeError):
        parser.error("cannot access or lock the match cache")
    if args.at:
        print(json.dumps(report, allow_nan=False, separators=(",", ":")))
        return 1 if "error" in report else 0
    if not args.details:
        del report["matches"]
        report["error_counts"] = Counter(e["reason"] for e in report.pop("errors"))
    print(json.dumps(report, allow_nan=False, separators=(",", ":")))
    return 1 if report["failed"] else 0


if __name__ == "__main__":
    sys.exit(main())
