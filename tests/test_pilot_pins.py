"""Keep the executable four-skill pilot consistent with reviewed published pins."""
import json
import os
import pathlib
import re
import subprocess
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SKILLS = {"microversion-release", "project-audit", "repository-workflow", "project-cleanup"}
PIN = r"refs/tags/[a-z-]+/v[0-9]+\.[0-9]+\.[0-9]+"
ROW = re.compile(r"(?m)^\| ([a-z-]+) \| \x60(" + PIN +
                 r")\x60 \| \x60([0-9a-f]{40})\x60 \| \x60([0-9a-f]{40})\x60 \|$")
CASE = re.compile(r"(?m)^        '([a-z-]+)' \{ '(" + PIN + r")' \}$")


class PilotPinsTests(unittest.TestCase):
    def read(self, name):
        return (ROOT / "docs" / name).read_text(encoding="utf-8")

    def mapping(self, text):
        current = text.split("\n## ", 2)[1]
        rows = ROW.findall(current)
        self.assertEqual(len(rows), len(SKILLS))
        mapping = {skill: (pin, commit, tree) for skill, pin, commit, tree in rows}
        self.assertEqual(set(mapping), SKILLS)
        for skill, (pin, _, _) in mapping.items():
            self.assertTrue(pin.startswith("refs/tags/" + skill + "/v"))
        return mapping

    def git(self, *args):
        env = {key: value for key, value in os.environ.items()
               if not (key.upper().startswith("GIT_") and key.upper() != "GIT_PAGER")}
        result = subprocess.run(["git", "-C", str(ROOT), *args], env=env,
                                capture_output=True, text=True, check=True, timeout=15)
        return result.stdout.strip()

    def test_documented_pins_match_the_verified_catalog_snapshot(self):
        match = re.search(r"Verified catalog snapshot: `([^`]+)`", self.read("AGENT_PILOT.en.md"))
        self.assertIsNotNone(match)
        snapshot = match.group(1)
        catalog = json.loads(self.git("show", f"{snapshot}:CATALOG.json"))
        expected = {row["id"]: (row["ref"], row["version"]) for row in catalog["skills"]}
        self.assertEqual(set(expected), SKILLS)
        for name in ("AGENT_PILOT.md", "AGENT_PILOT.en.md"):
            for skill, (pin, commit, tree) in self.mapping(self.read(name)).items():
                self.assertEqual((pin, pin.rsplit("/v", 1)[1]), expected[skill])
                self.assertEqual(self.git("cat-file", "-t", pin), "tag")
                self.assertEqual(self.git("rev-parse", pin + "^{commit}"), commit)
                self.assertEqual(self.git("rev-parse", commit + ":skills/" + skill), tree)
                self.assertEqual(self.git("show", commit + ":skills/" + skill + "/VERSION"),
                                 expected[skill][1])

    def test_remote_install_requires_separate_home(self):
        for name in ("AGENT_PILOT.md", "AGENT_PILOT.en.md"):
            current = self.read(name).split("\n## ", 2)[1]
            self.assertIn("lockfile.RecordInstall", current)
            self.assertIn("os.UserHomeDir()", current)
            self.assertIn("LOCAL_COPY", current)

    def test_bilingual_table_is_identical(self):
        self.assertEqual(self.mapping(self.read("AGENT_PILOT.md")),
                         self.mapping(self.read("AGENT_PILOT.en.md")))

    def test_executable_install_matches_table(self):
        for name in ("AGENT_PILOT.md", "AGENT_PILOT.en.md"):
            with self.subTest(name=name):
                text = self.read(name)
                mapping = self.mapping(text)
                blocks = re.findall(r"(?ms)^\x60{3}powershell\n(.*?)^\x60{3}$", text)
                relevant = [block for block in blocks if "gh skill install TalonSQU/TESSERA" in block]
                self.assertEqual(len(relevant), 1)
                cases = CASE.findall(relevant[0])
                self.assertEqual(len(cases), len(SKILLS))
                self.assertEqual(dict(cases), {skill: row[0] for skill, row in mapping.items()})
                loop = re.findall(r"foreach \(\$skill in @\(([^)]+)\)\)", relevant[0])
                self.assertEqual(len(loop), 1)
                names = re.findall(r"'([a-z-]+)'", loop[0])
                self.assertEqual(len(names), len(SKILLS))
                self.assertEqual(set(names), SKILLS)
                command = re.findall(r"gh skill install TalonSQU/TESSERA skills/project-cleanup --pin ("+PIN+r")",
                                     text.split("\n## ", 2)[1])
                self.assertEqual(command, [mapping["project-cleanup"][0]])

    def test_readme_catalog_matches_current_index(self):
        catalog = json.loads((ROOT / "CATALOG.json").read_text(encoding="utf-8"))
        expected = {row["id"]: row["version"] for row in catalog["skills"]}
        # Historical pilot remains fixed above. Current catalog is extensible;
        # retain its historical members and reject duplicate/current table drift.
        self.assertTrue(SKILLS <= set(expected))
        self.assertEqual(len(expected), len(catalog["skills"]))
        for readme in ("README.md", "README.en.md"):
            body = (ROOT / readme).read_text(encoding="utf-8")
            rows = re.findall(
                r"(?m)^\| \[[^\n]+\]\(skills/([a-z-]+)/README(?:\.en)?\.md\) \| [^\n]+? \| ([0-9]+\.[0-9]+\.[0-9]+) — [^\n]+ \|$",
                body,
            )
            self.assertEqual(len(rows), len(expected))
            self.assertEqual(dict(rows), expected)
