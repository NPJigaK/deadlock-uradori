# SPDX-License-Identifier: PolyForm-Strict-1.0.0
"""Fetch or replay public item statistics, WPA or a two-item order comparison."""

import argparse
from contextlib import suppress
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP
import hashlib
import json
from pathlib import Path
import re
import sys
from urllib.parse import parse_qsl

BASE = "https://api.deadlock-api.com/v1/analytics/"
DAY = 86400
MAX_BYTES = 4 * 1024 * 1024


def require(condition, message):
    if not condition:
        raise ValueError(message)


def unique(pairs):
    fields = dict(pairs)
    require(len(fields) == len(pairs), "duplicate field")
    return fields


def reject(_):
    raise ValueError("invalid number")


def parse(text):
    return json.loads(text, object_pairs_hook=unique, parse_float=Decimal, parse_constant=reject)


def read(path):
    with path.open("rb") as f:
        data = f.read(MAX_BYTES + 1)
    require(0 < len(data) <= MAX_BYTES, "empty or oversized file")
    return data.decode("utf-8")


def identifier(text):
    require(re.fullmatch(r"[1-9][0-9]{0,9}", text) and int(text) < 2**32, "invalid ID")
    return int(text)


def recorded(log, digest, size):
    found = []
    for line in log.splitlines():
        if not line.strip():
            continue
        record = parse(line)
        require(isinstance(record, dict), "invalid retrieval record")
        if record.get("sha256") == digest:
            found.append(record)
    require(len(found) == 1, "need exactly one retrieval record with this response SHA-256")
    record = found[0]
    url, utc = record.get("url"), record.get("utc")
    require(isinstance(url, str) and isinstance(utc, str), "incomplete retrieval record")
    require(record.keys() <= {"url", "utc", "sha256", "size", "count", "file", "seconds"},
            "unsupported retrieval record")
    if "size" in record:
        require(type(record["size"]) is int and record["size"] == size, "wrong response size")
    require(datetime.fromisoformat(utc).utcoffset() == timedelta(0), "expected UTC retrieval time")
    return record


def profile(kind, hero, start, end):
    first, last = date.fromisoformat(start), date.fromisoformat(end)
    epoch = date(1970, 1, 1)
    require(epoch <= first <= last, "invalid UTC dates")
    expected = {
        "hero_ids": str(hero),
        "min_unix_timestamp": str((first - epoch).days * DAY),
        "max_unix_timestamp": str((last - epoch).days * DAY + DAY - 1),
    }
    if kind == "item-wpa-stats":
        require((last - first).days < 62, "WPA window exceeds 62 days")
        expected["half_life_days"] = "0"
    else:
        expected.update(game_mode="normal", match_mode="ranked,unranked")
    return expected


def scope(url, hero, start, end):
    """Match a deliberately narrow request profile. No implicit buckets or extra filters."""
    endpoint, _, query = url.partition("?")
    require(endpoint in (BASE + "item-stats", BASE + "item-wpa-stats"), "unsupported endpoint")
    require(re.fullmatch(r"[a-z0-9_,=&%]+", query, re.I | re.ASCII), "invalid query")
    params = unique(parse_qsl(query, strict_parsing=True, keep_blank_values=True, max_num_fields=12))
    kind = endpoint.removeprefix(BASE)
    allowed = None
    if kind == "item-wpa-stats" and "item_ids" in params:
        items = [identifier(v) for v in params.pop("item_ids").split(",")]
        allowed = set(items)
        require(len(allowed) == len(items), "duplicate item filter")
    require(params == profile(kind, hero, start, end), "hero, dates or query profile do not match")
    return kind, allowed


def select(rows, wanted, allowed):
    require(isinstance(rows, list), "expected an array")
    indexed = {}
    for row in rows:
        require(isinstance(row, dict), "invalid item row")
        item = row.get("item_id")
        require(type(item) is int and 0 < item < 2**32, "invalid item_id")
        require(type(row.get("bucket")) is int and row["bucket"] == 0, "expected ungrouped rows")
        require(item not in indexed, "duplicate item row")
        require(allowed is None or item in allowed, "row outside item filter")
        indexed[item] = row
    require(all(item in indexed for item in wanted), "requested item missing")
    return [indexed[item] for item in wanted]


