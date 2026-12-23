"""Keep the installed guides in sync with the bundled CLI examples."""

import shlex
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1] / "skills" / "deadlock-uradori"


class GuideTests(unittest.TestCase):
    def test_documented_script_paths(self):
        # Markdown link checks skip code blocks. Check the exact spelling here
        # even on systems with case-insensitive paths.
        scripts = {p.relative_to(SKILL).as_posix() for p in (SKILL / "scripts").rglob("*.py")
                   if p.is_file()}
        guides = [SKILL / "SKILL.md", *(SKILL / "references").glob("*.md")]
        used = set()
        for guide in guides:
            for number, line in enumerate(guide.read_text(encoding="utf-8").splitlines(), 1):
                if not line.startswith(("python ", "python3 ")):
                    continue
                with self.subTest(guide=guide.name, line=number):
                    args = shlex.split(line)
                    script = next((arg for arg in args if arg.endswith(".py")), None)
                    self.assertIn(script, scripts)
                    used.add(script)
        self.assertIn("scripts/imozuru/frontier.py", used)
        self.assertIn("scripts/matches.py", used)

    def test_deep_search_stays_within_the_bundle(self):
        guide = (SKILL / "references" / "gear2.md").read_text(encoding="utf-8")
        starts = [shlex.split(line) for line in guide.splitlines()
                  if "scripts/imozuru/frontier.py init " in line]
        self.assertTrue(starts)
        for args in starts:
            self.assertIn("--gear", args)
            self.assertEqual(args[args.index("--gear") + 1], "2")
            self.assertIn("--no-auto-gear3", args)
