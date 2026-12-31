"""Check the retrospective Unicode research example without network access."""
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from research_coverage import reconcile


class UnicodeExampleTests(unittest.TestCase):
    def test_pinned_example_keeps_partial_sources_unverified(self):
        data = json.loads((ROOT / "examples" / "unicode-screening.json").read_text(encoding="utf-8"))
        result = reconcile(data)
        self.assertEqual(result["query_details"], "DECLARED")
        self.assertEqual(result["search_execution"], "NOT_VERIFIED")
        self.assertEqual(result["coverage"], "NOT_VERIFIED")
        self.assertEqual(result["stop_reason"], "INTERRUPTED")
        self.assertTrue(all(state == "NO_FULL_SOURCE_RECORDED"
                            for row in result["questions"] for state in row["states"]))
        self.assertFalse(result["authorization_granted"])


if __name__ == "__main__":
    unittest.main()
