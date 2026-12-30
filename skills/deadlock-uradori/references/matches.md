# Public match metadata

Use these optional Python 3.12+ tools in a private TOPIC outside the skill. With public IDs, check specific times or read the headers for match times, modes, outcomes or average ranks.
For a population question, first define the sample and how the IDs were selected.
These headers cannot show who contested a rift, player ranks or the effect of giving up an objective.
Follow the [comparison checks](search-routes.md#4-fair-comparisons) before drawing conclusions.

Use a location accessible only to you and the agent. Raw responses may contain player identifiers. If a Windows sandbox cannot write a private cache, use a host with private storage or consult the public source directly. Do not grant broader permissions.
For a manual check of a public match, read `https://api.deadlock-api.com/v1/matches/ID/metadata?disable_steam=true` privately. Verify the match ID and cite the URL. Use public hero IDs unless you can cite a matching hero catalog. Never display player records or account IDs.

## Find one comeback example

“Has a team won after trailing by at least five kills and at least 3,000 souls at 15 minutes?” Without an ID, choose and disclose a UTC start day. The sample is the 60 highest match IDs returned for **normal ranked games lasting at least 20 minutes**. Respect any narrower scope. An example cannot establish odds, cause, or replay availability.

```bash
python -I -B -X utf8 scripts/match_discovery.py TOPIC 2026-01-01 --at 15:00 20:00 --kills-behind 5 --assets-behind 3000 --fetch
```

Replace the date and gaps. Filter on the first inclusive time (3:00–19:59), using at least the positive kill deficit requested. Only require an asset deficit for a positive amount at a recorded minute (3, 6, 9, 12, 15). Later times are optional checks, up to 12 times in all. Never substitute a nearby time. For a different scope, use the original records if available and state the limits.

- The first GET selects candidates. A second GET checks the highest qualifying ID. Omit `--fetch` for offline reuse. Keep the 24-hour snapshots in `match-discovery-v1-DATE` and `match-state-v1-ID` private. Use the same TOPIC for follow-ups.
- Cite `endpoint` for the sample. Only `confirmed` is a verified example. Cite `detail.endpoint` beside its ID. Use `detail.through_inclusive`, label both teams and give the winner's numbers first. Report missing or conflicting metrics separately, including `sources_disagree` for a single field.
- `none_in_sample` means all 60 are excluded. One failed condition suffices even if another metric conflicts. For `no_verified_example`, give the unresolved count. Neither conclusion covers other matches.
- Exit 1 means the sample or detail was unavailable, could not be saved, or disagreed on required evidence. For `detail_unavailable`, check the error or field statuses. Missing evidence does not establish disagreement. Exit 2 indicates a usage, cache access or lock error. Do not keep retrying.

## Find a time and perspective to review

“When did the net worth gap change most? Whom should I watch?” Replace 123 with a public normal ranked match ID.

```bash
python -I -B -X utf8 scripts/matches.py TOPIC 123 --swings --fetch
```

- Cite `endpoint`. Each point gives the winner's team net worth minus the opponent's (`gap`) and the signed difference since the previous point (`change`). Positive change favors the winner. Compare amounts, not rates. No observations before 3:00.
- `overtake` marks a switch of the leading team, possibly via a tie. Use the sign of the new gap to tell who moved ahead. `largest` marks every tie for the largest nonzero absolute change in `points`. A flat series has no marker. For a specific side, check the signed changes instead. A null breaks coverage. Never infer an exact crossing time, or that a lead held between observations.
- `heroes` share the highest individual net worth change (`gain`) on the side that improved its relative position (`gaining_team`). This suggests a perspective, not a cause. For details, use `--interval` for the selected pair or `--hero` for the recorded opponents and times. Confirm the same `snapshot`.
- If the last sample cannot be verified, `unverified_end` holds it outside `points`. On a conflict with complete records, `end_from_totals` uses final player totals for the same interval. Neither is ranked. For whole-match questions compare each ending separately against earlier intervals, including ties. Check lead switches, gap changes and heroes independently. Report what holds under both records and distinguish any differences.
- If no pair in `points` has a numeric change, there is no verified comparison. Never fill a gap with totals. If the alternative is missing on a conflict, flag incomplete evidence. Use `--interval START end` for individual discrepancies.

## Compare heroes in one interval

“Did the hero with the most neutral kills also gain the most net worth?” Compare all 12 heroes in a public normal ranked match. Use two neighboring observations, such as 15:00 and 20:00. For a known hero's events, go straight to [their timeline](#one-heros-timeline).

```bash
python -I -B -X utf8 scripts/matches.py TOPIC 123 --interval 15:00 20:00 --fetch
```

- Cite `endpoint`. Scheduled times are 3, 6, 9, 12 and 15 minutes, then every 5 minutes, plus `end`. The interval excludes its start and includes its end. Never round, bridge a missing sample or substitute final totals. For `not_adjacent`, `scheduled` lists expected times, which may have gaps in the data.
- Read `leaders` and `rows` from the same call. Match `hero_ids` to each row's `hero.id` and `hero.name`. The rows include net worth change, assists, `neutral_kills`, `creep_kills` and `player_damage`. At match end, flag any `end_check` discrepancy between the last sample and final net worth. Zero kills cannot establish absence from combat.
- For kills and deaths compare `sample` and `log` maxima separately, including counts and all ties. A shared leader can be tied in just one record. A null maximum means that source is incomplete. Attribute any remaining lead to its source alone. Missing or invalid evidence cannot establish a zero.
- To check a specific event, repeat the command with `--hero NAME_OR_ID` in place of `--interval START STOP` and confirm the same `snapshot`. Name lookup uses the same catalog as the timeline. If unavailable, keep public hero IDs. Exit 1 covers unusable matches, an ambiguous roster, nonadjacent times or no usable pair.

## One hero's timeline

For one public normal ranked match, replace Silver with the English hero name (quote multiword names) or numeric hero ID. Reuse the same private TOPIC after discovery or a team lookup. Omit `--fetch` to stay offline.

```bash
python -I -B -X utf8 scripts/matches.py TOPIC 123 --hero Silver --fetch
```

- Cite `endpoint`. Check `status` before using the result. Only `ok` identifies the requested hero. An incomplete roster, ambiguous selection or unavailable catalog cannot prove absence. Do not substitute a pregame pick or a player at the same array index.
- Read `events` for recorded times and opponents. Same-second events have no known order. A death without credit adds no kill. A null opponent is unresolved. Check `log_status` for kills and deaths separately. With incomplete logs, counts cover the usable entries only.
- `samples` are cumulative. `intervals` give changes from the previous sample, excluding the start and including the end. Net worth is not spendable cash. Never bridge missing samples or substitute final totals. `totals.checks` compares final totals with the last sample, `totals.log_checks` with the log.
- Each kill/death check compares stats with the death log. `only_delta_agrees` supports just the interval change. For `conflict`, give both counts and what they have in common. Counts cannot verify the exact time, opponent or cause. Keep conclusions specific to the hero and interval.
- English names use the versioned catalog in `build-v1` (version list 15 minutes, heroes 24 hours). Its version identifies the labels, not the match patch. A name can require two GETs beyond the single match GET. An ID can work without the catalog. Exit 1 covers unavailable data or an unresolved target. Never dump raw records, even on error.
- A partial match may support individual facts while failing team checks. Compare `snapshot` before combining results from different calls.

### Did the item come before the fight?

For one hero and two adjacent observations, use the same private TOPIC and check the same `snapshot` as before. For example:

```bash
python -I -B -X utf8 scripts/matches.py TOPIC 123 --hero Silver --items 15:00 20:00 --fetch
```

- Read `events` in (start, stop], with `end` allowed as the last stop. Group ties (`order: unknown`). Check `interval` for kill and death counts from both sources and `log_status` for gaps. Keep contradictions visible. A later acquisition cannot explain an earlier kill. The log alone cannot show an item's activation, effect or continuous ownership.
- A verified hero ID can still resolve items when hero names fail. Cite the match `endpoint` and, for items, the successful `/assets/items` entry in `catalog.sources` (`source` is `api` or `cache`). Allow up to four GETs. The version identifies labels, not the patch played. At `end`, compare `end_sample` with `totals`.
- Only count `item` entries. `unclassified` can include abilities. Unless `items_status` is `complete`, missing entries cannot rule out an acquisition. Even complete records for this window do not establish earlier inventory. Keep useful combat records if the catalog fails.
- If checking by hand, match the hero and interval first. Join `players[].items[].item_id` to a unique `id` of type `upgrade` in the versioned items catalog. Sort `game_time_s` alongside credited kills and deaths in `death_details`. Array order cannot break ties. Never expose raw player rows.

## Kills and net worth at a game time

For one public normal ranked match, use a private TOPIC outside the skill and up to 12 inclusive game times (M:SS or end). Replace the example ID. Omit --fetch for offline reuse.

```bash
python -I -B -X utf8 scripts/matches.py TOPIC 123 --at 10:00 12:00 15:00 end --fetch
```

Read `through_inclusive` per time. Cite `endpoint`. Name the winning team. Kills are cumulative, and differences are winner minus opponent. Subtract checked cumulative values for an interval. Keep kills and assets separate.

- `sample_and_log` checks all players at the sample and the previous one when present. `log_between_samples` is the event count through the requested second, checked against surrounding samples. State the two times. The exact second comes from the log.
- Report a conflict as conflicting records, a missing sample as unavailable. Never fill either from the final totals. Net worth is the sum of the players' stats at that sample only. At end, each asset value must also agree with the player's total. Do not interpolate or infer a cause. A death without a credited killer adds no kill.
- A self-kill makes kill credit `unsupported` throughout the match. Report independently verified net worth when available.
- Exit 0 means the response was read. Check field status even then. Exit 1 indicates a request, record, save or offline failure. Exit 2 indicates a usage, cache access or lock error. One GET at most, no Steam fallback or replay job. Respect rate limits. The private raw snapshot in `TOPIC/match-state-v1-ID` may include player identifiers. Reuse it for 24 hours across times and keep it private.

If Python is unavailable, use authorized public metadata and the same checks where possible. State which facts you could verify.

## Read or resume

From the installed skill directory, replace TOPIC with a private working directory outside the installation.
Use the same topic for one investigation. Replace the example IDs with up to 180 public IDs.
Keep private match IDs out of network requests.

```bash
python -I -B -X utf8 scripts/matches.py TOPIC 123 456
```

Default: offline counts and `error_counts`. For winners, filtering, joins or per-ID errors, start with `--details` in the same call.
Process large JSON locally and show only counts, exclusions and decisive rows. Add `--fetch` to send missing IDs to the public [Deadlock API](https://api.deadlock-api.com/docs).

```bash
python -I -B -X utf8 scripts/matches.py TOPIC 123 456 --fetch --details
```

One invocation sends at most six sequential GETs of up to 30 unique IDs each. Reduce the input to fit the request budget.
It uses no API key and starts no replay jobs. If direct HTTPS or Python is unavailable, report the gap or use another authorized source.
External analysis jobs still require explicit permission.

- Exit 0: complete. Exit 1: label results partial. Exit 2: usage, cache access or lock failure.
- Even in a pipeline, check `requested`, `unique`, `cached`, `fetched` and `failed`. Exclude missing IDs from wins and losses. See `errors` in details.
- A malformed header (`invalid_header`) excludes that ID. An ambiguous batch (e.g. duplicate or unrelated IDs), transport, HTTP or write failure stops further requests. Check the reason before rerunning. Respect service limits and wait after HTTP 429. Never loop until success.
- Rerun with the original IDs to resume. Each completed batch is saved atomically in `TOPIC/match-info-v1`. A snapshot contains one JSON header line with the endpoint, IDs and Unix retrieval time, then the original response. Its filename is the SHA-256 digest of both parts.
- Snapshots expire after 24 hours. Inspect the invalid and expired snapshot counts for the topic. Use a fresh topic for a new sample or a forced refresh. Discard the topic after research unless retention was requested.

## Interpret the records

Join by `match_id`. For each row, `snapshot` identifies the source file and `fetched_at` dates the observation.
Cite the endpoint with the public ID and report the sampling window, filters, exclusions and final denominator.
Repeated downloads of the same match count once. Preserve source records separately from derived labels.

`matches_with_scored_winner` counts positive-duration, explicitly scored team wins across both sides. For win rates, require a known side, `has_scored_winner` and **all** filters including mode.
Count a win only when `winning_team == side`. Count each (match ID, side) once. Report matches and team observations separately, clustering by match for uncertainty.

Before filtering, `rank_known`, `rank_unknown` and `rank_invalid` partition retrieved headers. For rank filters require `rank_status == "known"` (average_badge tiers 1–11, subranks 1–6).
Missing, null or zero means unknown. Malformed badges are invalid. If none qualify, the comparison is unavailable.
A match average cannot establish player ranks. Avoid [deprecated team badges](https://api.deadlock-api.com/openapi.json).
