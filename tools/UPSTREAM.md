# Updating the bundled imozuru files

See the [source inventory](../skills/deadlock-uradori/UPSTREAM.md) and [manifest](../skills/deadlock-uradori/imozuru.lock.json) for the current revision and file digests.

## Matching files across projects

The manifest records the original paths under `skills/imozuru/`. Copy the listed Python files from upstream’s `scripts/` and its skill-level `LICENSE` into `scripts/imozuru/`, keeping their filenames. Keep Uradori commands directly under `scripts/` and register them in `URADORI_FILES` in the bundle checker.

The guides share names so a maintainer can compare related decisions. They contain Uradori's own instructions. Review changes by hand.

| Guide | What to compare |
|---|---|
| [SKILL.md](../skills/deadlock-uradori/SKILL.md) | When to deepen a search and how to present uncertainty |
| [references/theory.md](../skills/deadlock-uradori/references/theory.md) | Examples of missed conditions and [the original rationale and trial design](https://github.com/NPJigaK/deadlock-uradori/blob/62e8debcb174bafb08d4fb0b9195457e2437acea/skills/deadlock-uradori/references/theory.md) |
| [references/search-routes.md](../skills/deadlock-uradori/references/search-routes.md) | How to follow a clue across players, languages and patches |
| [references/gear2.md](../skills/deadlock-uradori/references/gear2.md) | How to plan branches, preserve sources, check quotes and decide when to stop |

For upstream changes outside this file set, compare `gear1.md` and `output-formats.md` with the routine search and answer steps in `SKILL.md`, `multilingual.md` with `search-routes.md`, and `tools.md` with `gear2.md`. This package does not include the Gear 3 audit stack.

## Reviewing an update

1. Compare upstream revisions and check behavior, dependencies, license terms, tests and changes in the [search guidance](https://github.com/MaryCache/imozuru/blob/e9088064ea1ad4bd714d65791c9619a1a856e14b/skills/imozuru/references/search-routes.md). Document any instruction changes separately.
2. Update only the [six bundled Python modules](../skills/deadlock-uradori/UPSTREAM.md) and their [MIT license](../skills/deadlock-uradori/scripts/imozuru/LICENSE) from the reviewed Git objects. Preserve their bytes and leave Uradori commands intact. Record the new revision and regenerate the manifest from those objects. Check the match reader's use of `fetch._PinnedHTTPSConnection`, `_core.topic_lock` and `_core.atomic_write_bytes` against the new revision.
3. From the repository root, run `python -B tools/check_upstream.py` and `python -B -m unittest discover -s tests -v`. Compare behavior on held-out player questions before adopting an update. The checker verifies consistency with the local manifest. Independently compare it to the upstream checkout to establish provenance.
