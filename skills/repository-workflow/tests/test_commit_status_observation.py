"""Tests for bounded supplied commit status observations."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from commit_status_observation import classify_statuses


def example():
    return {"scope": {"repository_id": 9, "target_sha": "a" * 40},
            "expected": ["external"],
            "observation": {"repository_id": 9, "target_sha": "a" * 40, "total_count": 1,
                            "statuses": [{"id": 1, "context": "external", "state": "success"}]}}


class CommitStatusTests(unittest.TestCase):
    def test_states_and_no_authority(self):
        for state, decision in (("success", "SUCCESS_RECORDED"), ("pending", "WAIT_STATUS"),
                                ("failure", "REVIEW_STATUS"), ("error", "REVIEW_STATUS")):
            with self.subTest(state=state):
                data = example()
                data["observation"]["statuses"][0]["state"] = state
                before = deepcopy(data)
                result = classify_statuses(data)
                self.assertEqual(result["decision"], decision)
                self.assertFalse(result["execution_authorized"])
                self.assertEqual(result["required_policy"], "NOT_VERIFIED")
                self.assertEqual(data, before)

    def test_missing_and_partial(self):
        data = example()
        data["expected"].append("other")
        self.assertEqual(classify_statuses(data)["decision"], "REOBSERVE")
        data["observation"]["total_count"] = 2
        with self.assertRaises(ValueError):
            classify_statuses(data)

    def test_identity_duplicates_and_invalid_values(self):
        for mutate in (lambda d: d["observation"].update(target_sha="b" * 40),
                       lambda d: d["observation"].update(repository_id=True),
                       lambda d: d["expected"].append("external"),
                       lambda d: d["observation"]["statuses"].append({"id": 2, "context": "external", "state": "success"}),
                       lambda d: d["observation"]["statuses"][0].update(state="neutral")):
            data = example()
            mutate(data)
            data["observation"]["total_count"] = len(data["observation"]["statuses"])
            with self.assertRaises(ValueError):
                classify_statuses(data)


if __name__ == "__main__":
    unittest.main()
