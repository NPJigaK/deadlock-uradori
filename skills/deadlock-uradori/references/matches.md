# Public match metadata

Use this optional Python 3.12+ tool when you already have public match IDs and need match times, modes, outcomes or average ranks.
For a population question, first define the sample and how the IDs were selected.
These headers cannot show who contested a rift, player ranks or the effect of giving up an objective.
Follow the [comparison checks](search-routes.md#4-fair-comparisons) before drawing conclusions.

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
