import copy
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "tools"))
from plan_component_dependencies import CompositionError, resolve


def fixture():
    names = ("audit", "cleanup", "report", "unused")
    skills = [{"id": n, "path": "skills/" + n, "version": "0.0.1",
               "ref": f"refs/tags/{n}/v0.0.1"} for n in names]
    return {"schema_version": 1,
            "catalog": {"schema_version": 1, "repository": "TalonSQU/TESSERA", "skills": skills},
            "pins": {r["id"]: {"ref": r["ref"], "commit": "a" * 40} for r in skills},
            "contracts": {"audit": {"depends_on": {}, "requires": ["inspect"]},
                          "cleanup": {"depends_on": {"audit": "0.0.1"}, "requires": ["review"]},
                          "report": {"depends_on": {"audit": "0.0.1", "cleanup": "0.0.1"}, "requires": []},
                          "unused": {"depends_on": {}, "requires": ["write"]}},
            "roots": ["report"], "host_capabilities": ["inspect", "review"]}


class DependencyPlanTests(unittest.TestCase):
    def test_orders_shared_dependencies_and_excludes_unselected(self):
        data = fixture()
        original = copy.deepcopy(data)
        plan = resolve(data)
        self.assertEqual([x["id"] for x in plan["components"]], ["audit", "cleanup", "report"])
        self.assertEqual(data, original)
        self.assertFalse(plan["authorization_granted"])
        self.assertEqual(plan["source_authenticity"], "NOT_VERIFIED")
        self.assertEqual(plan["execution"], "NOT_RUN")

    def test_order_is_independent_of_mapping_order(self):
        a = fixture()
        b = copy.deepcopy(a)
        b["contracts"] = dict(reversed(list(b["contracts"].items())))
        b["contracts"]["report"]["depends_on"] = {"cleanup": "0.0.1", "audit": "0.0.1"}
        self.assertEqual(resolve(a), resolve(b))

    def test_rejects_cycles_missing_and_conflicting_versions(self):
        for deps in ({"report": "0.0.1"}, {"missing": "0.0.1"}, {"cleanup": "9.0.0"}):
            data = fixture()
            data["contracts"]["audit"]["depends_on"] = deps
            with self.subTest(deps=deps), self.assertRaises(CompositionError):
                resolve(data)

    def test_denies_missing_capability_and_unverified_pin_shape(self):
        for mutate in (lambda d: d["host_capabilities"].remove("inspect"),
                       lambda d: d["pins"]["audit"].update(commit="main"),
                       lambda d: d["pins"]["audit"].update(ref="refs/heads/main"),
                       lambda d: d["roots"].append("report"),
                       lambda d: d["contracts"]["audit"].update(extra=True)):
            data = fixture()
            mutate(data)
            with self.assertRaises(CompositionError):
                resolve(data)


    def test_cli_rejects_duplicate_keys_and_invalid_documents(self):
        import subprocess
        script = pathlib.Path(__file__).resolve().parents[1] / "tools" / "plan_component_dependencies.py"
        for raw in ('{"schema_version":1,"schema_version":1}', '[]', 'not-json'):
            result = subprocess.run([sys.executable, "-B", str(script)], input=raw,
                                    text=True, capture_output=True)
            self.assertEqual(result.returncode, 2)
            self.assertEqual(__import__("json").loads(result.stdout)["status"], "BLOCKED")

    def test_unreachable_cycle_is_rejected_and_capabilities_are_not_granted(self):
        data = fixture()
        data["contracts"]["unused"]["depends_on"] = {"unused": "0.0.1"}
        with self.assertRaisesRegex(CompositionError, "DEPENDENCY_CYCLE"):
            resolve(data)
        data = fixture()
        data["roots"] = ["unused"]
        with self.assertRaisesRegex(CompositionError, "CAPABILITY_DENIED"):
            resolve(data)