def count(row, field):
    n = row.get(field)
    require(type(n) is int and 0 <= n < 2**63, "invalid " + field)
    return n


def number(row, field):
    n = row.get(field)
    require(type(n) in (int, Decimal), "missing or invalid " + field)
    n = Decimal(n)
    require(n.is_finite() and n.copy_abs() < 10**12, "out of range " + field)
    return n


def rounded(value, scale):
    return value.quantize(Decimal(scale), rounding=ROUND_HALF_UP)


def measurements(kind, row):
    if kind == "item-wpa-stats":
        require(row.get("hero_wpa_raw") is None and row.get("hero_weight") is None,
                "unexpected hero bucket fields")
        low, mid, high = (number(row, key) for key in ("wpa_low", "wpa", "wpa_high"))
        purchases = count(row, "purchases")
        require(purchases > 0 and low <= mid <= high and -100 <= mid <= 100,
                "invalid WPA sample or interval")
        return {
            "wpa": (rounded(mid, ".001"), "pt"),
            "wpa_low": (rounded(low, ".001"), "pt"),
            "wpa_high": (rounded(high, ".001"), "pt"),
            "purchases": (purchases, "purchases"),
        }
    wins, losses, matches = (count(row, k) for k in ("wins", "losses", "matches"))
    seconds = number(row, "avg_buy_time_s")
    require(matches > 0 and wins + losses == matches and seconds >= 0, "invalid sample or buy time")
    return {
        "wins": (wins, "wins"),
        "losses": (losses, "losses"),
        "matches": (matches, "matches"),
        "win_rate": (rounded(Decimal(wins) * 100 / matches, ".01"), "%"),
        "avg_buy_time_s": (rounded(seconds, ".01"), "s"),
    }


def selection(kind, items, checks):
    requested = [identifier(i) for i in items]
    require(requested and len(set(requested)) == len(requested), "need distinct item IDs")
    fields = ({"wpa", "wpa_low", "wpa_high", "purchases"} if kind == "item-wpa-stats"
              else {"wins", "losses", "matches", "win_rate", "avg_buy_time_s"})
    for item, field, value, unit in checks:
        require(identifier(item) in requested and field in fields, "check outside selected items or fields")
        require(re.fullmatch(r"[+-]?[0-9]{1,20}(?:\.[0-9]{1,12})?", value), "invalid check value")
    return requested


def verify(body, log, hero, start, end, items, checks):
    original = body.encode("utf-8")
    digest = hashlib.sha256(original).hexdigest()
    record = recorded(log, digest, len(original))
    url = record["url"]
    kind, allowed = scope(url, identifier(hero), start, end)
    requested = selection(kind, items, checks)
    data = parse(body)
    rows = select(data, requested, allowed)
    if "count" in record:
        require(type(record["count"]) is int and record["count"] == len(data), "wrong row count")
    facts = {row["item_id"]: measurements(kind, row) for row in rows}
    mismatches = []
    for i, (item, field, value, unit) in enumerate(checks, 1):
        target = identifier(item)
        expected, expected_unit = facts[target][field]
        if Decimal(value) != expected or unit != expected_unit:
            mismatches.append({"check": i, "item_id": target, "field": field,
                               "expected": f"{expected} {expected_unit}"})
    result = {
        "url": url, "utc": record["utc"], "sha256": digest, "hero_id": int(hero),
        "utc_days": [start, end], "endpoint": kind,
        "scope": "normal, ranked + unranked, no rank filter",
        "rows": [{"item_id": item, **{k: f"{n} {u}" for k, (n, u) in values.items()}}
                 for item, values in facts.items()],
        "checks": len(checks), "mismatches": mismatches,
    }
    if kind == "item-wpa-stats":
        result["comparison"] = ("Experimental, no age decay. Other purchases at the same hero, "
                                "tier, game time and estimated win probability. Not head-to-head.")
        for row, output in zip(rows, result["rows"]):
            output["interval_contains_zero"] = row["wpa_low"] <= 0 <= row["wpa_high"]
    return result


