"""Verify the composition of profile restrictions and catalog-resolved components."""
import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from plan_profiled_components import plan
from plan_release_manager import CompositionError
from test_resolved_components import fixture


def example():
    components = fixture()
    components.pop("host_capabilities")
    profile = {"schema_version": 1, "host_capabilities": ["inspect", "write"],
               "selected": ["readonly"], "profiles": {
                   "readonly": {"allow": ["inspect"], "deny": ["write"],
                                "requires": ["inspect"], "conflicts_with": []}}}
    return {"schema_version": 1, "profile": profile, "components": components}


class ProfiledComponentTests(unittest.TestCase):
    def test_profile_ceiling_is_used_by_component_plan(self):
        result = plan(example())
        self.assertEqual(result["profile"]["effective_capabilities"], ["inspect"])
        self.assertEqual([x["id"] for x in result["component_plan"]["components"]],
                         ["audit", "report"])
        self.assertFalse(result["host_capabilities_verified"])
        self.assertFalse(result["authorization_granted"])
        self.assertEqual(result["execution"], "NOT_RUN")

    def test_denial_and_injected_ceiling_are_rejected(self):
        data = example()
        data["profile"]["profiles"]["readonly"]["deny"].append("inspect")
        with self.assertRaisesRegex(CompositionError, "CAPABILITY_DENIED"):
            plan(data)
        data = example()
        data["components"]["host_capabilities"] = ["inspect", "write"]
        with self.assertRaises(CompositionError):
            plan(data)

    def test_component_requirements_still_apply(self):
        data = example()
        data["components"]["contracts"]["audit"]["requires"] = ["write"]
        with self.assertRaisesRegex(CompositionError, "CAPABILITY_DENIED"):
            plan(data)
        data = example()
        data["components"]["resolution"]["skills"][0]["version"] = "0.0.2"
        with self.assertRaises(CompositionError):
            plan(data)

    def test_cli_rejects_duplicate_keys(self):
        run = subprocess.run([sys.executable, "-B", str(ROOT / "tools/plan_profiled_components.py")],
                             input='{"schema_version":1,"schema_version":1}', text=True,
                             capture_output=True, timeout=10)
        self.assertEqual(run.returncode, 2)
        self.assertEqual(json.loads(run.stdout)["reason"], "DUPLICATE_KEY")


if __name__ == "__main__":
    unittest.main()
