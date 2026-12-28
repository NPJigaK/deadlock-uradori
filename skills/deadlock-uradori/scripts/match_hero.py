# SPDX-License-Identifier: PolyForm-Strict-1.0.0
"""Checked hero observations, interval comparisons and net worth swings."""

from bisect import bisect_left, bisect_right
from collections import Counter, namedtuple

from match_state import (assets, clock, clock_arg, death_time, killer_slot, number, require, roster,
                         sample_time, sample_times)


def valid_asset_id(value):
    return number(value) and 0 < value < 0xffffffff


def identity(hero_id, names):
    hero = {"id": hero_id}
    if hero_id in names:
        hero["name"] = names[hero_id]
    return hero


def observations(rows, timestamp):
    """Keep unambiguous times even if another row is malformed or duplicated."""
    if rows is None:
        return {}, set(), "missing"
    if not isinstance(rows, list):
        return {}, set(), "invalid"
    by_time, duplicates = {}, set()
    status = "complete"
    for row in rows:
        try:
            t = timestamp(row)
        except ValueError:
            status = "invalid"
            continue
        if t in by_time or t in duplicates:
            status = "invalid"
            duplicates.add(t)
            by_time.pop(t, None)
        else:
            by_time[t] = row
    return by_time, duplicates, status


def events_for(players, sides, target, end, opponents):
    events = []
    credit_gaps = []
    status = {"kills": "complete", "deaths": "complete"}
    for player in players:
        victim = player["player_slot"]
        if victim != target and sides[victim] == sides[target]:
            continue
        metric = "deaths" if victim == target else "kills"
        rows, _, state = observations(player.get("death_details"), lambda row: death_time(row, end))
        if state == "invalid" or status[metric] == "complete":
            status[metric] = state
        for t, row in rows.items():
            try:
                killer = killer_slot(row, victim, sides)
            except ValueError:
                killer = None
            if victim == target:
                kind = "death"
                if killer == 0:
                    kind = "uncredited_death"
                elif killer == victim:
                    kind = "self_death"
                elif killer is None:
                    kind = "unknown_death"
                opponent = opponents.get(killer)
            elif killer == target:
                kind, opponent = "kill", opponents.get(victim)
            else:
                if killer is None or killer == victim:
                    credit_gaps.append(t)
                continue
            events.append((t, kind, opponent))
    events.sort(key=lambda event: event[0])
    return events, status, credit_gaps


def measure(row, key, duplicate=False):
    value = row.get(key)
    if duplicate or (value is not None and not number(value)):
        return None, "invalid"
    return value, "missing" if value is None else "ok"


def check(sample, log, state, log_status):
    if "invalid" in (state, log_status):
        return "invalid"
    if state == "missing" or log_status == "missing":
        return "missing"
    return "agrees" if sample == log else "conflict"


def interval(left, right):
    result = {"from": left["time"], "to": right["time"], "net_worth": None}
    if left["net_worth"] is not None and right["net_worth"] is not None:
        result["net_worth"] = right["net_worth"] - left["net_worth"]
    for key in ("kills", "deaths"):
        a, b = left[key], right[key]
        log = b["log"] - a["log"]
        sample = None if a["sample"] is None or b["sample"] is None else b["sample"] - a["sample"]
        checks = (a["check"], b["check"])
        if sample is not None and sample < 0:
            sample = None
            state = "invalid"
        elif "invalid" in checks:
            state = "invalid"
        elif "missing" in checks:
            state = "missing"
        elif sample != log:
            state = "conflict"
        elif "conflict" in checks:
            state = "only_delta_agrees"
        else:
            state = "agrees"
        result[key] = {"sample": sample, "log": log, "check": state}
    return result


def mark_credit_gaps(schedule, samples, intervals, credit_gaps):
    # A gap affects all later cumulative checks but only its own (start, end] change.
    affected = {bisect_left(schedule, t) for t in credit_gaps}
    first = min(affected)
    for point in samples[first:]:
        point["kills"]["check"] = "invalid"
    for i, change in enumerate(intervals, 1):
        kills = change["kills"]
        if i in affected:
            kills["check"] = "invalid"
        elif i > first and kills["check"] == "agrees":
            kills["check"] = "only_delta_agrees"


