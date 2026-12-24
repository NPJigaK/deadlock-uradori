# SPDX-License-Identifier: PolyForm-Strict-1.0.0
"""Find one checked win from a kill deficit in a bounded public match sample."""

import argparse
from collections import Counter
from datetime import date, datetime, UTC
import json
from pathlib import Path
import sys

SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS))
if "matches" in sys.modules and getattr(sys.modules["matches"], "__file__", None) != str(SCRIPTS / "matches.py"):
    raise ImportError("Conflicting matches module. Run this CLI in an isolated Python process.")
import matches
from match_state import assets as team_assets, clock_arg, number, require, samples_by_slot, timeline

SIZE = 60
LIMIT = 1024 * 1024
TEAMS = {"Team0": 0, "Team1": 1}


def day_path(day):
    start = (day - date(1970, 1, 1)).days * 86400
    return ("/v1/matches/metadata?game_mode=normal&match_mode=ranked&min_duration_s=1200"
            f"&min_unix_timestamp={start}&max_unix_timestamp={start+86399}"
            f"&order_by=match_id&order_direction=desc&limit={SIZE}&include_info=true&include_player_kda=true"
            "&extra_player_columns=death_details.game_time_s,death_details.killer_player_slot,"
            "stats.time_stamp_s,stats.kills,stats.deaths,stats.net_worth")


def column(player, name, length):
    # Never shift values across timestamps when one parallel column is short.
    values = player.get(name)
    return values if isinstance(values, list) and len(values) == length else [None] * length


def start_utc(row):
    return datetime.strptime(row["start_time"], "%Y-%m-%d %H:%M:%S").replace(tzinfo=UTC)


def to_info(row, start=None):
    """Normalize the bulk projection into the format consumed by match_state."""
    require(row["not_scored"] is False and row["match_outcome"] == "TeamWin"
            and row["match_mode"] == "Ranked" and row["game_mode"] == "Normal")
    players = []
    require(isinstance(row["players"], list))
    for p in row["players"]:
        require(isinstance(p, dict))
        times = p["stats_time_stamp_s"]
        require(isinstance(times, list))
        stats = [{"time_stamp_s": t} for t in times]
        for key in ("kills", "deaths", "net_worth"):
            for item, value in zip(stats, column(p, "stats_" + key, len(times))):
                item[key] = value
        deaths = p.get("death_details_game_time_s")
        killers = p.get("death_details_killer_player_slot")
        events = None
        if isinstance(deaths, list) and isinstance(killers, list) and len(deaths) == len(killers):
            events = [dict(game_time_s=t, killer_player_slot=k) for t, k in zip(deaths, killers)]
        players.append(dict(player_slot=p["player_slot"], team=TEAMS[p["team"]], kills=p.get("kills"),
                            deaths=p.get("deaths"), stats=stats, death_details=events))
    return dict(match_id=row["match_id"], duration_s=row["duration_s"], start_time=int((start or start_utc(row)).timestamp()),
                winning_team=TEAMS[row["winning_team"]], game_mode=1, match_mode=4, match_outcome=0,
                not_scored=False, players=players)


def observation(info, second):
    try:
        at, _ = timeline(info, info["match_id"])
        return at(second)
    except ValueError:
        # Unsupported kill attribution (e.g. self-kill) cannot invalidate an
        # independently observed asset deficit that rules this match out.
        sides, samples = samples_by_slot(info, info["match_id"])
        values = team_assets(samples.get(second, {}), sides)
        point = {"score_status": "unsupported"}
        if values:
            w = info["winning_team"]
            point["net_worth"] = {"winner_minus_other": values[w] - values[1-w]}
        return point


def select(batch, day, second, kills, assets):
    require(isinstance(batch, list) and len(batch) == SIZE)
    prev = 2**63
    first = None
    checks = Counter()
    counts = dict(eligible=0, unresolved=0, excluded_by_kills=0, excluded_by_assets=0)
    wealth = []
    for row in batch:
        require(isinstance(row, dict))
        key = row["match_id"]
        start = start_utc(row)
        require(matches.valid_id(key) and key < prev and row["match_mode"] == "Ranked"
                and row["game_mode"] == "Normal" and number(row["duration_s"]) and row["duration_s"] >= 1200
                and start.date() == day)
        prev = key
        try:
            info = to_info(row, start)
            point = observation(info, second)
        except (KeyError, TypeError, ValueError):
            point = {"score_status": "unsupported"}
        checks[point["score_status"]] += 1
        kd = point.get("kills", {}).get("winner_minus_other")
        nw = point.get("net_worth", {}).get("winner_minus_other")
        if nw is not None:
            wealth.append(nw)
        if assets is not None and nw is not None and nw > -assets:
            counts["excluded_by_assets"] += 1
        elif kd is not None and kd > -kills:
            counts["excluded_by_kills"] += 1
        elif kd is None or (assets is not None and nw is None):
            counts["unresolved"] += 1
        else:
            counts["eligible"] += 1
            if first is None:
                first = info
    if counts["unresolved"]:
        # Do not cache a broken projection as an empty search result.
        require(checks["unsupported"] + checks["missing"] + checks["totals_missing"] < SIZE)
        require(assets is None or wealth)
    counts.update(utc_day=day.isoformat(), sample=SIZE, kill_record_status=dict(checks))
    if assets is not None:
        counts.update(asset_samples=len(wealth), minimum_winner_minus_other=min(wealth, default=None))
    return counts, first


