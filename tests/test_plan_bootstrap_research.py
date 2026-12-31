import copy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from plan_bootstrap_research import MapError, trace_research


def fixture():
    return {"schema_version": 1, "max_age_days": 30,
            "research": {"schema_version": 1, "as_of": "2026-12-30",
                "sources": [{"id": "s1", "origin": "origin1", "locator": "fixture",
                             "access": "FULL", "observed_on": "2026-12-29"}],
                "claims": [{"id": "c1", "support": ["s1"], "counter": []}]},
            "requirements": [{"id": "r1", "claim_ids": ["c1"], "acceptance": "Check result"}],
            "decisions": [{"id": "d1", "requirement_ids": ["r1"],
                           "outcome": "ADAPT", "reason": "Reuse existing contract"}]}


class BootstrapResearchTests(unittest.TestCase):
    def test_links_and_fingerprint(self):
        data = fixture()
        result = trace_research(data)
        self.assertFalse(result["requirements"][0]["review_required"])
        self.assertFalse(result["execution_authorized"])
        self.assertEqual(result["semantic_support"], "NOT_VERIFIED")
        data["decisions"][0]["reason"] = "Changed reason"
        self.assertNotEqual(trace_research(data)["input_sha256"], result["input_sha256"])

    def test_stale_and_missing_links_require_review(self):
        data = fixture()
        data["research"]["sources"][0]["observed_on"] = "2026-01-01"
        self.assertTrue(trace_research(data)["requirements"][0]["review_required"])
        data["requirements"][0]["claim_ids"] = []
        data["decisions"] = []
        self.assertTrue(trace_research(data)["requirements"][0]["review_required"])

    def test_unresolved_sources_require_review(self):
        for relation in ('support', 'counter'):
            for access, observed in (('PARTIAL', '2026-12-29'), ('UNAVAILABLE', '2026-12-29'),
                                     ('FULL', '2025-01-01')):
                with self.subTest(relation=relation, access=access, observed=observed):
                    data = fixture()
                    data['research']['sources'].append(dict(data['research']['sources'][0],
                        id='s2', origin='origin2', locator='fixture2', access=access, observed_on=observed))
                    data['research']['claims'][0][relation].append('s2')
                    result = trace_research(data)['requirements'][0]
                    self.assertTrue(result['review_required'])
                    self.assertEqual(result['unresolved_sources'], {'c1': ['s2']})

    def test_unknown_and_duplicate_references_are_rejected(self):
        data = fixture()
        data["requirements"][0]["claim_ids"] = ["unknown"]
        with self.assertRaises(MapError):
            trace_research(data)
        data = fixture()
        data["requirements"].append(copy.deepcopy(data["requirements"][0]))
        with self.assertRaisesRegex(MapError, "BOOTSTRAP_DUPLICATE_REQUIREMENT"):
            trace_research(data)
        data = fixture()
        data["decisions"][0]["requirement_ids"] = ["unknown"]
        with self.assertRaises(MapError):
            trace_research(data)


if __name__ == "__main__":
    unittest.main()
