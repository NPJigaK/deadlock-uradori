# SPDX-License-Identifier: PolyForm-Strict-1.0.0
"""Checked game-clock facts from one public ranked match. No transport or file I/O."""

from bisect import bisect_left, bisect_right
from collections import Counter
import re


def clock_arg(text):
    if text == "end":
        return text
    if not re.fullmatch(r"[0-9]{1,4}:[0-5][0-9]", text):
        raise ValueError("expected M:SS or end")
    return int(text[:-3]) * 60 + int(text[-2:])


def clock(second):
    return f"{second // 60}:{second % 60:02}"


def number(n):
    return type(n) is int and 0 <= n < 2**63


def require(ok):
    if not ok:
        raise ValueError("unsupported match data")


def roster(info, match_id):
    """Validate the match and its twelve slots independently of recorded metrics."""
    require(isinstance(info, dict))
    end, winner = info.get("duration_s"), info.get("winning_team")
    require(number(info.get("match_id")) and info["match_id"] == match_id)
    require(number(end) and 0 < end <= 86400 and number(winner) and winner in (0, 1))
    require(info.get("not_scored") is False)
    for field, value in (("game_mode", 1), ("match_mode", 4), ("match_outcome", 0)):
        require(number(info.get(field)) and info[field] == value)
    players = info.get("players")
    require(isinstance(players, list) and len(players) == 12)
    sides = {}
    for p in players:
        require(isinstance(p, dict))
        slot, team = p.get("player_slot"), p.get("team")
        require(number(slot) and 1 <= slot <= 12 and slot not in sides)
        require(number(team) and team in (0, 1))
        sides[slot] = team
    require(Counter(sides.values()) == {0: 6, 1: 6})
    return sides


def sample_times(end):
    # Observed metadata profile. Do not bridge an absent scheduled sample.
    schedule = [s for s in (180, 360, 540, 720, 900) if s < end]
    schedule.extend(range(1200, end, 300))
    schedule.append(end)
    return schedule


def sample_time(row, schedule):
    require(isinstance(row, dict))
    t = row.get("time_stamp_s")
    require(number(t) and t in schedule)
    return t


def death_time(row, end):
    require(isinstance(row, dict))
    t = row.get("game_time_s")
    require(number(t) and t <= end)
    return t


def killer_slot(row, victim, sides):
    killer = row.get("killer_player_slot")
    require(number(killer))
    require(killer in (0, victim) or killer in sides and sides[killer] != sides[victim])
    return killer


def samples_by_slot(info, match_id):
    sides = roster(info, match_id)
    samples = {s: {} for s in sample_times(info["duration_s"])}
    for p in info["players"]:
        victim = p["player_slot"]
        require(isinstance(p["stats"], list))
        for row in p["stats"]:
            t = sample_time(row, samples)
            require(victim not in samples[t])
            samples[t][victim] = row
    return sides, samples


def assets(rows, sides):
    if len(rows) == 12 and all(number(r.get("net_worth")) for r in rows.values()):
        return [sum(r["net_worth"] for s, r in rows.items() if sides[s] == team) for team in (0, 1)]


def timeline(info, match_id):
    """Index validated events once. A score error must not turn into a zero."""
    sides, samples = samples_by_slot(info, match_id)
    schedule = list(samples)
    players, end, winner = info["players"], info["duration_s"], info["winning_team"]
    events = []
    self_kill = False
    for p in players:
        victim = p["player_slot"]
        require(isinstance(p["death_details"], list))
        seen = set()
        for death in p["death_details"]:
            t = death_time(death, end)
            require(t not in seen)
            killer = killer_slot(death, victim, sides)
            seen.add(t)
            if killer == victim:
                # Credit is ambiguous for this match. Keep independent asset samples.
                self_kill = True
                continue
            events.append((t, killer, victim))

    def consistent(row, slot):
        return (number(row.get("kills")) and number(row.get("deaths"))
                and row["kills"] == kills[slot] and row["deaths"] == deaths[slot])

    kills, deaths = Counter(), Counter()
    team_times = [[], []]
    uncredited = []
    events.sort()
    pos = 0
    checks, wealth = {}, {}
    for t, rows in samples.items():
        while pos < len(events) and events[pos][0] <= t:
            second, killer, victim = events[pos]
            deaths[victim] += 1
            if killer:
                kills[killer] += 1
                team_times[sides[killer]].append(second)
            else:
                uncredited.append(second)
            pos += 1
        if self_kill:
            checks[t] = "unsupported"
        elif len(rows) < 12 or any(r.get(k) is None for r in rows.values() for k in ("kills", "deaths")):
            checks[t] = "missing"
        elif not all(consistent(r, s) for s, r in rows.items()):
            checks[t] = "conflict"
        else:
            checks[t] = "agrees"
        if (values := assets(rows, sides)) is not None:
            wealth[t] = values

    totals_ok = all(consistent(p, p["player_slot"]) for p in players)
    totals_missing = any(p.get(k) is None for p in players for k in ("kills", "deaths"))
    end_assets = "missing"
    if end in wealth and all(number(p.get("net_worth")) for p in players):
        same = all(samples[end][p["player_slot"]]["net_worth"] == p["net_worth"] for p in players)
        end_assets = "sample" if same else "conflict"

    def at(second):
        t = end if second == "end" else second
        if t > end:
            return {"time": clock(t), "status": "after_end"}
        i = bisect_left(schedule, t)
        bounds = schedule[max(0, i-1):i+1]
        result = {"time": clock(t), "kd_checks": {clock(s): checks[s] for s in bounds}}
        if self_kill:
            status = "unsupported"
        elif totals_missing:
            status = "totals_missing"
        elif not totals_ok:
            status = "totals_conflict"
        elif t < schedule[0]:
            status = "before_first_sample"
        elif "missing" in result["kd_checks"].values():
            status = "missing"
        elif "conflict" in result["kd_checks"].values():
            status = "conflict"
        else:
            status = "sample_and_log" if t in checks else "log_between_samples"
            values = [bisect_right(team, t) for team in team_times]
            result["kills"] = {"team0": values[0], "team1": values[1],
                               "winner_minus_other": values[winner] - values[1-winner]}
        result["score_status"] = status
        result["asset_status"] = "no_sample" if t not in samples else "missing"
        if t == end and end_assets != "sample":
            result["asset_status"] = end_assets
        elif t in wealth:
            values = wealth[t]
            result["asset_status"] = "sample"
            result["net_worth"] = {"team0": values[0], "team1": values[1],
                                   "winner_minus_other": values[winner] - values[1-winner]}
        return result

    return at, {"match_id": match_id, "winner": f"team{winner}", "duration": clock(end),
                "deaths_without_credit": [clock(s) for s in uncredited]}


def report(document, match_id, times):
    try:
        at, out = timeline(document["match_info"], match_id)
        out["through_inclusive"] = [at(t) for t in times]
        return out
    except (KeyError, TypeError, AttributeError, IndexError) as exc:
        raise ValueError("invalid match data") from exc
