import copy
import json
import pathlib
import subprocess
import sys
import unittest

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "tools" / "plan_release_manager.py"
sys.path.insert(0, str(SCRIPT.parent))
import plan_release_manager as p


def fixture():
    skills, pins, steps = [], {}, []
    previous = []
    for index, (step, skill, capability) in enumerate(p.STEPS, 1):
        version = f"0.0.{index}"
        ref = f"refs/tags/{skill}/v{version}"
        skills.append({"id": skill, "path": f"skills/{skill}", "version": version, "ref": ref})
        pins[skill] = {"ref": ref, "commit": str(index) * 40}
        steps.append({"id": step, "skill": skill, "version": version,
                      "depends_on": previous, "capabilities": [capability]})
        previous = [step]
    return {"schema_version": 1, "profile": "release-manager-readonly",
            "catalog": {"schema_version": 1, "repository": "TalonSQU/TESSERA", "skills": skills},
            "pins": pins, "steps": steps, "host_capabilities": [s[2] for s in p.STEPS]}


class CompositionTests(unittest.TestCase):
    def test_exact_plan_and_no_authority(self):
        data = fixture()
        original = copy.deepcopy(data)
        result = p.make_plan(data)
        self.assertEqual(data, original)
        self.assertEqual(result["status"], "PLAN_PREPARED")
        self.assertEqual([x["id"] for x in result["steps"]], ["inventory", "plan", "review", "report"])
        self.assertEqual(result["execution"], "NOT_RUN")
        self.assertFalse(result["authorization_granted"])
        self.assertFalse(result["host_capabilities_verified"])
        self.assertEqual(result["source_authenticity"], "NOT_VERIFIED")

    def test_missing_or_mismatched_pin(self):
        for mutation in ("missing", "ref", "commit", "zero", "version"):
            data = fixture()
            skill = "project-audit"
            if mutation == "missing":
                del data["pins"][skill]
            elif mutation == "ref":
                data["pins"][skill]["ref"] = "refs/tags/project-audit/v9.9.9"
            elif mutation == "commit":
                data["pins"][skill]["commit"] = "main"
            elif mutation == "zero":
                data["pins"][skill]["commit"] = "0" * 40
            else:
                data["steps"][0]["version"] = "9.9.9"
            with self.subTest(mutation=mutation), self.assertRaises(p.CompositionError):
                p.make_plan(data)

    def test_missing_duplicate_and_cycle_steps(self):
        for mutation in ("missing", "duplicate", "cycle", "unknown", "reordered"):
            data = fixture()
            rows = data["steps"]
            if mutation == "missing":
                rows.pop()
            elif mutation == "duplicate":
                rows[1] = rows[0]
            elif mutation == "cycle":
                rows[0]["depends_on"] = ["report"]
            elif mutation == "unknown":
                rows[1]["depends_on"] = ["unknown"]
            else:
                rows[0], rows[1] = rows[1], rows[0]
            with self.subTest(mutation=mutation), self.assertRaises(p.CompositionError):
                p.make_plan(data)

    def test_host_missing_and_write_denied(self):
        for mutation in ("missing", "write", "publish", "duplicate", "step_write"):
            data = fixture()
            if mutation == "missing":
                data["host_capabilities"].remove("review")
            elif mutation == "duplicate":
                data["host_capabilities"][0] = "plan"
            elif mutation == "step_write":
                data["steps"][2]["capabilities"] = ["write"]
            else:
                data["host_capabilities"][0] = mutation
            with self.subTest(mutation=mutation), self.assertRaises(p.CompositionError):
                p.make_plan(data)

    def test_catalog_scope_and_duplicate(self):
        for mutation in ("repository", "path", "duplicate", "unknown_skill"):
            data = fixture()
            catalog = data["catalog"]
            if mutation == "repository":
                catalog["repository"] = "other/repository"
            elif mutation == "path":
                catalog["skills"][0]["path"] = "../project-audit"
            elif mutation == "duplicate":
                catalog["skills"].append(catalog["skills"][0])
            else:
                data["steps"][0]["skill"] = "unknown"
            with self.subTest(mutation=mutation), self.assertRaises(p.CompositionError):
                p.make_plan(data)

    def test_other_profile_and_command_denied(self):
        for extra in ({"profile": "release-manager-publish"}, {"command": "ignored"}):
            with self.subTest(extra=extra), self.assertRaises(p.CompositionError):
                p.make_plan({**fixture(), **extra})

    def test_cli_fails_closed(self):
        def run(raw):
            return subprocess.run([sys.executable, "-B", str(SCRIPT)], input=raw,
                                  capture_output=True, check=False)
        good = run(json.dumps(fixture()).encode())
        self.assertEqual(good.returncode, 0)
        self.assertEqual(json.loads(good.stdout)["status"], "PLAN_PREPARED")
        for raw in (b'{"schema_version":1,"schema_version":1}', b"PRIVATE_INPUT",
                    b"\xff", b" " * (p.MAX_BYTES + 1)):
            with self.subTest(raw_length=len(raw)):
                result = run(raw)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stderr, b"")
                self.assertNotIn(b"PRIVATE_INPUT", result.stdout)
                self.assertEqual(json.loads(result.stdout)["status"], "BLOCKED")
                self.assertFalse(json.loads(result.stdout)["authorization_granted"])


if __name__ == "__main__":
    unittest.main()
