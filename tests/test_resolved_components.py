"""Verify the offline binding of a supplied catalog resolution."""
import copy
import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from plan_release_manager import CompositionError
from plan_resolved_components import bind


def fixture():
    rows = [{"id": name, "path": "skills/" + name, "version": "0.0.1",
             "ref": "refs/tags/" + name + "/v0.0.1"} for name in ("audit", "report")]
    catalog = {"schema_version": 1, "repository": "TalonSQU/TESSERA", "skills": rows}
    resolution = {"status": "RESOLVED", "repository": catalog["repository"],
                  "catalog_ref": "refs/tags/v0.1.0", "catalog_tag_object": "a" * 40,
                  "catalog_commit": "b" * 40,
                  "skills": [{**r, "tag_object": "c" * 40, "commit": "d" * 40, "tree": "e" * 40}
                             for r in rows],
                  "operation": "update", "selection": "ALL", "catalog_skill_count": 2,
                  "selected_count": 2, "unselected_count": 0, "install_authorized": False,
                  "local_state": "NOT_VERIFIED", "publication": "NOT_VERIFIED",
                  "snapshot_atomic": False, "api_calls": 5}
    return {"schema_version": 1, "catalog": catalog, "resolution": resolution,
            "contracts": {"audit": {"depends_on": {}, "requires": ["inspect"]},
                          "report": {"depends_on": {"audit": "0.0.1"}, "requires": []}},
            "roots": ["report"], "host_capabilities": ["inspect"]}


class ResolvedComponentsTests(unittest.TestCase):
    def test_binds_supplied_pins_without_authority(self):
        data = fixture()
        before = copy.deepcopy(data)
        result = bind(data)
        self.assertEqual(data, before)
        self.assertEqual([x["id"] for x in result["components"]], ["audit", "report"])
        self.assertEqual(result["components"][0]["commit"], "d" * 40)
        self.assertEqual(result["resolution_authenticity"], "NOT_VERIFIED")
        self.assertFalse(result["authorization_granted"])

    def test_rejects_mismatched_or_incomplete_resolution(self):
        for mutate in (lambda d: d["resolution"]["skills"][0].update(version="0.0.2"),
                       lambda d: d["resolution"]["skills"][0].update(tree="main"),
                       lambda d: d["resolution"]["skills"].append(d["resolution"]["skills"][0]),
                       lambda d: d["resolution"].update(repository="other/repo"),
                       lambda d: d["resolution"].update(install_authorized=True),
                       lambda d: d["contracts"].pop("audit"),
                       lambda d: d["host_capabilities"].clear()):
            data = fixture()
            mutate(data)
            with self.assertRaises(CompositionError):
                bind(data)

    def test_cli_rejects_duplicate_keys(self):
        run = subprocess.run([sys.executable, "-B", str(ROOT / "tools" / "plan_resolved_components.py")],
                             input='{"schema_version":1,"schema_version":1}', text=True,
                             capture_output=True, timeout=10)
        self.assertEqual(run.returncode, 2)
        self.assertEqual(json.loads(run.stdout)["reason"], "DUPLICATE_KEY")


if __name__ == "__main__":
    unittest.main()
