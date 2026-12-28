from __future__ import annotations

import ast
import hashlib
import json
import re
import sys
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
SKILL_PATH = Path("skills/deadlock-uradori")
SCRIPTS = Path("scripts")
UPSTREAM_DIR = "imozuru"
UPSTREAM_FILES = frozenset({
    "LICENSE", "_core.py", "corpus.py", "fetch.py", "frontier.py", "ingest.py", "jobs.py",
})
MODULES = {Path(name).stem for name in UPSTREAM_FILES if name.endswith(".py")}
URADORI_FILES = frozenset({
    "deadlock_api.py", "item_stats.py", "matches.py", "match_state.py", "match_discovery.py",
    "build.py", "build_code.py", "build_plan.py", "asset_catalog.py", "match_hero.py",
})
INLINE_LINK = re.compile(r"!?\[[^\]\n]*\]\(\s*(?:<([^>\n]+)>|([^\s)]+))")
REFERENCE_LINK = re.compile(r"^\s{0,3}\[[^\]\n]+\]:\s*(?:<([^>\n]+)>|(\S+))")
FENCE = re.compile(r"^\s{0,3}(`{3,}|~{3,})")


def check_uradori(directory: Path) -> list[str]:
    if directory.is_symlink() or directory.is_junction() or not directory.is_dir():
        return ["Expected a regular directory at scripts"]
    actual = {entry.name for entry in directory.iterdir()}
    if UPSTREAM_DIR not in actual:
        return ["Missing imozuru directory: scripts/imozuru"]
    actual.remove(UPSTREAM_DIR)
    errors = [f"Missing Uradori file: {name}" for name in sorted(URADORI_FILES - actual)]
    errors.extend(f"Unexpected Uradori entry: {name}" for name in sorted(actual - URADORI_FILES))
    for name in sorted(URADORI_FILES & actual):
        path = directory / name
        if path.is_symlink() or not path.is_file():
            errors.append(f"Expected a regular Uradori file: {name}")
        else:
            errors.extend(check_imports(path, local=True))
    return errors


def check_upstream(skill: Path) -> list[str]:
    errors = []
    upstream = skill / SCRIPTS / UPSTREAM_DIR
    manifest = json.loads((skill / "imozuru.lock.json").read_text(encoding="utf-8"))
    if not isinstance(manifest, dict):
        return ["Expected an object in imozuru.lock.json"]
    if manifest.get("repository") != "https://github.com/MaryCache/imozuru":
        errors.append("Unexpected upstream repository")
    if not re.fullmatch(r"[0-9a-f]{40}", manifest.get("commit", "")):
        errors.append("Expected a full upstream commit ID")
    if not re.fullmatch(r"v\d+\.\d+\.\d+", manifest.get("tag", "")):
        errors.append("Expected an upstream release tag")
    lock = manifest.get("files")
    if not isinstance(lock, dict) or set(lock) != UPSTREAM_FILES:
        return ["Unexpected upstream file set in imozuru.lock.json"]

    if upstream.is_symlink() or upstream.is_junction() or not upstream.is_dir():
        return ["Expected an upstream directory at scripts/imozuru"]
    actual = {file.name for file in upstream.iterdir()}
    for name in sorted(UPSTREAM_FILES - actual):
        errors.append(f"Missing upstream file: {name}")
    for name in sorted(actual - UPSTREAM_FILES):
        errors.append(f"Unexpected upstream entry: {name}")
    for name in sorted(UPSTREAM_FILES & actual):
        path = upstream / name
        if not path.is_file() or path.is_symlink():
            errors.append(f"Expected a regular upstream file: {name}")
            continue
        entry = lock[name]
        expected = "skills/imozuru/" + (name if name == "LICENSE" else "scripts/" + name)
        if not isinstance(entry, dict) or entry.get("source") != expected:
            errors.append(f"Unexpected upstream source path: {name}")
            continue
        if entry.get("mode") not in ("100644", "100755"):
            errors.append(f"Invalid upstream file mode: {name}")
        if path.stat().st_size != entry["bytes"]:
            errors.append(f"Upstream size mismatch: {name}")
            continue
        with path.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        if digest != entry["sha256"]:
            errors.append(f"Upstream SHA-256 mismatch: {name}")
            continue
        if name.endswith(".py"):
            errors.extend(check_imports(path))
    return errors


