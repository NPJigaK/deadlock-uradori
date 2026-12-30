# Gear 2 (deep search)

Follow steps 0–4 in [SKILL.md](../SKILL.md) throughout. The host searches, inspects media and judges what the evidence supports.

## On every host

- Track each decisive question separately. Check who cast what, how many times and on which targets.
- Give independent researchers the question and limits without your answer or favored sources. Working alone, change methods and report limits on independence. Before collecting new test evidence, record your prediction and what would favor a rival.
- Track queries, source opens, observed requests and retries separately. Snippets do not count as opened documents. For a hard request cap use a bounded method or leave the source unresolved.
- For each consequential claim keep the question, version or date, state and timing, source and underlying origin, exact lines or media interval, observation and what could change the decision. Separate quotations from translations. Check quantities, signs and units against the original. Compare conflicting accounts side by side. Even a matching quote can describe the wrong patch or mode.
- Track unresolved leads as they appear. A clip in a roundup may be decisive. A stored description can confirm a report. To confirm a silent movement, inspect the footage and record the interval and limitations.
- When the answer seems stable and budget remains, try two approaches without supplying known URLs. Check which hits are new before following leads. With the CLI, [probe first](#saturation-probe). Record empty searches and failures. Report gaps, including unexplored media. A score cannot settle a claim.

**If Python 3.12+ or private storage is unavailable**, keep the record in the host. Disclose material checks you could not perform. Skip the CLI steps below.

## With the bundled tools

Work from the skill directory. Replace TOPIC with a fresh private temporary directory outside the installation. Quote paths as needed and replace uppercase placeholders. Use UTF-8 JSON without a BOM. One coordinator owns all writes, even when searches run in parallel.

Give each decisive question its own issue ID and branch. Write the two arrays to separate files. Adapt names and languages to actual leads. Keep the question neutral.

`issues.json`

```json
[{"id":"I1","question":"Can Vindicta's ult stun without items or help from another hero?"}]
```

`roots.json`

```json
[
  {"node_id":"R1","issue_id":"I1","route":"rule","lang":"und","target_aspect":"Locate the rule and version"},
  {"node_id":"R2","issue_id":"I1","route":"attempt","lang":"und","target_aspect":"Find a failed or different attempt"}
]
```

```bash
python -B -X utf8 scripts/imozuru/frontier.py init TOPIC --gear 2 --question "Does Vindicta's ult cause a stun on its own?" --issues-json ISSUES_FILE --roots-json ROOTS_FILE --no-auto-gear3 --json
python -B -X utf8 scripts/imozuru/frontier.py next TOPIC --limit 2 --json
```

Keep `--no-auto-gear3` enabled. This package omits upstream's Gear 3 audit tools. The plan ranks available branches.

For a new prediction, seal it **before** collecting test evidence. The snapshot blocks credit for previously saved URL keys. Check for copies under other URLs yourself.

```bash
python -B -X utf8 scripts/imozuru/frontier.py seal-prediction TOPIC --issue I1 --id P1 --claim "PREDICTION" --json
```

## One round

Lease a node from the plan just before work. Use fresh job and attempt IDs.

```bash
python -B -X utf8 scripts/imozuru/frontier.py lease TOPIC --node R2 --job check1 --attempt a1 --worker local --json
```

### Preserve the source

Use authorized public documents only. Give each a unique filename stem such as `attempt-01` to avoid overwriting earlier text. Set ORIGIN to the primary URL for firsthand material, the underlying URL for a repost, or `unknown` if uncertain. Omitting it defaults to the fetched URL. Use the publication date or `unknown`.

For an already saved document, import the local file from outside TOPIC. Use `--short-ok` only after checking a short text is substantive and complete.

```bash
python -B -X utf8 scripts/imozuru/ingest.py TOPIC/sources --file LOCAL_FILE --name UNIQUE_NAME --url PUBLIC_URL --origin ORIGIN --published DATE
```

Before using `fetch.py`, verify that neither `IMOZURU_ALLOW_PRIVATE` nor `IMOZURU_ALLOW_FAKE_IP` is set to `1` in its environment. These overrides relax destination checks. If either is enabled or you cannot check, use the host's public web tools instead. Never enable an override to retry. Even with `--no-fallback` one fetch can make several requests.

```bash
python -B -X utf8 scripts/imozuru/fetch.py TOPIC/sources UNIQUE_NAME PUBLIC_URL --origin ORIGIN --published DATE --no-fallback
```

After **each** import or fetch, inspect the actual saved file and its lines for login screens, partial captures and version drift. If unreadable, use the authorized original directly and label the check as manual. Never relax permissions. `saved_verified` concerns storage only.

Keep `sources/` and `fetch-log.jsonl`. Rebuild the index once per batch before using its evidence. Check immediately on resuming or if a capture seems missing or inconsistent.

```bash
python -B -X utf8 scripts/imozuru/corpus.py rebuild TOPIC
```

Check saved counts (`保存`) and malformed records (`壊れた記録`) even on success. Investigate discrepancies before using affected claims. Add `--json` only for entry details.

### Record an observation

Write actual hits and evidence to a JSON file. Replace file, line, quote, URL and IDs together in this fictional example. Use `refutes` for contrary evidence. To test a sealed prediction, attach its `prediction_id` to the relevant claim.

```json
{
  "hits": [{"url":"https://attempt.example/run"}],
  "grounded": [{
    "url":"https://attempt.example/run",
    "issue_id":"I1",
    "quote":{"file":"attempt-01.md","line":2,"text":"I only tested with my full build equipped."}
  }]
}
```

For blocked or empty results choose the appropriate outcome from `record --help`. Match the lease's node, job and attempt.

```bash
python -B -X utf8 scripts/imozuru/frontier.py record TOPIC --node R2 --job check1 --attempt a1 --outcome grounded --input OBSERVATION_FILE --json
```

Inspect `earned` and `rejected` even on exit code zero. Trace rejections to the source. Never edit evidence to make it pass. Check the issue ID yourself. A full-build test alone leaves the no-item question open, even if the quote matches.

Translations may share one origin. Keep distinct conditions and corrections in your notes even without new origin credit. Replies differing only by URL fragment may share one key. Keep post IDs, dates and exact links. Prefer one capture with both passages. On `quote_file_mismatch` read the reply directly and distinguish manual verification from tool acceptance.

### Track leads and close issues

Register a lead only if the source names it.

```bash
python -B -X utf8 scripts/imozuru/frontier.py entity TOPIC --add --name "No-item test" --source attempt-01.md --line 3 --json
```

Verify only the proposition checked. Mark an issue `satisfied` only after verifying the claim and earning grounded credit for that issue. For visual evidence alone, keep the timestamped note and leave the tool status open.

```bash
python -B -X utf8 scripts/imozuru/frontier.py entity TOPIC --verify --name "No-item test" --url EVIDENCE_URL --json
python -B -X utf8 scripts/imozuru/frontier.py issue TOPIC --id I1 --status satisfied --json
```

## Saturation probe

Put both searches' hits in a separate JSON array file with `route` and `url` per hit. Never pad the sample.
Run `probe` **before** you fetch, import or record those hits in the topic (including `queries.jsonl` and `map.md`). Even failed fetches count as known.

```bash
python -B -X utf8 scripts/imozuru/frontier.py probe TOPIC --input PROBE_FILE --json
```

Check `stop_candidate` and `block_reasons`. Ignore the result if you logged the new hits first. Each probe records its hits, so never retry the same set as a fresh search.
A candidate requires two routes and at least eight distinct hit groups. Respect the two-probe limit and the user's budget.
