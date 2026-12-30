"""Preregistered research plan contract tests; no network."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from research_plan import MapError, prepare


def fixture():
    return {"schema_version": 1, "question": "Which approach meets the constraints?",
            "subquestions": [{"id": "q1", "question": "What does the primary source support?"}],
            "assumptions": ["The target is a bounded pilot"], "include": ["Primary documentation"],
            "exclude": ["Unattributed claims"], "source_classes": ["OFFICIAL_DOC", "SOURCE_CODE"],
            "stop": {"condition": "Stop when each question has a source or budget ends",
                     "max_queries": 10, "max_sources": 8}}


class ResearchPlanTests(unittest.TestCase):
    def test_digest_binds_plan_without_running_research(self):
        data = fixture()
        result = prepare(data)
        self.assertEqual(result["execution"], "NOT_RUN")
        self.assertFalse(result["authorization_granted"])
        self.assertEqual(prepare(data, result["plan_sha256"]), result)
        data["stop"]["max_queries"] += 1
        with self.assertRaisesRegex(MapError, "RESEARCH_PLAN_CHANGED"):
            prepare(data, result["plan_sha256"])

    def test_conflicts_duplicates_and_limits_are_rejected(self):
        for mutate in (lambda d: d["exclude"].append("primary documentation"),
                       lambda d: d["subquestions"].append(deepcopy(d["subquestions"][0])),
                       lambda d: d["source_classes"].append("UNKNOWN"),
                       lambda d: d["stop"].update(max_queries=True),
                       lambda d: d["stop"].update(max_sources=513),
                       lambda d: d.update(include=[])):
            data = fixture()
            mutate(data)
            with self.assertRaises(MapError):
                prepare(data)


if __name__ == "__main__":
    unittest.main()
