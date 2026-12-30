"""Declared integration evidence review, no Git or network."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from review_integration import review


def fixture():
    policy = {"checks": [{"name": "validate", "app_id": 15368}],
              "approvals": 1, "eligible_approvers": [10, 11]}
    contract = {"schema_version": 1, "repository_id": 1, "base_ref": "main",
                "base_sha": "a" * 40, "head_sha": "b" * 40, "candidate_sha": "c" * 40,
                "candidate_kind": "MERGE", "policy": policy}
    observed = {k: deepcopy(v) for k, v in contract.items() if k != "candidate_kind"}
    observed.update(candidate_parents=["a" * 40, "b" * 40],
                    checks=[{"name": "validate", "app_id": 15368, "sha": "c" * 40,
                             "status": "completed", "conclusion": "success"}],
                    reviews=[{"actor_id": 10, "state": "APPROVED", "head_sha": "b" * 40}],
                    mergeable=True, actor_authorized=True, rules_complete=True)
    return contract, observed


class IntegrationReviewTests(unittest.TestCase):
    def test_match_is_never_permission(self):
        contract, observed = fixture()
        result = review(contract, observed)
        self.assertEqual(result["status"], "REVIEW_MATCH_RECORDED")
        self.assertFalse(result["merge_authorized"])

    def test_changed_base_and_candidate_require_reconciliation(self):
        contract, observed = fixture()
        observed["base_sha"] = "d" * 40
        result = review(contract, observed)
        self.assertIn("SOURCE_OR_POLICY_CHANGED", result["reasons"])
        self.assertIn("CANDIDATE_MISMATCH", result["reasons"])

    def test_stale_or_wrong_app_checks_do_not_pass(self):
        for field, value in (("sha", "d" * 40), ("app_id", 9),
                             ("conclusion", "skipped"), ("status", "in_progress")):
            with self.subTest(field=field):
                contract, observed = fixture()
                observed["checks"][0][field] = value
                self.assertIn("REQUIRED_CHECK_UNCONFIRMED", review(contract, observed)["reasons"])

    def test_stale_and_ineligible_approvals_do_not_count(self):
        contract, observed = fixture()
        observed["reviews"][0]["head_sha"] = "d" * 40
        observed["reviews"].append({"actor_id": 12, "state": "APPROVED", "head_sha": "b" * 40})
        self.assertIn("APPROVALS_UNCONFIRMED", review(contract, observed)["reasons"])

    def test_incomplete_rules_and_denied_authority_block(self):
        contract, observed = fixture()
        observed.update(rules_complete=False, actor_authorized=False, mergeable=None)
        reasons = review(contract, observed)["reasons"]
        self.assertIn("RULES_INCOMPLETE", reasons)
        self.assertIn("AUTHORITY_NOT_DECLARED", reasons)
        self.assertIn("MERGEABILITY_UNCONFIRMED", reasons)

    def test_duplicate_check_or_review_is_invalid(self):
        for key in ("checks", "reviews"):
            contract, observed = fixture()
            observed[key].append(deepcopy(observed[key][0]))
            with self.assertRaises(ValueError):
                review(contract, observed)

    def test_impossible_merge_candidate_is_rejected(self):
        contract, observed = fixture()
        contract["candidate_sha"] = contract["head_sha"]
        observed["candidate_sha"] = observed["head_sha"]
        with self.assertRaisesRegex(ValueError, "INTEGRATION_CANDIDATE"):
            review(contract, observed)

    def test_head_candidate_requires_exact_head(self):
        contract, observed = fixture()
        contract.update(candidate_kind="HEAD", candidate_sha="b" * 40)
        observed.update(candidate_sha="b" * 40, candidate_parents=[])
        observed["checks"][0]["sha"] = "b" * 40
        self.assertEqual(review(contract, observed)["status"], "REVIEW_MATCH_RECORDED")


if __name__ == "__main__":
    unittest.main()
