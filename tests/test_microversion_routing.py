"""Static routing contract only. Agent reads and execution require a live trace."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class FirstVersionRoutingTests(unittest.TestCase):
    def test_release_gate_uses_no_ambiguous_code_path(self):
        for path in ("skills/microversion-release/SKILL.md",
                     "skills/microversion-release/references/SKILL.en.md"):
            with self.subTest(path=path):
                text = (ROOT / path).read_text(encoding="utf-8")
                self.assertNotIn("`X.X.99`", text)
                self.assertIn("99", text)
                self.assertIn("RELEASE_GATE", text)

    def test_router_routes_initial_assignment_and_extraction(self):
        for path, terms in (
            ("tools/integrations/codex/tessera/SKILL.md",
             ("первичное назначение версии", "выделение проекта")),
            ("tools/integrations/codex/tessera/references/SKILL.en.md",
             ("initial version assignment", "project extraction")),
        ):
            with self.subTest(path=path):
                text = (ROOT / path).read_text(encoding="utf-8")
                row = next(line for line in text.splitlines()
                           if line.startswith("|") and "microversion-release" in line)
                for term in terms:
                    self.assertIn(term.casefold(), row.casefold())

    def test_discovery_metadata_mentions_first_assignment(self):
        for path in ("tools/integrations/codex/tessera/SKILL.md",
                     "skills/microversion-release/SKILL.md"):
            with self.subTest(path=path):
                text = (ROOT / path).read_text(encoding="utf-8")
                metadata = text.split("---", 2)[1].casefold()
                self.assertIn("первичн", metadata)
                self.assertIn("версии", metadata)

    def test_skill_explains_no_git_and_separates_release(self):
        for path, terms in (
            ("skills/microversion-release/SKILL.md",
             ("первичное назначение версии", "без Git", "0.0.0", "0.0.1")),
            ("skills/microversion-release/references/SKILL.en.md",
             ("initial version assignment", "without Git", "0.0.0", "0.0.1")),
        ):
            with self.subTest(path=path):
                text = (ROOT / path).read_text(encoding="utf-8")
                for term in terms:
                    self.assertIn(term.casefold(), text.casefold())

    def test_full_read_and_order_are_explicit(self):
        for path, terms in (
            ("tools/integrations/codex/tessera/SKILL.md",
             ("полный SKILL.md", "до инспекции", "до первого изменения версии")),
            ("tools/integrations/codex/tessera/references/SKILL.en.md",
             ("complete selected SKILL.md", "before inspection", "before the first version write")),
        ):
            with self.subTest(path=path):
                text = (ROOT / path).read_text(encoding="utf-8").casefold()
                for term in terms:
                    self.assertIn(term.casefold(), text)

    def test_version_calculation_without_git(self):
        script = ROOT / "skills/microversion-release/scripts/next_version.py"
        with tempfile.TemporaryDirectory() as directory:
            result = subprocess.run([sys.executable, "-B", str(script), "0.0.0"],
                                    cwd=directory, capture_output=True, text=True, check=True)
            self.assertEqual(result.stdout.strip(), "0.0.1")
            early_release = subprocess.run(
                [sys.executable, "-B", str(script), "0.0.0", "--mode", "release"],
                cwd=directory, capture_output=True, text=True)
            self.assertNotEqual(early_release.returncode, 0)
            self.assertEqual(list(Path(directory).iterdir()), [])


if __name__ == "__main__":
    unittest.main()
