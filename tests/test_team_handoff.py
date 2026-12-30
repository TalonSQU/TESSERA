"""Collaboration brief checks with declared snapshot data only."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from team_handoff import review, fingerprint
from plan_team_work import PlanError


def fixture():
    task = {"id": "review", "stream": "audit", "priority": "P1", "status": "READY",
            "depends_on": [], "write_scope": ["docs"], "read_only": False,
            "resources": [], "evidence": []}
    snapshot = {"actor": "sender", "assignments": {"review": "recipient"},
                "live_read_scope": {"review": ["src"]},
                "plan": {"streams": ["audit"], "tasks": [task]}}
    brief = {"schema_version": 1, "snapshot_sha256": fingerprint(snapshot),
             "task_id": "review", "sender": "sender", "recipient": "recipient",
             "read_scope": ["src/module.py"], "write_scope": ["docs/review.md"],
             "outputs": ["Review notes"], "checks": ["Check cited evidence"],
             "deadline": None, "budget": None}
    return snapshot, brief


class HandoffTests(unittest.TestCase):
    def test_receipt_is_bound_to_exact_brief_without_assignment_change(self):
        snapshot, brief = fixture()
        original = deepcopy(snapshot)
        result = review(snapshot, brief)
        self.assertEqual(result["receipt"], "NO_RECEIPT")
        receipt = {"actor": "recipient", "brief_sha256": result["brief_sha256"],
                   "state": "ACKNOWLEDGED", "evidence_ref": "review-1"}
        result = review(snapshot, brief, receipt)
        self.assertEqual(result["receipt"], "ACKNOWLEDGED_RECORDED")
        self.assertFalse(result["execution_authorized"])
        self.assertEqual(snapshot, original)
        brief["outputs"].append("Changed")
        with self.assertRaisesRegex(PlanError, "HANDOFF_RECEIPT"):
            review(snapshot, brief, receipt)

    def test_rejects_scope_expansion_and_stale_assignment(self):
        snapshot, brief = fixture()
        brief["write_scope"] = ["src"]
        with self.assertRaisesRegex(PlanError, "HANDOFF_SCOPE"):
            review(snapshot, brief)
        snapshot, brief = fixture()
        snapshot["assignments"]["review"] = "other"
        with self.assertRaisesRegex(PlanError, "HANDOFF_SNAPSHOT"):
            review(snapshot, brief)
        brief["snapshot_sha256"] = fingerprint(snapshot)
        with self.assertRaisesRegex(PlanError, "HANDOFF_ASSIGNMENT"):
            review(snapshot, brief)

    def test_unknown_receipt_and_missing_checks_rejected(self):
        snapshot, brief = fixture()
        brief["checks"] = []
        with self.assertRaisesRegex(PlanError, "HANDOFF_DETAILS"):
            review(snapshot, brief)
        snapshot, brief = fixture()
        receipt = {"actor": "other", "brief_sha256": fingerprint(brief),
                   "state": "ACKNOWLEDGED", "evidence_ref": "ref"}
        with self.assertRaisesRegex(PlanError, "HANDOFF_RECEIPT"):
            review(snapshot, brief, receipt)


if __name__ == "__main__":
    unittest.main()
