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

The installed skill needs neither another skill installation nor an upstream checkout. It does not update itself.
