import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

TOOL = Path(__file__).resolve().parents[1] / "tools/check_self_use_source.py"


class SourceBindingTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
        self.env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1", GIT_TERMINAL_PROMPT="0")
        def git(*args):
            return subprocess.check_output(["git", "-C", str(self.root), *args], env=self.env,
                                           stderr=subprocess.DEVNULL).decode().strip()
        git("init", "-q")
        skill = self.root / "skills/probe/SKILL.md"
        skill.parent.mkdir(parents=True)
        skill.write_text("fixture", encoding="utf-8")
        git("add", "skills")
        git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
            "commit", "-q", "-m", "fixture")
        self.commit = git("rev-parse", "HEAD")
        self.blob = git("rev-parse", "HEAD:skills/probe/SKILL.md")
        self.observation = self.root / "observation.json"

    def run_check(self, blobs, pin=None, commit=None):
        self.observation.write_text(json.dumps({"source_commit": self.commit,
            "source_blobs": blobs}), encoding="utf-8")
        expected = pin or hashlib.sha256(self.observation.read_bytes()).hexdigest()
        result = subprocess.run([sys.executable, "-B", str(TOOL), "--repo", str(self.root),
            "--observation", str(self.observation), "--expected-sha256", expected,
            "--expected-commit", commit or self.commit], env=self.env, capture_output=True, text=True)
        return result.returncode, json.loads(result.stdout)

    def test_matches_git_blob_without_claiming_execution(self):
        code, result = self.run_check({"skills/probe/SKILL.md": self.blob})
        self.assertEqual(code, 0)
        self.assertEqual(result["status"], "GIT_BLOBS_MATCH")
        self.assertEqual(result["matched_blobs"], 1)
        self.assertEqual(result["execution"], "NOT_VERIFIED")

    def test_rejects_mismatched_git_blob(self):
        code, result = self.run_check({"skills/probe/SKILL.md": "0" * 40})
        self.assertEqual(code, 1)
        self.assertEqual(result["reason"], "SOURCE_BLOB_MISMATCH")

    def test_pilot_report_identifies_tool_blob(self):
        raw = TOOL.read_bytes()
        digest = hashlib.sha1(b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw,
                               usedforsecurity=False).hexdigest()
        report = json.loads((TOOL.parents[1] / "docs/audits/self-use-source-binding.json").read_bytes())
        self.assertEqual(report["tool_blob"], digest)
        self.assertEqual([row["result"]["matched_blobs"] for row in report["observations"]], [5, 3])
        self.assertTrue(all(row["result"]["execution"] == "NOT_VERIFIED" for row in report["observations"]))

    def test_repository_identity_compares_canonical_paths(self):
        from unittest.mock import patch
        sys.path.insert(0, str(TOOL.parent))
        import check_self_use_source as source
        self.observation.write_text(json.dumps({"source_commit": self.commit,
            "source_blobs": {"skills/probe/SKILL.md": self.blob}}), encoding="utf-8")
        pin = hashlib.sha256(self.observation.read_bytes()).hexdigest()
        alias = self.root / ".." / self.root.name
        with patch.object(source, "ordinary_root", return_value=alias):
            result = source.verify(self.root, self.observation, pin, self.commit)
        self.assertEqual(result["status"], "GIT_BLOBS_MATCH")

    def test_time_budget_blocks_late_observation(self):
        from unittest.mock import patch
        sys.path.insert(0, str(TOOL.parent))
        import check_self_use_source as source
        self.observation.write_text(json.dumps({"source_commit": self.commit,
            "source_blobs": {"skills/probe/SKILL.md": self.blob}}), encoding="utf-8")
        pin = hashlib.sha256(self.observation.read_bytes()).hexdigest()
        with patch.object(source.time, "monotonic", side_effect=[0, 121]):
            with self.assertRaisesRegex(source.SourceError, "SOURCE_TIMEOUT"):
                source.verify(self.root, self.observation, pin, self.commit)

    def test_rejects_missing_and_symlink_tree_entries(self):
        code, result = self.run_check({"skills/probe/missing.md": self.blob})
        self.assertEqual((code, result["reason"]), (1, "SOURCE_BLOB_MISMATCH"))
        def git(*args):
            return subprocess.check_output(["git", "-C", str(self.root), *args], env=self.env,
                                           stderr=subprocess.DEVNULL).decode().strip()
        git("update-index", "--add", "--cacheinfo", "120000," + self.blob + ",skills/probe/link")
        git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
            "commit", "-q", "-m", "symlink fixture")
        self.commit = git("rev-parse", "HEAD")
        code, result = self.run_check({"skills/probe/link": self.blob})
        self.assertEqual((code, result["reason"]), (1, "SOURCE_BLOB_MISMATCH"))

    def test_rejects_wrong_pins_and_unsafe_paths(self):
        code, result = self.run_check({"skills/probe/SKILL.md": self.blob}, pin="0" * 64)
        self.assertEqual((code, result["reason"]), (1, "SOURCE_OBSERVATION_PIN_MISMATCH"))
        code, result = self.run_check({"skills/probe/SKILL.md": self.blob}, commit="0" * 40)
        self.assertEqual((code, result["reason"]), (1, "SOURCE_COMMIT_MISMATCH"))
        code, result = self.run_check({"skills/probe/../SKILL.md": self.blob})
        self.assertEqual((code, result["reason"]), (1, "SOURCE_BLOBS_INVALID"))


if __name__ == "__main__":
    unittest.main()
