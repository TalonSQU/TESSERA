"""Validate the synthetic commercial claim maps with the existing research checker."""
import importlib.util
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "citation_map", ROOT / "skills/deep-research/scripts/citation_map.py")
citation_map = importlib.util.module_from_spec(spec)
spec.loader.exec_module(citation_map)


class CommercialClaimExampleTests(unittest.TestCase):
    def test_examples_and_limits(self):
        base = ROOT / "skills/commercial-readiness/references"
        maps = []
        for name in ("CLAIMS.md", "CLAIMS.en.md"):
            doc = (base / name).read_text(encoding="utf-8")
            maps.append(json.loads(doc.split("```json\n", 1)[1].split("\n```", 1)[0]))
        self.assertEqual(maps[0], maps[1])
        result = citation_map.evaluate(maps[0], max_age_days=30)
        states = {row["id"]: row["state"] for row in result["claims"]}
        self.assertEqual(states, {"price": "SUPPORT_RECORDED", "delivery": "NO_FULL_SOURCE_RECORDED",
                                  "location": "NO_FULL_SOURCE_RECORDED"})
        self.assertEqual(result["claim_support"], "NOT_VERIFIED")


if __name__ == "__main__":
    unittest.main()