def scores(schedule, rows, duplicates, events, log_status, credit_gaps):
    times = {"kills": [], "deaths": []}
    for t, kind, _ in events:
        times["kills" if kind == "kill" else "deaths"].append(t)
    samples = []
    for t in schedule:
        row = rows.get(t, {})
        wealth, asset_state = measure(row, "net_worth", t in duplicates)
        point = {"time": clock(t), "net_worth": wealth}
        if asset_state == "invalid":
            point["net_worth_status"] = asset_state
        for key in times:
            value, score_state = measure(row, key, t in duplicates)
            count = bisect_right(times[key], t)
            point[key] = {"sample": value, "log": count,
                          "check": check(value, count, score_state, log_status[key])}
        samples.append(point)
    # Compare changes before marking cumulative counts with uncertain kill credit.
    intervals = [interval(a, b) for a, b in zip(samples, samples[1:])]
    if credit_gaps:
        mark_credit_gaps(schedule, samples, intervals, credit_gaps)
    return samples, intervals


def adjacent(schedule, start, stop):
    if stop == "end":
        stop = schedule[-1]
    if number(start) and number(stop) and (start, stop) in zip(schedule, schedule[1:]):
        return start, stop


def order_events(events):
    events.sort(key=lambda event: clock_arg(event["time"]))
    counts = Counter(event["time"] for event in events)
    for event in events:
        if counts[event["time"]] > 1:
            event["order"] = "unknown"


def series(player, end, events, log_status, credit_gaps, window):
    schedule = sample_times(end)
    rows, duplicates, state = observations(player.get("stats"), lambda row: sample_time(row, schedule))
    if state == "complete" and len(rows) != len(schedule):
        state = "missing"
    samples, intervals = scores(schedule, rows, duplicates, events, log_status, credit_gaps)
    coverage = log_status
    if credit_gaps:
        log_status = dict(log_status, kills="invalid")
    totals = {"checks": {}, "log_checks": {}}
    for key in ("net_worth", "kills", "deaths"):
        value, total_state = measure(player, key)
        last, sample_state = measure(rows.get(end, {}), key, end in duplicates)
        totals[key] = value
        totals["checks"][key] = check(value, last, total_state, sample_state)
        if key != "net_worth":
            totals["log_checks"][key] = check(value, samples[-1][key]["log"], total_state, log_status[key])
    if window is not None:
        start, stop = window
        events = [event for event in events if start < event[0] <= stop]
        if any(start < t <= stop for t in credit_gaps):
            coverage = dict(coverage, kills="invalid")
    events = [{"time": clock(t), "kind": kind, "opponent": other} for t, kind, other in events]
    if window is None:
        return dict(log_status=log_status, events=events, sample_status=state, samples=samples,
                    totals=totals, intervals=intervals)
    order_events(events)
    out = dict(log_status=coverage, events=events, interval=intervals[schedule.index(start)])
    if stop == end:
        out.update(end_sample=samples[-1], totals=totals)
    return out


def report(info, match_id, hero_id, names, *, window=None):
    if isinstance(hero_id, str):
        if not names:
            return {"error": "catalog_unavailable"}
        ids = [i for i, name in names.items() if name.casefold() == hero_id.casefold()]
        if len(ids) != 1:
            return {"error": "unknown_or_ambiguous_name"}
        hero_id = ids[0]
    require(valid_asset_id(hero_id))
    sides = roster(info, match_id)
    end = info["duration_s"]
    out = {"match_id": match_id, "duration": clock(end), "hero": identity(hero_id, names),
           "winner": f"team{info['winning_team']}"}
    players = info["players"]
    ids = {p["player_slot"]: p["hero_id"] for p in players if valid_asset_id(p.get("hero_id"))}
    counts = Counter(ids.values())
    if counts[hero_id] > 1:
        return dict(out, status="ambiguous")
    if not counts[hero_id]:
        return dict(out, status="not_found" if len(counts) == len(players) else "unknown")
    player = next(p for p in players if ids.get(p["player_slot"]) == hero_id)
    if window is not None:
        schedule = sample_times(end)
        window = adjacent(schedule, *window)
        if window is None:
            return {"status": "not_adjacent", "scheduled": list(map(clock, schedule))}
    target = player["player_slot"]
    opponents = {slot: identity(value, names) for slot, value in ids.items()
                 if sides[slot] != sides[target] and counts[value] == 1}
    events, log_status, credit_gaps = events_for(players, sides, target, end, opponents)
    out.update(status="ok", team=f"team{sides[target]}")
    out.update(series(player, end, events, log_status, credit_gaps, window))
    return out


