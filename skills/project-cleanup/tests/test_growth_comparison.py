import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from storage_budget import compare_growth
from inventory import CATEGORIES, inventory


def snapshot(size, files=1, status="OBSERVED"):
    cats = {name: {"files": 0, "logical_bytes": 0} for name in CATEGORIES}
    cats["other"] = {"files": files, "logical_bytes": size}
    return {"schema_version": 1, "status": status, "scope": "SELECTED_ROOT_METADATA_WITH_EXCLUSIONS",
            "limits": {"entries": 200000, "depth": 64, "seconds": 30},
            "files": files, "logical_bytes": size, "categories": cats}


class GrowthComparisonTests(unittest.TestCase):
    def test_matched_workload(self):
        result = compare_growth(snapshot(10), snapshot(25, 2), "build-a", "build-a", 20)
        self.assertEqual(result["status"], "GROWTH")
        self.assertEqual(result["logical_bytes_delta"], 15)
        self.assertEqual(result["files_delta"], 1)
        self.assertEqual(result["category_deltas"]["other"]["logical_bytes"], 15)
        self.assertEqual(result["budget"]["status"], "OVER_BUDGET")
        self.assertFalse(result["mutation_authorized"])

    def test_incomparable_and_partial(self):
        a = snapshot(10)
        for b, workload, expected in [(snapshot(20), "different", "INCOMPARABLE"),
                                     (snapshot(20, status="PARTIAL"), "same", "UNKNOWN")]:
            result = compare_growth(a, b, "same", workload)
            self.assertEqual(result["status"], expected)
            self.assertIsNone(result["logical_bytes_delta"])
        b = snapshot(20)
        b["limits"]["depth"] = 2
        self.assertEqual(compare_growth(a, b, "same", "same")["status"], "INCOMPARABLE")

    def test_invalid_totals_and_identity(self):
        b = snapshot(20)
        b["categories"]["other"]["logical_bytes"] = 21
        with self.assertRaises(ValueError):
            compare_growth(snapshot(10), b, "same", "same")
        with self.assertRaises(ValueError):
            compare_growth(snapshot(10), snapshot(20), "", "")

    def test_no_growth_and_reduction(self):
        for size, status in [(10, "UNCHANGED"), (5, "DECREASE")]:
            self.assertEqual(compare_growth(snapshot(10), snapshot(size), "a", "a")["status"], status)

    def test_real_inventory_on_disposable_files(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "project"
            root.mkdir()
            (root / "source.txt").write_bytes(b"abc")
            before = inventory(root)
            (root / "source.txt").write_bytes(b"abcdef")
            after = inventory(root)
            result = compare_growth(before, after, "same-test", "same-test")
            self.assertEqual(result["logical_bytes_delta"], 3)
            self.assertEqual(result["category_deltas"]["other"]["logical_bytes"], 3)
