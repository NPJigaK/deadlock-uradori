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

This reads local snapshots only. To send missing IDs to the public [Deadlock API](https://api.deadlock-api.com/docs), add `--fetch`.

```bash
python -I -B -X utf8 scripts/matches.py TOPIC 123 456 --fetch
```

One invocation sends at most six sequential GETs of up to 30 unique IDs each. Reduce the input to fit the request budget.
It uses no API key and starts no replay jobs. If direct HTTPS or Python is unavailable, report the gap or use another authorized source.
External analysis jobs still require explicit permission.

- Exit 0 means all unique IDs have headers. Exit 1 returns partial JSON with per-ID errors. Exit 2 indicates usage or local setup failure.
- For large samples, process the JSON locally. Bring counts, exclusions and decisive rows into the conversation.
- Check `requested`, `unique`, `cached`, `fetched`, `failed` and `errors`. An omitted ID (`not_returned`) is missing data. Keep it out of wins and losses.
- A malformed header (`invalid_header`) excludes that ID. An ambiguous batch (e.g. duplicate or unrelated IDs), transport, HTTP or write failure stops further requests. Check the reason before rerunning. Respect service limits and wait after HTTP 429. Never loop until success.
- Rerun with the original IDs to resume. Each completed batch is saved atomically in `TOPIC/match-info-v1`. A snapshot contains one JSON header line with the endpoint, IDs and Unix retrieval time, then the original response. Its filename is the SHA-256 digest of both parts.
- Snapshots expire after 24 hours. Inspect the invalid and expired snapshot counts for the topic. Use a fresh topic for a new sample or a forced refresh. Discard the topic after research unless retention was requested.

## Interpret the records

Join by `match_id`. For each row, `snapshot` identifies the source file and `fetched_at` dates the observation.
Cite the endpoint with the public ID and report the sampling window, filters, exclusions and final denominator.
Repeated downloads of the same match count once. Preserve source records separately from derived labels.

For win rates, verify mode and require `scored_win` (a team win with a known winner and explicit scoring). The `scored_wins` count is across both teams.
`rank_known` counts valid `average_badge` values (tiers 1–11, subranks 1–6) before other filters. Count matches meeting **all** requested conditions separately.
Treat absent, null and zero badges as unknown. The [API specification](https://api.deadlock-api.com/openapi.json) deprecates the two team badge fields.
A match average cannot establish every player's rank. If rank coverage is zero, report that the requested tier comparison is unavailable.