def check_imports(path: Path, *, local=False) -> list[str]:
    imports = set()
    for node in ast.walk(ast.parse(path.read_bytes())):
        if isinstance(node, ast.Import):
            imports.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            imports.add((node.module or "").split(".")[0])
    unbundled = imports - sys.stdlib_module_names - MODULES
    if local:
        unbundled.discard("deadlock_api")
        if path.name == "build.py":
            unbundled.difference_update({"build_code", "build_plan"})
        if path.name in {"matches.py", "build.py"}:
            unbundled.discard("asset_catalog")
        if path.name == "matches.py":
            unbundled.discard("match_hero")
        if path.name in {"matches.py", "match_discovery.py", "match_hero.py"}:
            unbundled.discard("match_state")
        if path.name == "match_discovery.py":
            unbundled.discard("matches")
    return [f"Unbundled import in {path.name}: {name}" for name in sorted(unbundled)]


def check_licenses(root: Path, skill: Path) -> list[str]:
    project_license = root / "LICENSE"
    skill_license = skill / "LICENSE"
    if any(not path.is_file() or path.is_symlink()
           for path in (project_license, skill_license)):
        return ["Project LICENSE must be included both at the repository root and in the skill"]
    if project_license.read_bytes() != skill_license.read_bytes():
        return ["Project and skill LICENSE files differ"]
    return []


def local_link_destinations(markdown: Path):
    fence = None
    for line_number, line in enumerate(markdown.read_text(encoding="utf-8").splitlines(), 1):
        marker = FENCE.match(line)
        if marker:
            token = marker.group(1)
            if fence is None:
                fence = token
            elif token[0] == fence[0] and len(token) >= len(fence):
                fence = None
            continue
        if fence is not None:
            continue
        line = re.sub(r"(`+).*?\1", "", line)
        for pattern in (INLINE_LINK, REFERENCE_LINK):
            for match in pattern.finditer(line):
                destination = match.group(1) or match.group(2)
                url = urlsplit(destination)
                if not url.scheme and not url.netloc and url.path:
                    yield line_number, unquote(url.path)


def check_markdown_links(root: Path, skill: Path) -> list[str]:
    errors = []
    documents = [(document, root) for pattern in ("*.md", "examples/**/*.md")
                 for document in root.glob(pattern)]
    documents.extend((document, skill) for document in skill.rglob("*.md"))
    for document, boundary in documents:
        for line_number, destination in local_link_destinations(document):
            target = (document.parent / destination).resolve()
            if not target.is_relative_to(boundary.resolve()) or not target.exists():
                relative = document.relative_to(root)
                errors.append(f"Broken or out-of-bundle link in {relative}:{line_number}: {destination}")
    return errors


def check_bundle(root: Path) -> list[str]:
    skill = root / SKILL_PATH
    errors = check_uradori(skill / SCRIPTS)
    if errors:
        return errors
    return check_upstream(skill) + check_licenses(root, skill) + check_markdown_links(root, skill)


def main() -> int:
    if sys.version_info < (3, 12):
        print("Bundle verification requires Python 3.12 or later.", file=sys.stderr)
        return 1
    try:
        errors = check_bundle(ROOT)
    except (OSError, ValueError, KeyError, TypeError, SyntaxError) as exc:
        errors = [f"Cannot verify bundle: {exc}"]
    if errors:
        for error in errors:
            print(error, file=sys.stderr)
        return 1
    print("Uradori bundle and upstream files verified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
