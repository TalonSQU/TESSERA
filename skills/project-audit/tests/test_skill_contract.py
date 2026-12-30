"""Structural acceptance only; not evaluation of agent behavior."""
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]


class ContractTests(unittest.TestCase):
    def test_metadata(self):
        source = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        head = source.split("---\n", 2)[1]
        self.assertRegex(head, r"(?m)^name: project-audit$")
        self.assertRegex(head, r"(?m)^description:")
        self.assertRegex((ROOT / "VERSION").read_text().strip(), r"^\d+\.\d+\.\d+$")

    def test_translation_pairs(self):
        for file in ROOT.rglob("*.md"):
            if file.name.endswith(".en.md"):
                continue
            other = ROOT / "references/SKILL.en.md" if file == ROOT / "SKILL.md" else file.with_name(file.stem + ".en.md")
            self.assertTrue(other.is_file(), file.name)
            self.assertIn("English", file.read_text(encoding="utf-8")[:1500])
            self.assertIn("Русский", other.read_text(encoding="utf-8")[:1500])
        self.assertFalse((ROOT / "references/SKILL.en.md").read_text(encoding="utf-8").startswith("---\n"))

    def test_relative_links(self):
        for file in ROOT.rglob("*.md"):
            for target in re.findall(r"\]\(([^)]+\.md)\)", file.read_text(encoding="utf-8")):
                link = (file.parent / target).resolve()
                self.assertTrue(link.is_relative_to(ROOT))
                self.assertTrue(link.is_file(), f"{file.name}: {target}")

    def test_directions(self):
        expected = [f"A{i:02d}" for i in range(1, 31)]
        for file in ("DIRECTIONS.md", "DIRECTIONS.en.md"):
            self.assertEqual(re.findall(r"(?m)^\| (A\d\d) \|", (ROOT / "references" / file).read_text(encoding="utf-8")), expected)

    def test_acceptance(self):
        expected = [f"E{i:02d}" for i in range(1, 21)]
        for file in ("ACCEPTANCE.md", "ACCEPTANCE.en.md"):
            self.assertEqual(re.findall(r"(?m)^\| (E\d\d) \|", (ROOT / "references" / file).read_text(encoding="utf-8")), expected)

    def test_version_headings(self):
        version = (ROOT / "VERSION").read_text().strip()
        for file in ("CHANGELOG.md", "CHANGELOG.en.md"):
            self.assertRegex((ROOT / file).read_text(encoding="utf-8"), r"(?m)^## " + re.escape(version) + r"(?:\s|$)")

    def test_optional_inventory_contract(self):
        for file, reference in (("SKILL.md", "references/INVENTORY.md"),
                                ("references/SKILL.en.md", "INVENTORY.en.md")):
            text = (ROOT / file).read_text(encoding="utf-8")
            self.assertIn("scripts/inventory.py", text)
            self.assertIn(reference, text)
            self.assertIn("SCOPED_COMPLETE", text)
        self.assertTrue((ROOT / "scripts" / "inventory.py").is_file())

    def test_optional_git_inspector_contract(self):
        for file, reference in (("SKILL.md", "references/GIT_INSPECTOR.md"),
                                ("references/SKILL.en.md", "GIT_INSPECTOR.en.md")):
            text = (ROOT / file).read_text(encoding="utf-8")
            self.assertIn("scripts/git_inspector.py", text)
            self.assertIn(reference, text)
            self.assertIn("OBSERVED", text)
            self.assertIn("STALE", text)
        self.assertTrue((ROOT / "scripts" / "git_inspector.py").is_file())

    def test_optional_github_tree_contract(self):
        for file, reference in (("SKILL.md", "references/GITHUB_TREE_SNAPSHOT.md"),
                                ("references/SKILL.en.md", "GITHUB_TREE_SNAPSHOT.en.md")):
            text = (ROOT / file).read_text(encoding="utf-8")
            self.assertIn("scripts/github_tree_snapshot.py", text)
            self.assertIn(reference, text)
        self.assertTrue((ROOT / "scripts" / "github_tree_snapshot.py").is_file())

    def test_roadmap(self):
        for file in ("ROADMAP.md", "ROADMAP.en.md"):
            body = (ROOT / "references" / file).read_text(encoding="utf-8")
            self.assertEqual(re.findall(r"(?m)^\| (I|II|III|IV|V) \|", body), ["I", "II", "III", "IV", "V"])


if __name__ == "__main__":
    unittest.main()