def item_definitions(catalog):
    if catalog is None:
        return {}, "missing"
    if not isinstance(catalog, list) or not catalog or not all(
            isinstance(row, dict) and valid_asset_id(row.get("id")) for row in catalog):
        return {}, "invalid"
    counts = Counter(row["id"] for row in catalog)
    return {row["id"]: row for row in catalog if counts[row["id"]] == 1}, "complete"


ItemWindow = namedtuple("ItemWindow", ("candidates", "status"))


def item_window(out, info):
    """Select candidate (time, ID) pairs before requesting item definitions."""
    hero_id = out["hero"]["id"]
    player = next(p for p in info["players"] if valid_asset_id(p.get("hero_id")) and p["hero_id"] == hero_id)
    rows = player.get("items")
    if not isinstance(rows, list):
        return ItemWindow([], "missing" if rows is None else "invalid")
    start, stop = (clock_arg(out["interval"][key]) for key in ("from", "to"))
    candidates, status = [], "complete"
    for row in rows:
        try:
            t = death_time(row, info["duration_s"])
        except ValueError:
            status = "partial"
            continue
        if not start < t <= stop:
            continue
        key = row.get("item_id")
        if not valid_asset_id(key):
            status = "partial"
            continue
        candidates.append((t, key))
    return ItemWindow(candidates, status)


def add_items(out, selection, catalog):
    """Classify only recorded candidates. An empty window needs no catalog."""
    candidates, status = selection
    if not candidates:
        out["items_status"] = status
        return
    definitions, catalog_status = item_definitions(catalog)
    if status == "complete":
        status = catalog_status
    seen = set()
    for t, key in candidates:
        definition = definitions.get(key, {})
        kind, name = definition.get("type"), definition.get("name")
        if kind in ("ability", "weapon"):
            continue
        if (t, key) in seen:
            status = "partial"
            continue
        seen.add((t, key))
        if kind == "upgrade" and isinstance(name, str) and len(name) <= 100 and name.strip() and name.isprintable():
            event = {"kind": "item", "item": {"id": key, "name": name}}
        else:
            event = {"kind": "unclassified", "item": {"id": key}}
            if status == "complete":
                status = "partial"
        out["events"].append(dict(event, time=clock(t)))
    out["items_status"] = status
    order_events(out["events"])


COUNTERS = ("assists", "neutral_kills", "creep_kills", "player_damage")


def leaders(rows, incomplete_logs):
    """Compare only complete fields. Keep ties and conflicting sources separate."""
    def top(values):
        if None in values:
            return None
        peak = max(values)
        ids = [row["hero"]["id"] for row, value in zip(rows, values) if value == peak]
        return {"value": peak, "hero_ids": sorted(ids)}

    result = {key: top([row[key] for row in rows]) for key in ("net_worth", *COUNTERS)}
    for key in ("kills", "deaths"):
        result[key] = {"sample": top([row[key]["sample"] for row in rows]),
                       "log": None if key in incomplete_logs else top([row[key]["log"] for row in rows])}
    return result


def distinct_heroes(players):
    ids = [p.get("hero_id") for p in players]
    return all(map(valid_asset_id, ids)) and len(set(ids)) == len(players)


def end_assets(player, row, duplicate):
    last, state = measure(row, "net_worth", duplicate)
    total, total_state = measure(player, "net_worth")
    return check(last, total, state, total_state), last, total


