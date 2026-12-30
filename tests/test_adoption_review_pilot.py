"""Synthetic end-to-end contract for adoption binding and Evidence Core."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
PLAN = ROOT / "skills/capability-discovery/scripts/adoption_plan.py"
BIND = ROOT / "skills/capability-discovery/scripts/adoption_binding.py"
CORE = ROOT / "skills/project-audit/scripts/evidence_core.py"


class AdoptionReviewPilot(unittest.TestCase):
    def call(self, script, *args, input_text=None, expected=0):
        run = subprocess.run([sys.executable, "-B", str(script), *map(str, args)],
                             input=input_text, capture_output=True, text=True,
                             timeout=30, check=False)
        self.assertEqual(run.returncode, expected, run.stderr or run.stdout)
        return json.loads(run.stdout) if run.stdout else None

    def test_bound_register_preserves_conflicting_and_stale_checks(self):
        request = {"schema_version": 1, "stage": "INTEGRATION",
                   "as_of": "2026-12-17T12:00:00Z", "baseline_sha256": "a" * 64,
                   "candidate_sha256": "b" * 64, "context_sha256": "c" * 64}
        plan = self.call(PLAN, input_text=json.dumps(request))
        register = json.loads(json.dumps(plan["register"]))
        snapshot = register["snapshot"]
        scope = register["criteria"][0]["scope"]
        for name, result, fingerprint in (("positive", "PASS", snapshot["fingerprint"]),
                                           ("negative", "FAIL", snapshot["fingerprint"]),
                                           ("old", "PASS", "d" * 64)):
            register["evidence"].append({"id": name, "snapshot_id": snapshot["id"],
                "fingerprint": fingerprint, "scope": scope, "kind": "CHECK",
                "result": result, "source": "synthetic fixture",
                "observed_at": "2026-12-17T11:00:00Z", "limitations": ["synthetic only"]})
        register["criteria"][0]["evidence_ids"] = ["positive", "negative", "old"]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            plan_path, register_path = root / "plan.json", root / "register.json"
            plan_path.write_text(json.dumps(plan), encoding="utf-8")
            register_path.write_text(json.dumps(register), encoding="utf-8")
            bound = self.call(BIND, "--plan", plan_path, "--register", register_path)
            report = self.call(CORE, "--register", register_path)
            self.assertEqual(bound["register_sha256"], report["register_sha256"])
            self.assertFalse(bound["authorization_granted"])
            first = next(row for row in report["criteria"] if row["scope"] == scope)
            self.assertEqual(first["state"], "CONFLICTING")
            self.assertEqual(first["stale"], ["old"])
            self.assertEqual(report["implementation_status"], "NOT_VERIFIED")
            report_path = root / "report.json"
            report_path.write_text(json.dumps(report), encoding="utf-8")
            review = self.call(ROOT / "skills/capability-discovery/scripts/adoption_review.py",
                               "--plan", plan_path, "--register", register_path,
                               "--report", report_path, expected=2)
            self.assertEqual(review["status"], "REVIEW_REQUIRED")
            self.assertIn(scope, review["unresolved_criteria"])
            register["criteria"][0]["evidence_ids"].remove("negative")
            register_path.write_text(json.dumps(register), encoding="utf-8")
            rejected = self.call(BIND, "--plan", plan_path, "--register", register_path, expected=2)
            self.assertEqual(rejected["status"], "BLOCKED")


if __name__ == "__main__":
    unittest.main()
