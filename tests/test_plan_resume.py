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


if __name__ == "__main__":
    unittest.main()