def order_paths(hero, start, end, items, checks):
    require(len(items) == 2 and not checks, "order requires two items and no --check")
    selection("item-stats", items, checks)
    params = profile("item-stats", identifier(hero), start, end)
    params.update(bucket="no_bucket", corrupted_items="exclude", min_matches="1",
                  include_item_ids=",".join(items))
    path = "/v1/analytics/item-stats?" + "&".join(f"{k}={v}" for k, v in params.items())
    forward = "&item_order=" + ",".join(items)
    reverse = "&item_order=" + ",".join(reversed(items))
    return {"all": path, "ab": path + forward, "ba": path + reverse,
            "common": path + forward + reverse}


def order_sample(body, ids):
    data = parse(body)
    if data == []:
        return None
    a, b = select(data, ids, None)
    # Other items can have more rows than either selected item due to rebuys.
    for row in (a, b):
        measurements("item-stats", row)
    require(all(a[key] == b[key] for key in ("matches", "wins", "losses")),
            "different samples for the two items")
    # Sum before rounding. API averages are doubles, event times are in seconds.
    totals = []
    for row in (a, b):
        seconds = number(row, "avg_buy_time_s") * row["matches"]
        whole = rounded(seconds, "1")
        require(abs(seconds - whole) < Decimal("0.0001"), "cannot recover whole-second totals")
        totals.append(int(whole))
    return a["wins"], a["losses"], *totals


def order_result(samples, ids, sources):
    overall, ab, ba, common = samples
    require(overall and ab and ba, "missing purchase order sample")
    # An empty common response alone is not evidence of zero overlap.
    shared = common or (0, 0, 0, 0)
    require(all(x + y - c == n for n, x, y, c in zip(overall, ab, ba, shared)),
            "inconsistent counts or buy times across queries")
    if common:
        require(common[2] == common[3], "ambiguous common purchase times")
    groups = []
    for first, row in enumerate((ab, ba)):
        wins, losses, ta, tb = (x - c for x, c in zip(row, shared))
        matches = wins + losses
        require(min(wins, losses, ta, tb) >= 0 and matches > 0, "no comparable exclusive samples")
        totals = (ta, tb)
        # Order uses first occurrences, but means include rebuys. No minimum gap per row.
        require(totals[first] < totals[1 - first], "cannot confirm order from mean purchase times")
        times = {}
        for item, total in zip(ids, totals):
            m, s = divmod(int(rounded(Decimal(total) / matches, "1")), 60)
            times[item] = f"{m}:{s:02d}"
        groups.append({"first_id": ids[first], "matches": matches, "wins": wins,
                       "win_rate": f"{rounded(Decimal(wins) * 100 / matches, '.01')}%",
                       "estimated_mean_mm_ss": times})
    a, b = groups
    # Cross-multiply before rounding. Subtracting recurring decimals can lose a half tie.
    num = b["wins"] * a["matches"] - a["wins"] * b["matches"]
    den = a["matches"] * b["matches"]
    hundredths = (20000 * abs(num) + den) // (2 * den)
    delta = Decimal(-hundredths if num < 0 else hundredths).scaleb(-2)
    return {"both_items": overall[0] + overall[1], "common_excluded": sum(shared[:2]),
            "common_response_empty": common is None, "exclusive": groups,
            "ba_minus_ab_pp": str(delta),
            "interpretation": "Estimates assume all four queries reflect the same snapshot. "
                              "Separate cache updates can reverse the lead even when totals balance. "
                              "Order uses first recorded times. Only reported ties are subtracted. "
                              "Counts (including matches), win rates and mean times use purchase rows, "
                              "which can include rebuys. "
                              "Unique matches, consecutive buys and causation are unverified.",
            "sources": sources}


def read_order(folder, hero, start, end, items, checks):
    paths = order_paths(hero, start, end, items, checks)
    lines = read(folder / "request.jsonl").splitlines()
    require(len(lines) == len(paths), "incomplete order snapshot")
    ids = list(map(int, items))
    samples, sources = [], {}
    for (name, path), line in zip(paths.items(), lines):
        body = read(folder / (name + ".json"))
        raw = body.encode("utf-8")
        record = recorded(line, hashlib.sha256(raw).hexdigest(), len(raw))
        require(set(record) == {"url", "utc", "sha256", "size"}, "unexpected order record")
        require(record["url"] == BASE + path.removeprefix("/v1/analytics/"), "wrong order query")
        samples.append(order_sample(body, ids))
        sources[name] = {"url": record["url"], "utc": record["utc"]}
    return order_result(samples, ids, sources)


