"""Synthetic arithmetic and fail-closed pairing regressions, not agent trials."""
from copy import deepcopy
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "tools"))
import skill_lift as lift


class SkillLiftTests(unittest.TestCase):
    def setUp(self):
        self.plan = {"schema_version": 1, "subject_sha256": "a" * 64,
                     "context_sha256": "b" * 64, "cohort": "pilot",
                     "pairs": [{"id": name, "fixture_sha256": "c" * 64,
                                "rubric_sha256": "d" * 64, "first_arm": first}
                               for name, first in (("p1", "with"), ("p2", "without"))]}
        self.results = {"schema_version": 1, "plan_sha256": lift.plan_identity(self.plan)[0],
                        "trials": []}
        for pair in self.plan["pairs"]:
            for arm in lift.ARMS:
                self.results["trials"].append({
                    "pair_id": pair["id"], "arm": arm, "fixture_sha256": pair["fixture_sha256"],
                    "rubric_sha256": pair["rubric_sha256"],
                    "context_sha256": self.plan["context_sha256"],
                    "session_id": pair["id"] + "-" + arm, "result": "FAIL",
                    "activation": "NOT_OBSERVED" if arm == "without" else "NOT_VERIFIED",
                    "evidence_ref": "synthetic fixture",
                })

    def report(self):
        return lift.summarize(self.plan, self.results)

    def test_positive_lift(self):
        self.results["trials"][1]["result"] = "PASS"
        report = self.report()
        self.assertEqual(report["lift_pp"], {"numerator": 100, "denominator": 2})
        self.assertEqual(report["paired_outcomes"]["with_only"], 1)
        self.assertEqual(report["quality_claim"], "NOT_VERIFIED")

    def test_negative_lift(self):
        self.results["trials"][0]["result"] = "PASS"
        self.assertEqual(self.report()["lift_pp"], {"numerator": -100, "denominator": 2})

    def test_zero_lift_with_discordant_pairs(self):
        for i in (0, 3):
            self.results["trials"][i]["result"] = "PASS"
        report = self.report()
        self.assertEqual(report["lift_pp"]["numerator"], 0)
        self.assertEqual(report["paired_outcomes"]["with_only"], 1)
        self.assertEqual(report["paired_outcomes"]["without_only"], 1)

    def test_exact_paired_test(self):
        self.assertEqual(self.report()["paired_exact_test"]["p_value"],
                         {"numerator": 1, "denominator": 1})
        self.results["trials"][1]["result"] = "PASS"
        self.results["trials"][3]["result"] = "PASS"
        result = self.report()["paired_exact_test"]
        self.assertEqual(result["discordant_pairs"], 2)
        self.assertEqual(result["p_value"], {"numerator": 1, "denominator": 2})
        self.results["trials"][0]["activation"] = "NOT_VERIFIED"
        self.assertIsNone(self.report()["paired_exact_test"])

    def test_exact_paired_test_symmetry_and_bounds(self):
        self.assertEqual(lift.paired_exact_test(3, 2)["p_value"],
                         {"numerator": 1, "denominator": 1})
        for a, b in ((5, 0), (0, 5)):
            self.assertEqual(lift.paired_exact_test(a, b)["p_value"],
                             {"numerator": 1, "denominator": 16})
        self.assertEqual(lift.paired_exact_test(500, 0)["p_value"],
                         {"numerator": 1, "denominator": 2 ** 499})

    def test_missing_and_infrastructure_block_score(self):
        for status in ("BLOCKED", "TIMEOUT", "NOT_RUN"):
            with self.subTest(status=status):
                self.results["trials"][0]["result"] = status
                self.assertIsNone(self.report()["lift_pp"])
        self.results["trials"].pop()
        self.assertEqual(self.report()["outcomes"]["with"]["MISSING"], 1)
        self.assertIsNone(self.report()["lift_pp"])

    def test_contaminated_control(self):
        self.results["trials"][0]["activation"] = "OBSERVED"
        report = self.report()
        self.assertEqual(report["contaminated_control_pairs"], ["p1"])
        self.assertIsNone(report["lift_pp"])

    def test_unknown_control_blocks_lift(self):
        self.results["trials"][0]["activation"] = "NOT_VERIFIED"
        report = self.report()
        self.assertEqual(report["unverified_control_pairs"], ["p1"])
        self.assertIsNone(report["lift_pp"])

    def test_unobserved_intervention_is_not_use_proof(self):
        self.results["trials"][1]["result"] = "PASS"
        report = self.report()
        self.assertEqual(report["lift_pp"], {"numerator": 100, "denominator": 2})
        self.assertEqual(report["activation"]["with"]["NOT_VERIFIED"], 2)
        self.assertEqual(report["actual_execution"], "NOT_VERIFIED")

    def test_mismatched_context_fixture_and_rubric(self):
        for key in ("context_sha256", "fixture_sha256", "rubric_sha256"):
            with self.subTest(key=key):
                row = self.results["trials"][0]
                before = row[key]
                row[key] = "0" * 64
                with self.assertRaisesRegex(lift.LiftError, "LIFT_CONTEXT_MISMATCH"):
                    self.report()
                row[key] = before

    def test_reused_session(self):
        self.results["trials"][1]["session_id"] = self.results["trials"][0]["session_id"]
        with self.assertRaisesRegex(lift.LiftError, "LIFT_SESSION_REUSE"):
            self.report()

    def test_duplicate_trial(self):
        self.results["trials"][1] = deepcopy(self.results["trials"][0])
        with self.assertRaisesRegex(lift.LiftError, "LIFT_DUPLICATE_TRIAL"):
            self.report()

    def test_plan_changed(self):
        self.plan["pairs"][0]["first_arm"] = "without"
        with self.assertRaisesRegex(lift.LiftError, "LIFT_PLAN_MISMATCH"):
            self.report()

    def test_unknown_pair(self):
        self.results["trials"][0]["pair_id"] = "unplanned"
        with self.assertRaisesRegex(lift.LiftError, "LIFT_TRIAL"):
            self.report()

    def test_duplicate_plan_pair(self):
        self.plan["pairs"].append(deepcopy(self.plan["pairs"][0]))
        with self.assertRaisesRegex(lift.LiftError, "LIFT_PAIR"):
            self.report()

    def test_empty_plan(self):
        self.plan["pairs"] = []
        with self.assertRaisesRegex(lift.LiftError, "LIFT_PAIR_COUNT"):
            self.report()


if __name__ == "__main__":
    unittest.main()
