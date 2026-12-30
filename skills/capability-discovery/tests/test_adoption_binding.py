import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import adoption_plan
import adoption_binding as binding


def fixture(stage="EXPERIMENT"):
    return adoption_plan.make_plan({"schema_version": 1, "stage": stage,
        "as_of": "2026-12-17T12:00:00Z", "baseline_sha256": "a" * 64,
        "candidate_sha256": "b" * 64, "context_sha256": "c" * 64})


class BindingTests(unittest.TestCase):
    def test_both_stages_and_no_authorization(self):
        for stage in ("EXPERIMENT", "INTEGRATION"):
            plan = fixture(stage)
            result = binding.bind(plan, plan["register"])
            self.assertEqual(result["status"], "BINDING_VALIDATED")
            self.assertFalse(result["authorization_granted"])
            self.assertEqual(result["evidence_review"], "REQUIRED")

    def test_changed_plan_and_snapshot_refused(self):
        plan = fixture()
        changed = copy.deepcopy(plan)
        changed["subject"]["candidate_sha256"] = "d" * 64
        with self.assertRaisesRegex(adoption_plan.PlanError, "PLAN_CHANGED"):
            binding.bind(changed, plan["register"])
        register = copy.deepcopy(plan["register"])
        register["snapshot"]["fingerprint"] = "d" * 64
        with self.assertRaisesRegex(adoption_plan.PlanError, "SNAPSHOT_MISMATCH"):
            binding.bind(plan, register)

    def test_missing_duplicate_and_changed_scopes_refused(self):
        plan = fixture()
        for change in ("missing", "duplicate", "scope"):
            register = copy.deepcopy(plan["register"])
            if change == "missing":
                register["criteria"].pop()
            elif change == "duplicate":
                register["criteria"][-1] = register["criteria"][0]
            else:
                register["criteria"][0]["scope"] = "other"
            with self.subTest(change=change), self.assertRaises(adoption_plan.PlanError):
                binding.bind(plan, register)

    def test_unreferenced_or_duplicate_evidence_refused(self):
        plan = fixture()
        register = copy.deepcopy(plan["register"])
        register["evidence"] = [{"id": "failure"}]
        with self.assertRaisesRegex(adoption_plan.PlanError, "EVIDENCE_SCOPE_MISMATCH"):
            binding.bind(plan, register)
        register["criteria"][0]["evidence_ids"] = ["failure"]
        register["evidence"][0]["scope"] = register["criteria"][0]["scope"]
        self.assertEqual(binding.bind(plan, register)["status"], "BINDING_VALIDATED")
        register["evidence"].append({"id": "failure"})
        with self.assertRaisesRegex(adoption_plan.PlanError, "EVIDENCE_INVALID"):
            binding.bind(plan, register)

    def test_cli_rejects_duplicate_keys_and_large_input(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "plan.json").write_text('{"x":1,"x":2}', encoding="utf-8")
            (root / "register.json").write_text("{}", encoding="utf-8")
            command = [sys.executable, "-B", str(SCRIPTS / "adoption_binding.py"),
                       "--plan", str(root / "plan.json"), "--register", str(root / "register.json")]
            for content in ('{"x":1,"x":2}', " " * (binding.MAX_BYTES + 1)):
                (root / "plan.json").write_text(content, encoding="utf-8")
                run = subprocess.run(command, capture_output=True, text=True, timeout=15)
                self.assertEqual(run.returncode, 2)
                self.assertEqual(json.loads(run.stdout)["status"], "BLOCKED")


if __name__ == "__main__":
    unittest.main()