def kill_evidence(players, second, bounds):
    """Compare by slot, including simultaneous deaths, without exporting identities."""
    return {p["player_slot"]: (
        p["kills"], p["deaths"],
        sorted((r["game_time_s"], r["killer_player_slot"]) for r in p["death_details"]
               if r["game_time_s"] <= second),
        sorted((r["time_stamp_s"], r["kills"], r["deaths"]) for r in p["stats"]
               if r["time_stamp_s"] in bounds)
    ) for p in players}


def asset_evidence(players, second):
    return {p["player_slot"]: r.get("net_worth") for p in players for r in p["stats"]
            if r["time_stamp_s"] == second}


def reconcile(bulk, detail, left, right, second):
    """Keep conflicts local to one metric at one time. Never fill a missing value."""
    if right.get("status") == "after_end":
        return right
    point = right.copy()
    a, b = bulk["players"], detail["players"]
    if "kills" in right:
        bounds = {clock_arg(t) for t in right["kd_checks"]}
        if "kills" not in left:
            point.pop("kills")
            point.update(score_status=left["score_status"], kd_checks=left["kd_checks"])
        elif left["kills"] != right["kills"] or kill_evidence(a, second, bounds) != kill_evidence(b, second, bounds):
            point.pop("kills")
            point["score_status"] = "sources_disagree"
    if "net_worth" in right:
        # The projection lacks final totals. At end the detail must pass its
        # own final-total check AND agree with every projected end sample.
        values = asset_evidence(a, second)
        if len(values) != 12 or not all(map(number, values.values())):
            point.pop("net_worth")
            point["asset_status"] = "missing"
        elif values != asset_evidence(b, second):
            point.pop("net_worth")
            point["asset_status"] = "sources_disagree"
    return point


def confirm(info, detail, times, assets):
    key = info["match_id"]
    left, _ = timeline(info, key)
    right, header = timeline(detail, key)
    mismatch = {"status": "sources_disagree"}
    if not number(detail.get("start_time")):
        return {"status": "detail_unavailable", "error": "invalid_start_time"}
    if (any(info[k] != detail[k] for k in ("start_time", "duration_s", "winning_team")) or
            {p["player_slot"]: p["team"] for p in info["players"]} !=
            {p["player_slot"]: p["team"] for p in detail["players"]}):
        return mismatch
    points = [reconcile(info, detail, left(t), right(t), info["duration_s"] if t == "end" else t)
              for t in times]
    first = points[0]
    if first.get("status") == "after_end":
        return {"status": "detail_unavailable", "error": "after_end"}
    if "kills" not in first or (assets is not None and "net_worth" not in first):
        reasons = {"score_status": first["score_status"]}
        if assets is not None:
            reasons["asset_status"] = first["asset_status"]
        status = "sources_disagree" if "sources_disagree" in reasons.values() else "detail_unavailable"
        return dict(status=status, **reasons)
    return dict(status="confirmed", match_id=key, winner=header["winner"], through_inclusive=points)


def search(topic, day, times, kills, assets, online):
    def read_batch(rows):
        summary, first = select(rows, day, times[0], kills, assets)
        return [row["match_id"] for row in rows], dict(summary, candidate=first)

    folder = topic / f"match-discovery-v1-{day}"
    with matches.cache_lock(topic, folder, online):
        result = matches.record(folder, day_path(day), LIMIT, SIZE, online, read_batch)
    first = result.pop("candidate", None)
    if "error" in result:
        result["status"] = "sample_unavailable"
    elif first is None:
        result["status"] = "no_verified_example" if result["unresolved"] else "none_in_sample"
    else:
        key = first["match_id"]

        def read_detail(doc):
            return [key], confirm(first, doc["match_info"], times, assets)

        folder = topic / f"match-state-v1-{key}"
        with matches.cache_lock(topic, folder, online):
            detail = matches.record(folder, matches.detail_path(key), matches.DETAIL_LIMIT, 1, online, read_detail)
        result["requests"] += detail["requests"]
        result["status"] = detail.get("status", "detail_unavailable")
        result["detail"] = detail
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    p.add_argument("topic", type=Path, help="private working directory outside the skill")
    p.add_argument("day", type=date.fromisoformat, help="UTC start date YYYY-MM-DD")
    p.add_argument("--at", type=clock_arg, nargs="+", action="extend", required=True,
                   help="filter at first M:SS, then check optional other times or end")
    p.add_argument("--kills-behind", type=int, required=True)
    p.add_argument("--assets-behind", type=int)
    p.add_argument("--fetch", action="store_true", help="allow at most two public GETs")
    args = p.parse_args()
    t = args.at[0]
    if type(t) is not int or not 180 <= t < 1200 or len(args.at) > 12 or args.kills_behind < 1:
        p.error("first time 3:00–19:59, up to 12 times, positive kill gap")
    if args.assets_behind is not None and (args.assets_behind < 1 or t not in (180, 360, 540, 720, 900)):
        p.error("positive asset deficit requires a sample at minute 3, 6, 9, 12 or 15")
    try:
        result = search(args.topic.resolve(), args.day, args.at, args.kills_behind, args.assets_behind, args.fetch)
    except (OSError, RuntimeError, ValueError):
        p.error("cannot use this private cache or topic")
    print(json.dumps(result, allow_nan=False, separators=(",", ":")))
    return int(result["status"] not in ("confirmed", "none_in_sample", "no_verified_example"))


if __name__ == "__main__":
    sys.exit(main())