def capture(mode, folder, hero, start, end, items, checks):
    if mode == "order":
        paths = order_paths(hero, start, end, items, checks)
    else:
        require(mode in ("wpa", "stats"), "choose wpa, stats or order")
        kind = "item-wpa-stats" if mode == "wpa" else "item-stats"
        params = profile(kind, identifier(hero), start, end)
        selection(kind, items, checks)
        require(len(items) <= 100, "select at most 100 items")
        if mode == "wpa":
            params["item_ids"] = ",".join(items)
        paths = {"response": "/v1/analytics/" + kind + "?" + "&".join(f"{k}={v}" for k, v in params.items())}
    scripts = Path(__file__).resolve().parent
    require(not folder.is_symlink() and not folder.is_junction(), "choose a new directory")
    folder = folder.resolve()
    require(not folder.is_relative_to(scripts.parent), "choose a new directory outside the skill")
    sys.path.insert(0, str(scripts))
    if "deadlock_api" in sys.modules and getattr(sys.modules["deadlock_api"], "__file__", None) != str(scripts / "deadlock_api.py"):
        raise ImportError("Conflicting deadlock_api module. Run this CLI in an isolated Python process.")
    import deadlock_api as api

    # Reserve an unused directory. Only the final record makes the response reusable.
    try:
        # On Windows 0700 replaces inherited ACLs and can lock out the sandbox that created DIR.
        folder.mkdir(mode=0o777 if sys.platform == "win32" else 0o700)
    except OSError:
        raise ValueError("choose a new directory under an existing, writable parent") from None
    logs = []
    try:
        for name, path in paths.items():
            try:
                raw = api.get_json(path, MAX_BYTES)
            except api.Failure as exc:
                raise ValueError(str(exc)) from None
            logs.append(json.dumps({"url": "https://" + api.HOST + path, "utc": datetime.now(UTC).isoformat(),
                                    "sha256": hashlib.sha256(raw).hexdigest(), "size": len(raw)}))
            body = raw.decode("utf-8")
            require(isinstance(parse(body), list), "expected an array")
            api.atomic_write_bytes(folder / (name + ".json"), raw)
        api.atomic_write_bytes(folder / "request.jsonl", ("\n".join(logs) + "\n").encode())
    except BaseException:
        # A partial body without the record is never accepted. Do not delete files we do not own.
        with suppress(OSError):
            folder.rmdir()
        raise
    if mode == "order":
        return read_order(folder, hero, start, end, items, checks)
    return verify(body, logs[0], hero, start, end, items, checks)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--record", nargs=2, type=Path, metavar=("BODY", "LOG"), help="offline JSON and retrieval JSONL")
    source.add_argument("--fetch", nargs=2, metavar=("KIND", "DIR"), help="new directory, wpa/stats (1 GET) or order (4 GETs)")
    source.add_argument("--order-record", type=Path, metavar="DIR", help="offline order snapshot")
    parser.add_argument("hero", help="expected hero ID")
    parser.add_argument("start", help="first UTC day YYYY-MM-DD")
    parser.add_argument("end", help="last UTC day YYYY-MM-DD inclusive")
    parser.add_argument("items", nargs="+", help="expected item IDs")
    parser.add_argument("--check", action="append", nargs=4, default=[],
                        metavar=("ITEM", "FIELD", "VALUE", "UNIT"))
    args = parser.parse_args()
    try:
        query = args.hero, args.start, args.end, args.items, args.check
        if args.order_record:
            result = read_order(args.order_record, *query)
        elif args.fetch:
            result = capture(args.fetch[0], Path(args.fetch[1]), *query)
        else:
            result = verify(read(args.record[0]), read(args.record[1]), *query)
    except (OSError, ValueError, RecursionError, ArithmeticError) as exc:
        error = str(exc) if type(exc) is ValueError else "unreadable or invalid input"
        print(json.dumps({"error": error}), file=sys.stderr)
        return 2
    print(json.dumps(result))
    return 1 if result.get("mismatches") else 0


if __name__ == "__main__":
    sys.exit(main())
