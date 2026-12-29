import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from storage_budget import evaluate, review_staging_budget, space_observation

class StorageBudgetTests(unittest.TestCase):
    def test_space_measurements_do_not_claim_reclaimable_bytes(self):
        result = space_observation(1000, 200, 5000, 4900)
        self.assertEqual(result["observed_free_delta_bytes"], -100)
        self.assertEqual(result["allocated_bytes"], 200)
        self.assertIsNone(result["reclaimable_bytes"])
        self.assertIsNone(space_observation(1000, None, None, 5000)["observed_free_delta_bytes"])
        with self.assertRaises(ValueError):
            space_observation(True, None, None, None)

    def test_staging_budget_before_and_during(self):
        before = review_staging_budget(1000, 100, 800)
        self.assertEqual((before["status"], before["projected_headroom_bytes"]), ("ESTIMATED_FIT", 100))
        during = review_staging_budget(350, 100, 300)
        self.assertEqual((during["status"], during["projected_headroom_bytes"]), ("INSUFFICIENT", -50))
        self.assertFalse(during["mutation_authorized"])
        self.assertFalse(during["estimate_guarantee"])
        self.assertEqual(review_staging_budget(None, 100, 0)["status"], "UNKNOWN")
        self.assertEqual(review_staging_budget(50, 100, None)["status"], "INSUFFICIENT")
        self.assertEqual(review_staging_budget(500, 100, None)["status"], "UNKNOWN")
        for args in ((True, 1, 1), (10, -1, 1), (10, 1, 2**63)):
            with self.assertRaises(ValueError):
                review_staging_budget(*args)

    def test_comparison(self):
        for status, size, expected in [
            ("OBSERVED", 10, "WITHIN_OBSERVED_SCOPE"),
            ("OBSERVED", 11, "OVER_BUDGET"),
            ("PARTIAL", 10, "UNKNOWN"),
            ("PARTIAL", 11, "OVER_BUDGET"),
            ("OBSERVED", 0, "WITHIN_OBSERVED_SCOPE"),
        ]:
            with self.subTest(status=status, size=size):
                result = evaluate(dict(schema_version=1, status=status, logical_bytes=size), 10)
                self.assertEqual(result["status"], expected)
                self.assertEqual(result["observed_excess_bytes"], max(0, size-10))
                self.assertFalse(result["deletion_authorized"])
                self.assertEqual(result["whole_project"], "NOT_VERIFIED")
    def test_invalid(self):
        for size in (True, -1, None, 2**63):
            with self.assertRaises(ValueError):
                evaluate(dict(schema_version=1, status="OBSERVED", logical_bytes=size), 10)
        for budget in (True, 0, -1, 2**63):
            with self.assertRaises(ValueError):
                evaluate(dict(schema_version=1, status="OBSERVED", logical_bytes=1), budget)
        with self.assertRaises(ValueError):
            evaluate(dict(schema_version=1, status="BLOCKED", logical_bytes=0), 10)
