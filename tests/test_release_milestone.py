import importlib.util
from pathlib import Path
import sys
import unittest
from unittest.mock import patch, Mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from core.release_milestone import required_milestone
import release_automation as release

spec = importlib.util.spec_from_file_location(
    "release_gate", ROOT / "skills/microversion-release/scripts/release_gate.py")
gate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gate)


class MilestoneTests(unittest.TestCase):
    def test_portable_gate_agrees_with_core_boundaries(self):
        for value in ("0.0.0", "0.2.28", "0.2.99", "0.2.100", "0.3.0", "1.0.0", "0.100.0"):
            with self.subTest(version=value):
                milestone = required_milestone(value)
                data = {"schema_version": 1,
                        "expected": {"repository": "example/project", "version": value,
                                     "commit": "a" * 40, "tag_object": "b" * 40, "ci_run_id": 42},
                        "intent": {"schema_version": 2, "mode": "current", "version": value, "prepare": True},
                        "report": {}, "milestone": {}}
                self.assertEqual("RELEASE_BEFORE_99" in gate.evaluate(data)["problems"], milestone is None)

    def test_version_boundaries(self):
        for version, expected in (("0.2.28", None), ("0.2.99", "v0.2.99"),
                                  ("0.2.100", "v0.2.99"), ("0.3.0", "v0.2.99"),
                                  ("1.0.0", "v0.99.99"), ("0.0.0", None),
                                  ("0.100.0", None), ("0.02.99", None)):
            with self.subTest(version=version):
                self.assertEqual(required_milestone(version), expected)

    def test_controller_blocks_early_without_network(self):
        with patch.object(release, "repo_api") as api:
            with self.assertRaisesRegex(release.Blocked, "RELEASE_BEFORE_99"):
                release.verify_milestone("0.2.28", "a" * 40)
            api.assert_not_called()

    def test_lightweight_and_unrelated_tags_block(self):
        ref = {"ref": "refs/tags/v0.2.99", "object": {"type": "commit", "sha": "a" * 40}}
        with patch.object(release, "repo_api", return_value=ref):
            with self.assertRaisesRegex(release.Blocked, "MILESTONE_TAG"):
                release.verify_milestone("0.2.99", "a" * 40)

    def test_manual_request_requires_exact_existing_tag_binding(self):
        intent = {"schema_version": 3, "mode": "manual-existing-tag", "version": "0.2.28",
                  "prepare": True, "commit": "a" * 40, "tag_object": "b" * 40, "ci_run_id": 42}
        self.assertEqual(release.parse_intent(intent), intent)
        for change in ({"schema_version": 2}, {"mode": "current"}, {"ci_run_id": True},
                       {"publish": True}, {"tag_object": "main"}, {"version": "0.100.0"},
                       {"version": "0.01.0"}):
            with self.subTest(change=change), self.assertRaises(release.Blocked):
                release.parse_intent({**intent, **change})

    def test_milestone_must_be_in_target_history(self):
        commit, tag = "a" * 40, "b" * 40
        ref = {"ref": "refs/tags/v0.2.99", "object": {"type": "tag", "sha": tag}}
        annotation = {"object": {"type": "commit", "sha": commit}}
        with patch.object(release, "repo_api", side_effect=[ref, annotation]), \
                patch.object(release, "verify_tag") as verify, \
                patch.object(release, "git_text", return_value="0.2.99"), \
                patch.object(release.subprocess, "run", return_value=Mock(returncode=1)) as run:
            with self.assertRaisesRegex(release.Blocked, "MILESTONE_NOT_ANCESTOR"):
                release.verify_milestone("0.3.0", "c" * 40)
            verify.assert_called_once_with("v0.2.99", commit, tag)
            self.assertNotIn("fetch", run.call_args.args[0])

    def test_target_requires_milestone_unless_exact_manual_request(self):
        sha, tag = "a" * 40, "b" * 40
        intent = {"schema_version": 2, "mode": "existing-tag", "version": "0.2.28",
                  "prepare": True, "commit": sha, "tag_object": tag, "ci_run_id": 42}
        with patch.object(release, "control_context", return_value=("c" * 40, intent)), \
                patch.object(release, "find_current_ci") as ci:
            with self.assertRaisesRegex(release.Blocked, "RELEASE_BEFORE_99"):
                release.target()
            ci.assert_not_called()
        intent.update(schema_version=3, mode="manual-existing-tag")
        with patch.object(release, "control_context", return_value=("c" * 40, intent)), \
                patch.object(release, "find_current_ci", return_value=43), \
                patch.object(release, "successful_ci") as ci, \
                patch.object(release, "verify_milestone") as milestone, \
                patch.object(release, "git_text", return_value="0.2.28"), \
                patch.object(release, "verify_tag", return_value=tag), \
                patch.object(release.subprocess, "run", return_value=Mock(returncode=0)):
            result = release.target()
            self.assertEqual((result["commit"], result["tag_object"], result["ci"]), (sha, tag, 42))
            ci.assert_called_once_with(42, sha)
            milestone.assert_not_called()
