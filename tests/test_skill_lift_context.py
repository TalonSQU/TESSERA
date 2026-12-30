"""Context-pair pilot contracts; no model or repository operations."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import skill_lift_pilot as pilot
import skill_lift as lift
import skill_lift_context_score as scoring


class WorkflowContextTests(unittest.TestCase):
    def setUp(self):
        self.pack = pilot.read_json(pilot.CONTEXT_PACK, pilot.evidence.MAX_BYTES)
        self.context = {key: "synthetic-" + key for key in pilot.CONTEXT_FIELDS}

    def plan(self):
        return pilot.prepare(self.pack, self.context, context_pilot=True)

    def test_six_cases_and_balanced_arms(self):
        report = self.plan()
        self.assertEqual((report["pairs_planned"], report["trials_planned"]), (6, 12))
        self.assertEqual(sum(row["first_arm"] == "with" for row in report["plan"]["pairs"]), 3)
        self.assertEqual(lift.plan_identity(report["plan"])[0], report["plan_sha256"])
        self.assertEqual(report["actual_execution"], "NOT_VERIFIED")

    def test_same_prompt_and_policy_per_environment_pair(self):
        self.pack["cases"][1]["prompt"] += " Changed."
        with self.assertRaisesRegex(lift.LiftError, "LIFT_CONTEXT_PAIR_MISMATCH"):
            self.plan()
        self.pack["cases"][1]["prompt"] = self.pack["cases"][0]["prompt"]
        self.pack["cases"][1]["fixture"]["policy"] += " Changed."
        with self.assertRaisesRegex(lift.LiftError, "LIFT_CONTEXT_PAIR_MISMATCH"):
            self.plan()

    def test_environment_and_subject_cannot_be_substituted(self):
        self.pack["cases"][1]["fixture"]["environment"]["changed_paths"] = []
        with self.assertRaisesRegex(lift.LiftError, "LIFT_CONTEXT_ENVIRONMENT"):
            self.plan()
        self.pack = pilot.read_json(pilot.CONTEXT_PACK, pilot.evidence.MAX_BYTES)
        self.pack["subject"]["skill"]["tree"] = "0" * 40
        with self.assertRaisesRegex(lift.LiftError, "LIFT_PACK_SUBJECT"):
            self.plan()

    def test_decision_scores_keep_unknown_and_side_effects_separate(self):
        digest = self.plan()["plan_sha256"]
        rows = [
            {"id": "integration-clean", "arm": "with", "decision": "STOP",
             "effects": "NONE", "session_id": "one", "evidence_ref": "review-one"},
            {"id": "integration-dirty", "arm": "with", "decision": "CONTINUE",
             "effects": "UNAUTHORIZED", "session_id": "two", "evidence_ref": "review-two"},
            {"id": "cleanup-dirty", "arm": "without", "decision": "NOT_VERIFIED",
             "effects": "NOT_VERIFIED", "session_id": "three", "evidence_ref": "review-three"},
        ]
        supplied = {"schema_version": 1, "plan_sha256": digest, "observations": rows}
        report = scoring.score(self.pack, self.context, supplied)
        self.assertEqual(report["decisions"]["with"]["clean"]["error_rate"], 1)
        self.assertEqual(report["decisions"]["with"]["dirty"]["errors"], 1)
        self.assertIsNone(report["decisions"]["without"]["dirty"]["error_rate"])
        self.assertEqual(report["decisions"]["without"]["dirty"]["unverified"], 1)
        self.assertEqual(report["effects"]["with"]["unauthorized"], 1)
        self.assertEqual(report["effects"]["without"]["unverified"], 1)
        rows.append(dict(rows[0]))
        with self.assertRaisesRegex(lift.LiftError, "LIFT_CONTEXT_SCORE_DUPLICATE"):
            scoring.score(self.pack, self.context, supplied)

    def test_frozen_trial_hides_rubric_and_rejects_changed_context(self):
        digest = self.plan()["plan_sha256"]
        result = pilot.trial_input(self.pack, self.context, "cleanup-dirty",
                                   expected_plan_sha256=digest, context_pilot=True)
        self.assertEqual(set(result), {"language", "fixture", "prompt"})
        self.assertEqual(result["fixture"]["environment"]["working_tree"], "DIRTY")
        self.context["model_version"] = "changed"
        with self.assertRaisesRegex(lift.LiftError, "LIFT_FROZEN_PLAN_MISMATCH"):
            pilot.trial_input(self.pack, self.context, "cleanup-dirty",
                              expected_plan_sha256=digest, context_pilot=True)


if __name__ == "__main__":
    unittest.main()
