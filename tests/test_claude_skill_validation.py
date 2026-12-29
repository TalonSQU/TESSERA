import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from check_claude_skill_validation import ProbeError, probe


class ClaudeValidationTests(unittest.TestCase):
    def test_isolated_positive_and_negative_controls(self):
        seen = []

        def check(executable, directory, env, cwd):
            self.assertNotIn("ANTHROPIC_API_KEY", env)
            self.assertNotEqual(env["HOME"], os.environ.get("HOME"))
            raw = next(directory.glob("*/SKILL.md")).read_text(encoding="utf-8")
            invalid = "name: invalid-name" in raw
            seen.append(invalid)
            return (1, {"success": False, "contents": ["invalid"]}) if invalid else (
                0, {"success": True, "contents": []})

        result = probe(ROOT, Path(sys.executable), check)
        self.assertEqual(len(seen), result["skills"] * 2)
        self.assertEqual(seen, [False, True] * result["skills"])
        self.assertEqual(result["valid"], result["negative_controls"])
        self.assertEqual(result["activation"], "NOT_VERIFIED")

    def test_failed_controls_block(self):
        with self.assertRaisesRegex(ProbeError, "CLAUDE_NEGATIVE_CONTROL_FAILED"):
            probe(ROOT, Path(sys.executable), lambda *args: (0, {"success": True, "contents": []}))

    def test_invalid_executable_blocks(self):
        with self.assertRaisesRegex(ProbeError, "CLAUDE_EXECUTABLE_INVALID"):
            probe(ROOT, Path("claude"))
