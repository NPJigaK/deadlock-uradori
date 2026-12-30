# Check public item statistics

Use Python 3.12+ from the skill directory. Choose one public hero, whole UTC days, normal ranked and unranked games together, no rank filter or grouping. Resolve item IDs separately. Never drop other requested filters to fit this tool.

## Which item first?

Only for two normal items bought in the same match, use a new private directory outside the skill. Supply hero ID, inclusive dates and two different item IDs. No `--check`.

```bash
python -I -B -X utf8 scripts/item_stats.py --fetch order DIR HERO START END A B
python -I -B -X utf8 scripts/item_stats.py --order-record DIR HERO START END A B
```

Fetch makes four public GETs, each cached separately for an hour. Reuse all four responses together offline. Cite all four source links (`all`, `ab`, `ba`, `common`) with UTC. On error, explain why the comparison is unavailable without retrying. For manual checks use [the API definition](https://api.deadlock-api.com/openapi.json). Require both IDs via `include_item_ids=A,B`, `min_matches=1`, normal items and identical filters for all four queries. Compare no order constraint, `item_order=A,B`, the reverse, and both parameters together. Order alone admits buyers missing one item.

Order uses each item's first recorded time. Ties pass both filters. The tool checks `ab + ba − common = all` for wins, losses and each item's total purchase seconds, then subtracts the reported overlap (`common.json`) from both directions. Apply the same checks manually if working without the tool. Infer zero from an empty common response only if all totals balance.

**After subtraction, stop if either group is empty or any count or time total is negative.** Explain why the win-rate gap is unavailable. Otherwise report both groups and the overlap separately.

Use the tool's `ba_minus_ab_pp`. By hand, use the remaining counts to compute `100 × (B-first wins / B-first records − A-first wins / A-first records)`. Never subtract displayed rates. Round only the final gap to two decimals, ties away from zero. Keep the limitation with the estimate in the player's language.

> B first minus A first is an estimated [signed gap] percentage points across purchase records. This assumes one snapshot. Separate cache updates can reverse the lead even when totals balance.

Label counts as API purchase records. Rebuys can add rows to `matches`, wins, losses and mean purchase times. Even equal counts for both items cannot establish unique match counts, per-match win rates or mean first-buy times. Disclose that gap when asked. Never infer consecutive buys or causation.

## Fetch and check single-item metrics

Choose a new private directory outside the skill under an existing parent. Use `--fetch wpa DIR` for experimental WPA (equal day weights, up to 62 days) or `--fetch stats DIR` for purchase record counts, win rates and mean buy times. Rebuys can count more than once in `matches`. Supply the hero ID, first and last UTC dates, then up to 100 item IDs.

Append `--check ITEM FIELD VALUE UNIT` for each supported single-item figure. Copy `VALUE` and `UNIT` from the claim, even when the unit is wrong. Only WPA records have a `purchases` field. If a source calls 146 WPA purchases “146 matches”, use `--fetch wpa` with `--check ITEM purchases 146 matches`. Expect a unit mismatch.

`VALUE` accepts plain decimals with up to 20 integer digits and 12 fractional digits. For differences or values outside that format, omit only that check. Still select the relevant items and verify the figure and unit against the original response.

```bash
python -I -B -X utf8 scripts/item_stats.py --fetch wpa DIR HERO START END ITEM
```

Use numeric IDs and UTC dates (`YYYY-MM-DD`). For a claim of `+0.125%` WPA, append `--check ITEM wpa +0.125 %`. This deliberately tests the wrong unit.

The command creates DIR itself (e.g. `../sample` from the skill directory). It makes one public GET without credentials, redirects or retries. Respect rate limits. Never repeat the GET on a mismatch or missing row. If both files exist, reuse them to check the available items.

## Reuse offline

```bash
python -I -B -X utf8 scripts/item_stats.py --record DIR/response.json DIR/request.jsonl HERO START END ITEM
```

Use this for the same snapshot. Live data can change even for past dates. Cite the original URL and retrieval time. Discard temporary files after research. For other recorded direct GETs, supply the exact UTF-8 response and a JSONL file with one matching record (`url`, ISO `utc`, lowercase `sha256`, optional byte `size`, row `count`, `file`, `seconds`). Each file is limited to 4 MiB. The digest checks consistency, not authenticity or freshness.

## Interpret

- Exit 0 returns the selected rows. Without checks this is extraction only. Copy values with their units, hero, window and item IDs. Cite the returned URL and date.
- With checks, exit 0 means the values and units match the standard display. Exit 1 means a mismatch. Neither settles accuracy at another precision. Exit 2 means unverified. Missing rows are unknown.
- For WPA precision or differences, use decimal arithmetic on the original values in the verified response. Round only the final result.
- `wpa`, `wpa_low` and `wpa_high` use percentage points (`pt`, three decimal places). This experimental comparison is against other purchases at similar game time and estimated win probability for the same hero and item tier. Never infer a direct two-item test, purchase order or a causal effect. The hero filter still applies when `hero_wpa_raw` is null.
- `win_rate` is 100 × wins / matches (`%`). `avg_buy_time_s` uses seconds (`s`). Both use two decimal places. Rounding is nearest, ties away from zero. Counts use their field names as units (`purchases`, `matches`, `wins`, `losses`). Never substitute one denominator for another.

Use `interval_contains_zero` from the original bounds instead of inferring it from rounded values. If Python or the exact profile is unavailable, inspect the [API definition](https://api.deadlock-api.com/openapi.json) and source row manually. Disclose gaps. Do not transfer these definitions to another provider's WPA.
