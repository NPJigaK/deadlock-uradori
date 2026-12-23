# Gear 2 (deep search)

Read this when starting in Gear 2 or moving up from Gear 1. Follow steps 0–4 in [SKILL.md](../SKILL.md) throughout.
The host searches, inspects media and interprets evidence. The tools track branches and check text and provenance.
A matching quote can still describe the wrong patch or mode.

## Budget and checks

One fetch operation can make several network requests even with `--no-fallback`.
Track search queries, source opens, observed requests and retries separately.
If a hard request cap cannot be enforced by a tool, use a bounded alternative or leave the source unresolved.
A host that only gives snippets has not opened the documents.

Keep an evidence record per consequential claim.
Include the question, version or date, state and timing, source and underlying origin, exact lines or media interval, what was observed and what would change the decision.
Keep competing accounts side by side.

**Without Python 3.12+**, keep this record in the host. Follow the same search and verification steps, skipping file setup, commands and tool-specific thresholds.
Disclose any material checks you could not perform.

## Start

Work from this skill's directory.
Replace TOPIC with a fresh, private temporary directory outside the installation.
Replace every uppercase argument with a real value or file path, quoting arguments as needed.
Use UTF-8 JSON files without a BOM.
One coordinator owns all writes, even if the host can search in parallel.

For an illustrative question about a second jump, write these two arrays to separate files.
Adapt names and languages to the actual leads.
Keep the question neutral so a second search can discover its own answer.

`issues.json`

```json
[{"id":"I1","question":"Under which conditions can the same wall be used twice?"}]
```

`roots.json`

```json
[
  {"node_id":"R1","issue_id":"I1","route":"rule","lang":"und","target_aspect":"Locate the rule and version"},
  {"node_id":"R2","issue_id":"I1","route":"attempt","lang":"und","target_aspect":"Find a failed or different attempt"}
]
```

```bash
python -B -X utf8 scripts/imozuru/frontier.py init TOPIC --gear 2 --question "Can the same wall be used twice?" --issues-json ISSUES_FILE --roots-json ROOTS_FILE --no-auto-gear3 --json
python -B -X utf8 scripts/imozuru/frontier.py next TOPIC --limit 2 --json
```

Keep `--no-auto-gear3` enabled.
This package omits upstream's Gear 3 audit tools.
The plan ranks branches. It cannot establish that a claim is true.
If feasible, give independent researchers the question and limits without your answer or favored sources.
With one host, change the method and report the limits of independence.

For a new prediction, record it **before** collecting the test evidence.
State what observation could favor a rival.
A prior snapshot protects against credit for an already saved source.

```bash
python -B -X utf8 scripts/imozuru/frontier.py seal-prediction TOPIC --issue I1 --id P1 --claim "PREDICTION" --json
```

## One round

Use the node from the plan and fresh job and attempt IDs. Lease the branch just before work.

```bash
python -B -X utf8 scripts/imozuru/frontier.py lease TOPIC --node R2 --job check1 --attempt a1 --worker local --json
```

### Preserve the source

Before running `fetch.py`, check that neither `IMOZURU_ALLOW_PRIVATE` nor `IMOZURU_ALLOW_FAKE_IP` is set to `1` in its environment.
These overrides relax upstream's destination checks.
If either is enabled or you cannot check, use the host's public web tools instead.
Never enable an override to retry a blocked request.

Use only authorized public URLs.
For each document choose a new simple filename stem such as `attempt-01` or `attempt-02`.
Reusing a stem for a different URL can replace the earlier text.
Specify the primary URL as ORIGIN for firsthand material, the underlying URL for a repost, or `unknown` if uncertain.
An omitted origin defaults to the fetched URL.
Use the publication date or `unknown`.

```bash
python -B -X utf8 scripts/imozuru/fetch.py TOPIC/sources UNIQUE_NAME PUBLIC_URL --origin ORIGIN --published DATE --no-fallback
```

Alternatively, for an authorized, already saved public document, use the local importer.
Keep the input outside TOPIC.
Use `--short-ok` only after checking a short text is substantive and complete.

