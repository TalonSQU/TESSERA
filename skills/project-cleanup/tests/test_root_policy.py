import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from root_policy import evaluate


class RootPolicyTests(unittest.TestCase):
    def test_explicit_evidence_and_unknown(self):
        entries = ["go.mod", "report.md", "cache", "start.cmd", "mystery", ".private"]
        policy = {
            "go.mod": {"class": "REQUIRED_ROOT", "evidence": ["go module discovery"]},
            "report.md": {"class": "MOVE_CANDIDATE", "evidence": ["producer and links reviewed"],
                          "consumers": "VERIFIED", "destination": "docs/evidence/report.md"},
            "cache": {"class": "REPRODUCIBLE", "evidence": ["pinned producer"],
                      "consumers": "UNKNOWN"},
            "start.cmd": {"class": "JUSTIFIED_ROOT", "evidence": ["preview arguments"]},
            ".private": {"class": "PRIVATE", "evidence": ["local policy"]},
        }
        result = evaluate(entries, policy)
        rows = {r["name"]: r["decision"] for r in result["entries"]}
        self.assertEqual(rows, {"go.mod": "KEEP", "report.md": "REVIEW_MOVE", "cache": "REVIEW",
                                "start.cmd": "KEEP", "mystery": "REVIEW", ".private": "KEEP"})
        self.assertFalse(result["mutation_authorized"])

    def test_missing_evidence_and_unsafe_destination(self):
        for row in ({"class": "REQUIRED_ROOT", "evidence": []},
                    {"class": "MOVE_CANDIDATE", "evidence": ["x"], "consumers": "VERIFIED", "destination": "../outside"}):
            self.assertEqual(evaluate(["x"], {"x": row})["entries"][0]["decision"], "REVIEW")

    def test_invalid_or_stale_inventory(self):
        for names, policy in [(["a", "A"], {}), (["../x"], {}), (["a"], {"b": {}})]:
            with self.assertRaises(ValueError):
                evaluate(names, policy)

    def test_reproducibility_is_only_review(self):
        result = evaluate(["cache"], {"cache": {
            "class": "REPRODUCIBLE", "evidence": ["pinned producer"],
            "consumers": "VERIFIED"}})
        self.assertEqual(result["entries"][0]["decision"], "REVIEW_REPRODUCIBLE")
        self.assertFalse(result["mutation_authorized"])
        self.assertEqual(result["inventory_completeness"], "NOT_VERIFIED")

    def test_portable_paths_and_unknown_consumers(self):
        for destination in ("/absolute", "C:/outside", "docs/../x", "docs\\x", "docs//x"):
            result = evaluate(["x"], {"x": {"class": "MOVE_CANDIDATE",
                "evidence": ["links"], "consumers": "VERIFIED", "destination": destination}})
            self.assertEqual(result["entries"][0]["decision"], "REVIEW")
        result = evaluate(["x"], {"x": {"class": "MOVE_CANDIDATE",
            "evidence": ["links"], "destination": "docs/x"}})
        self.assertEqual(result["entries"][0]["decision"], "REVIEW")

    def test_invalid_class_and_policy(self):
        for policy in ({"x": None}, {"x": {"class": "DELETE"}}):
            with self.assertRaises(ValueError):
                evaluate(["x"], policy)
