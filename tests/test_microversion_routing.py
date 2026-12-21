"""Static routing contract only. Agent reads and execution require a live trace."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class FirstVersionRoutingTests(unittest.TestCase):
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


if __name__ == "__main__":
    unittest.main()
