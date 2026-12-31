"""Reconcile supplied research results with a pinned plan."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from citation_map import MapError
from research_plan import prepare
from research_coverage import reconcile


def fixture():
    plan = {"schema_version": 1, "question": "What is supported?",
            "subquestions": [{"id": "q1", "question": "What is documented?"},
                             {"id": "q2", "question": "What is unknown?"}],
            "assumptions": [], "include": ["Primary"], "exclude": ["Unattributed"],
            "source_classes": ["OFFICIAL_DOC"],
            "stop": {"condition": "Each question has evidence", "max_queries": 2, "max_sources": 2}}
    citations = {"schema_version": 1, "as_of": "2026-12-30",
                 "sources": [{"id": "s1", "origin": "publisher", "locator": "fixture",
                              "access": "FULL", "observed_on": "2026-12-30"}],
                 "claims": [{"id": "c1", "support": ["s1"], "counter": []}]}
    return {"schema_version": 1, "plan": plan, "plan_sha256": prepare(plan)["plan_sha256"],
            "citation_map": citations, "question_claims": {"q1": ["c1"]},
            "search_log": [{"id": "query1", "question": "q1", "sources": ["s1"]}],
            "stop_reason": "INTERRUPTED"}


class CoverageTests(unittest.TestCase):
    def test_missing_question_and_unverified_execution(self):
        result = reconcile(fixture())
        self.assertEqual(result["questions"][1]["link_state"], "MISSING")
        self.assertEqual(result["search_execution"], "NOT_VERIFIED")
        self.assertEqual(result["unlogged_sources"], [])

    def test_changed_plan_unknown_claim_and_false_budget_stop(self):
        for mutate in (lambda d: d["plan"].update(question="Changed"),
                       lambda d: d["question_claims"].update(q1=["unknown"]),
                       lambda d: d.update(stop_reason="BUDGET_REPORTED")):
            data = fixture()
            mutate(data)
            with self.assertRaises(MapError):
                reconcile(data)

    def test_duplicate_query_and_budget_are_rejected(self):
        data = fixture()
        data["search_log"].append(deepcopy(data["search_log"][0]))
        with self.assertRaises(MapError):
            reconcile(data)
        data = fixture()
        data["search_log"] += [dict(data["search_log"][0], id="q2"),
                               dict(data["search_log"][0], id="q3")]
        with self.assertRaises(MapError):
            reconcile(data)

    def test_query_details_and_outcomes(self):
        data = fixture()
        data["schema_version"] = 2
        row = data["search_log"][0]
        row.update(query="official documentation", route="WEB_SEARCH",
                   observed_on="2026-12-30", outcome="FOUND")
        self.assertEqual(reconcile(data)["query_details"], "DECLARED")
        for change in ({"outcome": "NO_RESULTS"}, {"route": "UNKNOWN"},
                       {"observed_on": "2026-12-31"}, {"query": ""}):
            changed = deepcopy(data)
            changed["search_log"][0].update(change)
            with self.assertRaises(MapError):
                reconcile(changed)
        row.update(outcome="UNAVAILABLE", sources=[])
        self.assertEqual(reconcile(data)["unlogged_sources"], ["s1"])
        row.update(outcome="FOUND")
        with self.assertRaises(MapError):
            reconcile(data)


if __name__ == "__main__":
    unittest.main()
