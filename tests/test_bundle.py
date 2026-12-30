from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL_PATH = Path("skills/deadlock-uradori")
CHECK_PATH = Path("tools/check_upstream.py")


class BundleTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.skill = self.root / SKILL_PATH
        self.scripts = self.skill / "scripts"
        self.upstream = self.scripts / "imozuru"
        shutil.copytree(ROOT / SKILL_PATH, self.skill)
        self.checker = self.root / CHECK_PATH
        self.checker.parent.mkdir(parents=True)
        shutil.copy2(ROOT / CHECK_PATH, self.checker)
        if (ROOT / "LICENSE").is_file():
            shutil.copy2(ROOT / "LICENSE", self.root / "LICENSE")

    def run_python(self, script, *arguments, cwd=None):
        return subprocess.run(
            [sys.executable, "-I", "-B", "-X", "utf8", str(script), *map(str, arguments)],
            cwd=cwd or self.root,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=30,
        )

    def assert_success(self, result):
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_repository_bundle(self):
        result = self.run_python(ROOT / CHECK_PATH)
        self.assert_success(result)

    @unittest.skipUnless(shutil.which("git"), "ZIP packaging requires Git")
    def test_release_archive_preserves_upstream_bytes_with_autocrlf(self):
        # The release command archives the skills subtree, excluding root attributes.
        shutil.copy2(ROOT / "skills/.gitattributes", self.root / "skills")
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}

        def git(*args):
            return subprocess.check_output(
                ["git", "-c", "core.autocrlf=true", "-c", "core.safecrlf=false", *args],
                cwd=self.root, env=env, timeout=20, stderr=subprocess.PIPE,
            )

        git("init", "-q", "--template=")
        git("add", "-f", "--", "skills")
        tree = git("write-tree").decode().strip()
        git("archive", "--format=zip", "--output=skill.zip", tree + ":skills", self.skill.name)
        with zipfile.ZipFile(self.root / "skill.zip") as archive:
            self.assertIn("deadlock-uradori/scripts/matches.py", archive.namelist())
            self.assertIn("deadlock-uradori/scripts/match_discovery.py", archive.namelist())
            self.assertIn("deadlock-uradori/scripts/match_hero.py", archive.namelist())
            self.assertIn("deadlock-uradori/scripts/asset_catalog.py", archive.namelist())
            self.assertIn("deadlock-uradori/scripts/item_stats.py", archive.namelist())
            self.assertIn("deadlock-uradori/scripts/deadlock_api.py", archive.namelist())
            for path in ("scripts/build.py", "scripts/build_plan.py", "scripts/build_code.py", "references/build.md"):
                self.assertIn("deadlock-uradori/" + path, archive.namelist())
            self.assertIn("deadlock-uradori/references/item-stats.md", archive.namelist())
            manifest = json.loads(archive.read("deadlock-uradori/imozuru.lock.json"))
            for name, entry in manifest["files"].items():
                path = "deadlock-uradori/scripts/imozuru/" + name
                self.assertEqual(archive.getinfo(path).file_size, entry["bytes"], name)
                with archive.open(path) as stream:
                    self.assertEqual(hashlib.file_digest(stream, "sha256").hexdigest(), entry["sha256"], name)

    def test_standalone_skill_cli(self):
        standalone = self.root / "standalone"
        shutil.move(self.skill, standalone)
        scripts = standalone / "scripts" / "imozuru"
        for name in ("ingest", "frontier", "jobs", "corpus"):
            with self.subTest(cli=name):
                self.assert_success(self.run_python(scripts / f"{name}.py", "--help"))

        matches = standalone / "scripts" / "matches.py"
        build = matches.with_name("build.py")
        self.assert_success(self.run_python(build, "--help"))
        plan = self.root / "plan.json"
        plan.write_text('{"hero":"Hero","name":"Draft","groups":[{"name":"Core","items":["A"]}]}')
        result = self.run_python(build, self.root / "empty", plan)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(json.loads(result.stdout)["error"], "offline_miss")
        self.assert_success(self.run_python(standalone / "scripts" / "item_stats.py", "--help"))
        self.assert_success(self.run_python(matches, "--help"))
        result = self.run_python(matches, self.root / "empty", "123", "--hero", "Silver")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(json.loads(result.stdout)["error"], "offline_miss")
        finder = matches.with_name("match_discovery.py")
        self.assert_success(self.run_python(finder, "--help"))
        result = self.run_python(finder, self.root / "empty", "2026-01-01",
                                 "--at", "10:00", "--kills-behind", "5")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(json.loads(result.stdout)["error"], "offline_miss")
        # The cache must stay outside the entire skill, including its root.
        result = self.run_python(matches, standalone, "123")
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertIn("outside the skill", result.stderr)
        match_topic = self.root / "match-topic"
        match_topic.mkdir()
        result = self.run_python(matches, match_topic, "123")
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        summary = json.loads(result.stdout)
        self.assertEqual(summary["requests"], 0)
        self.assertEqual(summary["failed"], 1)

        # fetch uses its own argument parser. Invalid usage exits before any network access.
        result = self.run_python(scripts / "fetch.py")
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)

        topic = self.root / "topic"
        frontier = scripts / "frontier.py"
        result = self.run_python(
            frontier, "init", topic, "--gear", "2", "--no-auto-gear3",
            "--question", "Example question?", "--json",
        )
        self.assert_success(result)
        self.assertTrue((topic / "frontier.json").is_file())
        result = self.run_python(frontier, "next", topic, "--json")
        self.assert_success(result)
        self.assertTrue(json.loads(result.stdout)["nodes"])
        result = self.run_python(scripts / "corpus.py", "rebuild", topic, "--json")
        self.assert_success(result)
        self.assertEqual(json.loads(result.stdout)["total"], 0)

    def test_corpus_summary_flags_a_broken_log_even_on_success(self):
        topic = self.root / "topic"
        (topic / "sources").mkdir(parents=True)
        (topic / "fetch-log.jsonl").write_bytes(b'{"url":\n')
        result = self.run_python(self.upstream / "corpus.py", "rebuild", topic)
        self.assert_success(result)
        self.assertIn("保存0", result.stdout)
        self.assertIn("壊れた記録1", result.stdout)

    def test_modified_missing_and_extra_upstream_files(self):
        source = self.upstream / "fetch.py"
        original = source.read_bytes()
        source.write_bytes(bytes([original[0] ^ 1]) + original[1:])
        result = self.run_python(self.checker)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("SHA-256 mismatch: fetch.py", result.stderr)
        source.write_bytes(original + b"\n")
        result = self.run_python(self.checker)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("size mismatch: fetch.py", result.stderr)
        source.write_bytes(original)
        (self.upstream / "LICENSE").unlink()
        (self.upstream / "extra.py").touch()
        result = self.run_python(self.checker)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Missing upstream file: LICENSE", result.stderr)
        self.assertIn("Unexpected upstream entry: extra.py", result.stderr)

    def test_upstream_provenance(self):
        path = self.skill / "imozuru.lock.json"
        original = path.read_text(encoding="utf-8")
        for key, value, message in (
            ("repository", "https://example.invalid/imozuru", "upstream repository"),
            ("commit", "a123456", "upstream commit ID"),
            ("tag", None, "upstream release tag"),
            ("source", "scripts/other.py", "upstream source path: fetch.py"),
            ("mode", None, "upstream file mode: fetch.py"),
        ):
            with self.subTest(key=key):
                manifest = json.loads(original)
                target = manifest["files"]["fetch.py"] if key in ("source", "mode") else manifest
                if value is None:
                    del target[key]
                else:
                    target[key] = value
                path.write_text(json.dumps(manifest), encoding="utf-8")
                result = self.run_python(self.checker)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(message, result.stderr)

    def test_uradori_directory_is_checked_separately(self):
        project = self.scripts
        source = project / "matches.py"
        source.unlink()
        (project / "fetch.py").touch()
        (project / "nested").mkdir()
        result = self.run_python(self.checker)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Missing Uradori file: matches.py", result.stderr)
        self.assertIn("Unexpected Uradori entry: fetch.py", result.stderr)
        self.assertIn("Unexpected Uradori entry: nested", result.stderr)
        (project / "imozuru").rename(self.root / "outside")
        result = self.run_python(self.checker)
        self.assertIn("Missing imozuru directory", result.stderr)

    def test_uradori_import_closure(self):
        reader = self.scripts / "matches.py"
        with reader.open("a", encoding="utf-8") as stream:
            stream.write("\nimport missing_dependency\n")
        result = self.run_python(self.checker)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Unbundled import in matches.py: missing_dependency", result.stderr)

    def test_import_closure(self):
        source = self.upstream / "corpus.py"
        changed = source.read_bytes() + b"\nimport missing_dependency\nimport deadlock_api\n"
        source.write_bytes(changed)
        lock_path = self.skill / "imozuru.lock.json"
        lock = json.loads(lock_path.read_text(encoding="utf-8"))
        lock["files"][source.name].update(bytes=len(changed), sha256=hashlib.sha256(changed).hexdigest())
        lock_path.write_text(json.dumps(lock), encoding="utf-8")
        result = self.run_python(self.checker)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Unbundled import in corpus.py: missing_dependency", result.stderr)
        self.assertIn("Unbundled import in corpus.py: deadlock_api", result.stderr)

    def test_markdown_relative_links(self):
        (self.root / "LICENSE").write_bytes(b"Example license\n")
        (self.skill / "LICENSE").write_bytes(b"Example license\n")
        document = self.skill / "test-links.md"
        document.write_text(
            "[local](scripts/imozuru/fetch.py)\n"
            "[remote](https://example.invalid/missing)\n"
            "`[example](missing.md)`\n"
            "```markdown\n[example](missing.md)\n```\n",
            encoding="utf-8",
        )
        self.assert_success(self.run_python(self.checker))
        with document.open("a", encoding="utf-8") as stream:
            stream.write("[missing](missing.md#section)\n[escape](../../tools/check_upstream.py)\n")
        result = self.run_python(self.checker)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("missing.md", result.stderr)
        self.assertIn("../../tools/check_upstream.py", result.stderr)

    def test_project_license_copies(self):
        project_license = self.root / "LICENSE"
        skill_license = self.skill / "LICENSE"
        project_license.write_text("Example license\n", encoding="utf-8")
        skill_license.write_bytes(project_license.read_bytes())
        self.assert_success(self.run_python(self.checker))
        skill_license.write_text("Changed license\n", encoding="utf-8")
        result = self.run_python(self.checker)
        self.assertNotEqual(result.returncode, 0)
        skill_license.unlink()
        result = self.run_python(self.checker)
        self.assertNotEqual(result.returncode, 0)
        project_license.unlink()
        result = self.run_python(self.checker)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Project LICENSE must be included", result.stderr)


if __name__ == "__main__":
    unittest.main()
