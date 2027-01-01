import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from check_release_notes import check
from release_automation import Blocked


class ReleaseNotesPreflightTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        (self.root / ".github").mkdir()
        (self.root / "docs").mkdir()
        (self.root / "VERSION").write_text("0.3.0\n", encoding="utf-8")
        self.intent = self.root / ".github/release-intent.json"
        self.intent.write_text(json.dumps(dict(schema_version=2, mode="current",
                                               version="0.3.0", prepare=True)), encoding="utf-8")
        self.notes = [self.root / ("docs/RELEASE_NOTES_0_3_0" + s) for s in (".md", ".en.md")]
        self.git("init")
        for path in self.notes:
            path.write_text("# TESSERA 0.3.0\n", encoding="utf-8")
        self.commit()

    def git(self, *args):
        return subprocess.run(["git", "-C", str(self.root), *args], check=True,
                              capture_output=True, timeout=30)

    def commit(self):
        self.git("add", ".")
        self.git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                 "commit", "-m", "Fixture")

    def test_valid(self):
        self.assertEqual(check(self.root), "PASS")

    def test_untracked_notes_do_not_count(self):
        self.git("rm", "--cached", str(self.notes[0]))
        self.git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                 "commit", "-m", "Remove note")
        with self.assertRaisesRegex(Blocked, "RELEASE_NOTES_MISSING"):
            check(self.root)

    def test_empty_and_broken_link(self):
        for content in ("", "[missing](absent.md)"):
            with self.subTest(content=content):
                self.notes[0].write_text(content, encoding="utf-8")
                with self.assertRaises(Blocked):
                    check(self.root)

    def test_committed_wrong_version_and_broken_link(self):
        for content in ("# TESSERA 0.4.0\n", "# TESSERA 0.3.0\n[missing](absent.md)\n"):
            with self.subTest(content=content):
                self.notes[0].write_text(content, encoding="utf-8")
                self.commit()
                with self.assertRaises(Blocked):
                    check(self.root)

    def test_historical_intent_does_not_block_microversions(self):
        (self.root / "VERSION").write_text("0.3.1", encoding="utf-8")
        self.assertEqual(check(self.root), "NOT_APPLICABLE")


if __name__ == "__main__":
    unittest.main()
