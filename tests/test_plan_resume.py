import copy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "repository-workflow" / "tests"))
from plan_resume import checkpoint, PlanError
from test_task_snapshot import packet


def fixture():
    return {"goal": "Complete the requested work", "policy": {"max_active": 2, "research_stream": None},
            "observations": packet(), "checkpoint": None}


class ResumeTests(unittest.TestCase):
    def test_capture_and_match_without_authority(self):
        data = fixture()
        captured = checkpoint(data)
        self.assertEqual(captured["status"], "CHECKPOINT_PREPARED")
        self.assertNotIn(data["goal"], str(captured))
        data["checkpoint"] = captured["checkpoint"]
        matched = checkpoint(data)
        self.assertEqual(matched["status"], "CHECKPOINT_MATCHES")
        self.assertFalse(matched["execution_authorized"])
        self.assertIsNotNone(matched["next_action"])

    def test_goal_policy_and_snapshot_changes_require_reconciliation(self):
        data = fixture()
        data["checkpoint"] = checkpoint(data)["checkpoint"]
        for change, key in ((lambda x: x.update(goal="Different"), "goal_sha256"),
                            (lambda x: x["policy"].update(max_active=1), "policy_sha256"),
                            (lambda x: x["observations"]["assignments"][0]["task"].update(status="BLOCKED"),
                             "snapshot_sha256")):
            altered = copy.deepcopy(data)
            change(altered)
            result = checkpoint(altered)
            self.assertEqual(result["status"], "RECONCILE")
            self.assertIn(key, result["changed"])
            self.assertIsNone(result["next_action"])

    def test_repository_head_and_malformed_checkpoint(self):
        data = fixture()
        data["checkpoint"] = checkpoint(data)["checkpoint"]
        for scan in (data["observations"]["first"], data["observations"]["second"]):
            scan.update(head_before="c" * 40, head_after="c" * 40)
        self.assertIn("head", checkpoint(data)["changed"])
        data["checkpoint"]["head"] = "bad"
        with self.assertRaisesRegex(PlanError, "CONTINUITY_CHECKPOINT_INVALID"):
            checkpoint(data)


class ContextResumeTests(unittest.TestCase):
    def fixture(self):
        data = fixture()
        data["context"] = {"schema_version": 1, "common": ["AGENTS.md", "docs/ROADMAP.md"],
                           "streams": {"integration": ["docs/CI.md"], "core": ["docs/core.md"]}}
        data["files"] = {"AGENTS.md": "a" * 64, "docs/AGENTS.md": None,
                         "docs/ROADMAP.md": "b" * 64, "docs/core.md": "c" * 64}
        return data

    def test_context_and_observed_bytes_are_bound(self):
        data = self.fixture()
        captured = checkpoint(data)
        self.assertEqual(captured["checkpoint"]["schema_version"], 2)
        data["checkpoint"] = captured["checkpoint"]
        self.assertEqual(checkpoint(data)["status"], "CHECKPOINT_MATCHES")
        data["files"]["AGENTS.md"] = "d" * 64
        changed = checkpoint(data)
        self.assertEqual(changed["status"], "RECONCILE")
        self.assertIn("files_sha256", changed["changed"])
        self.assertIsNone(changed["next_action"])
        self.assertFalse(changed["execution_authorized"])

    def test_route_change_requires_reconciliation_at_same_head(self):
        data = self.fixture()
        data["checkpoint"] = checkpoint(data)["checkpoint"]
        data["context"]["streams"]["core"] = ["docs/new.md"]
        data["files"]["docs/new.md"] = data["files"].pop("docs/core.md")
        result = checkpoint(data)
        self.assertEqual(result["status"], "RECONCILE")
        self.assertIn("context_sha256", result["changed"])

    def test_incomplete_aliased_and_unhashed_context_is_rejected(self):
        for mutate in (lambda d: d["files"].pop("docs/AGENTS.md"),
                       lambda d: d["files"].update({"docs/core.md": None}),
                       lambda d: d["files"].update({"docs/CORE.md": "c" * 64}),
                       lambda d: d["context"]["streams"].update(core=["../outside.md"])):
            data = self.fixture()
            mutate(data)
            with self.assertRaises(PlanError):
                checkpoint(data)

    def test_legacy_checkpoint_remains_supported(self):
        data = fixture()
        data["checkpoint"] = checkpoint(data)["checkpoint"]
        self.assertEqual(checkpoint(data)["status"], "CHECKPOINT_MATCHES")

    def test_invalid_saved_context_and_instruction_alias_are_blocked(self):
        data = self.fixture()
        data["checkpoint"] = checkpoint(data)["checkpoint"]
        data["checkpoint"]["files_sha256"] = "invalid"
        with self.assertRaisesRegex(PlanError, "CONTINUITY_CHECKPOINT_INVALID"):
            checkpoint(data)
        data = self.fixture()
        data["context"]["common"].append("docs/agents.md")
        with self.assertRaises(PlanError):
            checkpoint(data)
        data = self.fixture()
        data["checkpoint"] = checkpoint(fixture())["checkpoint"]
        with self.assertRaisesRegex(PlanError, "CONTINUITY_CHECKPOINT_INVALID"):
            checkpoint(data)


if __name__ == "__main__":
    unittest.main()
