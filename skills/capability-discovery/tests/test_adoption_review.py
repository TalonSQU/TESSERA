"""Adoption review gate uses the existing bound Evidence Core report."""
import copy
from pathlib import Path
import sys
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import adoption_plan
import adoption_binding
import adoption_review


def fixture():
    plan = adoption_plan.make_plan({"schema_version": 1, "stage": "EXPERIMENT",
        "as_of": "2026-12-17T12:00:00Z", "baseline_sha256": "a" * 64,
        "candidate_sha256": "b" * 64, "context_sha256": "c" * 64})
    register = copy.deepcopy(plan["register"])
    snap = register["snapshot"]
    rows = []
    for criterion in register["criteria"]:
        key = criterion["id"]
        evidence_id = "check-" + key
        criterion["evidence_ids"] = [evidence_id]
        register["evidence"].append({"id": evidence_id, "scope": key,
            "snapshot_id": snap["id"], "fingerprint": snap["fingerprint"],
            "kind": "CHECK", "result": "PASS", "source": "synthetic",
            "observed_at": "2026-12-17T11:00:00Z", "limitations": []})
        row = {"id": key, "scope": key, "state": "PASS_RECORDED"}
        row.update({bucket: [] for bucket in adoption_review.BUCKETS})
        row["pass"] = [evidence_id]
        rows.append(row)
    report = {"schema_version": 1, "status": "REGISTER_VALIDATED",
              "register_sha256": adoption_binding.bind(plan, register)["register_sha256"],
              "snapshot_id": snap["id"], "criteria_total": len(rows), "criteria": rows}
    return plan, register, report


class AdoptionReviewTests(unittest.TestCase):
    def test_all_direct_passes_ready_for_review_only(self):
        plan, register, report = fixture()
        result = adoption_review.review(plan, register, report)
        self.assertEqual(result["status"], "READY_FOR_REVIEW")
        self.assertFalse(result["authorization_granted"])

    def test_conflict_and_false_pass_report_block(self):
        plan, register, report = fixture()
        register["evidence"][0]["result"] = "FAIL"
        report["register_sha256"] = adoption_binding.bind(plan, register)["register_sha256"]
        result = adoption_review.review(plan, register, report)
        self.assertEqual(result["status"], "REVIEW_REQUIRED")
        self.assertEqual(result["unresolved_criteria"], [register["criteria"][0]["id"]])

    def test_stale_report_and_missing_criteria_rejected(self):
        plan, register, report = fixture()
        report["register_sha256"] = "d" * 64
        with self.assertRaisesRegex(adoption_plan.PlanError, "REPORT_MISMATCH"):
            adoption_review.review(plan, register, report)
        plan, register, report = fixture()
        report["criteria"].pop()
        with self.assertRaisesRegex(adoption_plan.PlanError, "REPORT_CRITERIA"):
            adoption_review.review(plan, register, report)

    def test_indirect_and_stale_evidence_block(self):
        for change in ({"kind": "OBSERVATION"}, {"fingerprint": "d" * 64}):
            plan, register, report = fixture()
            register["evidence"][0].update(change)
            report["register_sha256"] = adoption_binding.bind(plan, register)["register_sha256"]
            with self.subTest(change=change):
                self.assertEqual(adoption_review.review(plan, register, report)["status"], "REVIEW_REQUIRED")


if __name__ == "__main__":
    unittest.main()
