import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from storage_budget import evaluate

class StorageBudgetTests(unittest.TestCase):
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