```bash
python -B -X utf8 scripts/imozuru/ingest.py TOPIC/sources --file LOCAL_FILE --name UNIQUE_NAME --url PUBLIC_URL --origin ORIGIN --published DATE
python -B -X utf8 scripts/imozuru/corpus.py rebuild TOPIC --json
```

Rebuild after either method.
Inspect the actual saved file and its lines.
Check for login screens, partial captures and version drift.
Keep exact quotations separate from translations. `saved_verified` concerns storage.
A report can be a verified copy of an unverified claim.

### Record an observation

Write the actual search hits and evidence to a JSON file.
This is fictional input for a single branch.
Replace file, line, quote, URL and IDs together.
Use `refutes` for evidence against the claim.
To test a sealed prediction, attach its `prediction_id` to the relevant claim.

```json
{
  "hits": [{"url":"https://attempt.example/run"}],
  "grounded": [{
    "url":"https://attempt.example/run",
    "issue_id":"I1",
    "quote":{"file":"attempt-01.md","line":2,"text":"The second attempt failed."}
  }]
}
```

Record blocked or empty results using the appropriate outcome from `record --help`. Use the same node, job and attempt as the lease.

```bash
python -B -X utf8 scripts/imozuru/frontier.py record TOPIC --node R2 --job check1 --attempt a1 --outcome grounded --input OBSERVATION_FILE --json
```

Inspect `earned` and `rejected` even on exit code zero.
A linked translation may share an origin.
Preserve different conditions from the same document in your notes even when the tool gives no new origin credit.
Trace rejections to the source.
Never edit evidence to make it pass.

Two replies separated only by a URL fragment can share the same normalized key.
Keep their post identifiers, dates and exact links.
Prefer a source capture containing both passages when possible.
If a separate reply gets `quote_file_mismatch`, read it directly and distinguish manual verification from tool acceptance.
A later correction can change the answer even if it earns no new source credit.

### Keep the target of a test explicit

Check who acted, which targets were affected and how many casts occurred before assigning evidence.
The tool cannot detect a passage filed under the wrong issue ID.
If both questions below matter, give each its own issue and branch.

Suppose a clip shows two casts rescuing the same ally.

| Issue | Question | How to use the clip |
|---|---|---|
| I1 | Can two casts rescue the same ally twice? | Record the interval and visible sequence under I1. |
| I2 | Can one cast rescue two different allies? | Keep I2 open. Look for both targets in the same cast. |

With the tools, mark I1 `satisfied` only after verifying the claim and earning grounded credit for I1.
If you have only a visual observation, keep the timestamped note and leave the tool status open.
The I2 branch remains a candidate. Its selection depends on rank, availability and remaining budget.

## Check named leads

Register unresolved, named leads when they first appear. A clip found in a roundup may be the only way to test a timing claim.

```bash
python -B -X utf8 scripts/imozuru/frontier.py entity TOPIC --add --name "Clip X" --source attempt-01.md --line 3 --json
```

Verify only the proposition you actually checked.
A stored description can confirm a player's report.
To confirm a silent movement, inspect the footage with host tools and record its timestamp and limitations separately.
If it cannot be represented by stored evidence, keep the gap visible.
Use the following commands only when supported.

```bash
python -B -X utf8 scripts/imozuru/frontier.py entity TOPIC --verify --name "Clip X" --url EVIDENCE_URL --json
python -B -X utf8 scripts/imozuru/frontier.py issue TOPIC --id I1 --status satisfied --json
```

## Saturation probe

When the answer appears stable and budget remains, have two different approaches search again without a list of known URLs.
Before adding those hits to the history, use a JSON array of actual hits with `route` and `url` fields.
Keep empty searches and failures in the working record.
Never pad the sample.

```bash
python -B -X utf8 scripts/imozuru/frontier.py probe TOPIC --input PROBE_FILE --json
```

Inspect `stop_candidate` and `block_reasons`.
The pinned tool needs two routes and at least eight distinct hit groups for a saturation candidate.
It allows at most two probes.

## When to stop

Do not spend past the user's limit to qualify.
If a lead is still important, follow it within budget.
If the budget ends, report what remains open.
A numerical threshold cannot tell you about a medium you never searched.
