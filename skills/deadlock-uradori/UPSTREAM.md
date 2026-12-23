# Where the exploration tools come from

Deadlock Uradori draws on [MaryCache/imozuru](https://github.com/MaryCache/imozuru). The host searches, follows clues and judges what a player should do. The bundled software can preserve sources, check quoted text, track branches and flag some reasons to keep looking.

## Scope and attribution

The six Python files in [scripts/imozuru/](scripts/imozuru/) are unmodified from [imozuru v3.1.0](https://github.com/MaryCache/imozuru/tree/e9088064ea1ad4bd714d65791c9619a1a856e14b/skills/imozuru/scripts). The [upstream MIT license](scripts/imozuru/LICENSE) applies to those files. The [match reader](scripts/matches.py) is original Uradori code under the [project license](LICENSE).

| File | Role |
|---|---|
| [frontier.py](scripts/imozuru/frontier.py) | Plan branches, record evidence, register open leads, check predictions and test stopping conditions |
| [corpus.py](scripts/imozuru/corpus.py) | Rebuild a source index and identify linked origins |
| [_core.py](scripts/imozuru/_core.py) | Normalize source references and verify passages |
| [jobs.py](scripts/imozuru/jobs.py) | Track attempts and committed results |
| [fetch.py](scripts/imozuru/fetch.py) | Retrieve supported public sources |
| [ingest.py](scripts/imozuru/ingest.py) | Import an authorized local document |

[The manifest](imozuru.lock.json) records the repository, revision, original paths, upstream modes, sizes and SHA-256 digests of the Git blobs. Use Python to launch the scripts so executable bits are unnecessary. The scripts retain upstream's Japanese help and diagnostics. Use JSON output where supported. Core operation uses the Python standard library. Some paths, such as subtitles or PDF extraction, may need tools such as yt-dlp or pdftotext. Skip unavailable routes and keep the limitation visible.

## Matching files across projects

The manifest records the original paths under `skills/imozuru/`. Copy the listed Python files from upstream’s `scripts/` and its skill-level `LICENSE` into `scripts/imozuru/`, keeping their filenames. Keep Uradori commands directly under `scripts/` and register them in `URADORI_FILES` in the bundle checker.

The guides share names so a maintainer can compare related decisions. They contain Uradori's own instructions. Review changes by hand.

| Guide | What to compare |
|---|---|
| [SKILL.md](SKILL.md) | When to deepen a search and how to present uncertainty |
| [references/theory.md](references/theory.md) | Why a rule exists and what would justify revisiting it |
| [references/search-routes.md](references/search-routes.md) | How to follow a clue across players, languages and patches |
| [references/gear2.md](references/gear2.md) | How to plan branches, preserve sources, check quotes and decide when to stop |

For upstream changes outside this file set, compare `gear1.md` and `output-formats.md` with the routine search and answer steps in `SKILL.md`, `multilingual.md` with `search-routes.md`, and `tools.md` with `gear2.md`. This package does not include the Gear 3 audit stack.

## Reviewing an update

1. Compare upstream revisions and check behavior, dependencies, license terms, tests and changes in the [search guidance](https://github.com/MaryCache/imozuru/blob/e9088064ea1ad4bd714d65791c9619a1a856e14b/skills/imozuru/references/search-routes.md). Document any instruction changes separately.
2. Update only the six files listed above and `scripts/imozuru/LICENSE` from the reviewed Git objects. Preserve their bytes and leave Uradori commands intact. Record the new revision and regenerate the manifest from those objects. Check the match reader's use of `fetch._PinnedHTTPSConnection`, `_core.topic_lock` and `_core.atomic_write_bytes` against the new revision.
3. From the repository root, run `python -B tools/check_upstream.py` and `python -B -m unittest discover -s tests -v`. Compare behavior on held-out player questions before adopting an update. The checker verifies consistency with the local manifest. Independently compare it to the upstream checkout to establish provenance.

The installed skill needs neither another skill installation nor an upstream checkout. It does not update itself.
