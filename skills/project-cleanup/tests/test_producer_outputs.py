import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from root_policy import review_outputs


class ProducerOutputTests(unittest.TestCase):
    def test_exact_producer_and_path(self):
        result = review_outputs(
            [{"producer": "audit", "path": "docs/evidence/a.md"},
             {"producer": "audit", "path": "audit-report.md"},
             {"producer": "unknown", "path": "docs/evidence/b.md"}],
            {"audit": ["docs/evidence/a.md"]})
        self.assertEqual([r["decision"] for r in result["outputs"]], ["MATCH", "REVIEW", "REVIEW"])
        self.assertFalse(result["mutation_authorized"])

    def test_collision_and_invalid_paths(self):
        result = review_outputs([{"producer": "a", "path": "docs/x"},
                                 {"producer": "b", "path": "docs/X"}],
                                {"a": ["docs/x"], "b": ["docs/X"]})
        self.assertEqual([r["decision"] for r in result["outputs"]], ["REVIEW", "REVIEW"])
        for path in ("../x", "C:/x", "/x", "docs\\x", "docs//x"):
            with self.assertRaises(ValueError):
                review_outputs([{"producer": "a", "path": path}], {})

    def test_explicit_root_exception(self):
        result = review_outputs([{"producer": "version", "path": "VERSION"}],
                                {"version": ["VERSION"]})
        self.assertEqual(result["outputs"][0]["decision"], "MATCH")
        self.assertEqual(result["filesystem_verification"], "NOT_VERIFIED")

    def test_policy_collisions_and_invalid_names(self):
        result = review_outputs([{"producer": "a", "path": "docs/x"}],
                                {"a": ["docs/x"], "b": ["docs/X"]})
        self.assertEqual(result["outputs"][0]["decision"], "REVIEW")
        for path in ("docs/NUL.txt", "docs/file.", "docs/a*", "docs/file:stream"):
            with self.assertRaises(ValueError):
                review_outputs([], {"a": [path]})