def swings(info, match_id):
    """Compare adjacent snapshots without making kill attribution a precondition."""
    sides = roster(info, match_id)
    players, end, winner = info["players"], info["duration_s"], info["winning_team"]
    if not distinct_heroes(players):
        return {"status": "ambiguous_roster"}
    samples = {t: {} for t in sample_times(end)}
    heroes = {p["player_slot"]: p["hero_id"] for p in players}
    checks = set()
    for p in players:
        rows, duplicates, _ = observations(p.get("stats"), lambda row: sample_time(row, samples))
        for t, row in rows.items():
            samples[t][p["player_slot"]] = row
        status, _, _ = end_assets(p, rows.get(end, {}), end in duplicates)
        checks.add(status)

    def point_at(t, rows, previous, last_lead):
        totals = assets(rows, sides)
        gap = totals[winner] - totals[1-winner] if totals else None
        point = {"time": clock(t), "gap": gap, "change": None}
        if previous is not None and gap is not None:
            prior_gap, prior_rows = previous
            change = gap - prior_gap
            point["change"] = change
            if change:
                team = winner if change > 0 else 1-winner
                gains = {heroes[s]: rows[s]["net_worth"] - prior_rows[s]["net_worth"]
                         for s in sides if sides[s] == team}
                gain = max(gains.values())
                point.update(gaining_team=f"team{team}", gain=gain,
                             heroes=[{"id": h} for h in sorted(gains) if gains[h] == gain])
                if last_lead and last_lead * gap < 0:
                    point["overtake"] = True
        return point

    status = next(k for k in ("conflict", "invalid", "missing", "agrees") if k in checks)
    points = []
    previous = last_lead = alternative = None
    for t, rows in samples.items():
        point = point_at(t, rows, previous, last_lead)
        # Compare both records to the same preceding observation, never to each other.
        if t == end and status == "conflict" and point["change"] is not None:
            final = {p["player_slot"]: p for p in players}
            alternative = point_at(t, final, previous, last_lead)
        points.append(point)
        gap = point["gap"]
        # A tie retains the last known side. A gap in coverage breaks the chain.
        if gap != 0:
            last_lead = gap
        previous = (gap, rows) if gap is not None else None

    if not any(p["change"] is not None for p in points):
        return {"status": "no_paired_samples"}
    out = dict(status="ok", winner=f"team{winner}", points=points, end_check=status)
    if status != "agrees":
        out["unverified_end"] = points.pop()
    if alternative is not None and alternative["change"] is not None:
        out["end_from_totals"] = alternative
    largest = max(abs(p["change"] or 0) for p in points)
    for point in points:
        if largest and abs(point["change"] or 0) == largest:
            point["largest"] = True
    return out


def compare(info, match_id, start, stop):
    """Use the scheduled pair as requested, never bridge a missing endpoint."""
    sides = roster(info, match_id)
    end = info["duration_s"]
    schedule = sample_times(end)
    pair = adjacent(schedule, start, stop)
    if pair is None:
        return {"status": "not_adjacent", "scheduled": list(map(clock, schedule))}
    start, stop = pair
    players = info["players"]
    if not distinct_heroes(players):
        return {"status": "ambiguous_roster"}

    rows = []
    incomplete_logs = set()
    for p in sorted(players, key=lambda p: (p["team"], p["hero_id"])):
        stats, duplicates, _ = observations(p.get("stats"), lambda row: sample_time(row, schedule))
        events, coverage, gaps = events_for(players, sides, p["player_slot"], end, {})
        incomplete_logs.update(key for key, status in coverage.items() if status != "complete")
        if any(start < t <= stop for t in gaps):
            incomplete_logs.add("kills")
        _, (change,) = scores([start, stop], stats, duplicates, events, coverage, gaps)
        row = {"hero": {"id": p["hero_id"]}, "team": f"team{p['team']}",
               "net_worth": change["net_worth"], "kills": change["kills"], "deaths": change["deaths"]}
        left, right = stats.get(start, {}), stats.get(stop, {})
        for key in COUNTERS:
            a, b = left.get(key), right.get(key)
            row[key] = b - a if number(a) and number(b) and b >= a else None
        if stop == end:
            row["end_check"], last, total = end_assets(p, right, end in duplicates)
            if row["end_check"] != "agrees":
                row.update(end_sample=last, final_total=total)
        rows.append(row)
    if not any(row[key] is not None for row in rows for key in ("net_worth", *COUNTERS)) and not any(
            row[key]["sample"] is not None for row in rows for key in ("kills", "deaths")):
        return {"status": "no_paired_samples"}
    return {"status": "ok", "from": clock(start), "to": clock(stop),
            "winner": f"team{info['winning_team']}", "leaders": leaders(rows, incomplete_logs), "rows": rows}
