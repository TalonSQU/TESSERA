"""Run one fixed synthetic bootstrap vertical inside a temporary CI directory."""
import base64
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / "skills" / "project-bootstrap" / "scripts"
sys.path.insert(0, str(SCRIPTS))
import create_plan as planner

# This test executes only this repository-owned fixed program.
PROGRAM = b"import json\nprint(json.dumps({'result': sum((2, 3))}, sort_keys=True))\n"


def fixture():
    return {"schema_version": 1, "mode": "NEW", "snapshot_complete": True,
            "existing": [], "create": ["app/main.py"],
            "artifacts": {"app/main.py": base64.b64encode(PROGRAM).decode("ascii")}}


class BootstrapVerticalTests(unittest.TestCase):
    def test_fixed_artifact_runs_in_an_isolated_temporary_root(self):
        document = fixture()
        plan = planner.check(document)
        self.assertEqual(plan["status"], "NO_COLLISION_IN_SUPPLIED_SNAPSHOT")
        with tempfile.TemporaryDirectory(prefix="tessera-bootstrap-test-") as directory:
            root = Path(directory)
            self.assertEqual(list(root.iterdir()), [])
            target = root / "app" / "main.py"
            target.parent.mkdir()
            target.write_bytes(base64.b64decode(document["artifacts"]["app/main.py"], validate=True))
            self.assertEqual(hashlib.sha256(target.read_bytes()).digest(),
                             hashlib.sha256(PROGRAM).digest())
            run = subprocess.run([sys.executable, "-I", "-B", str(target)], cwd=root,
                                 capture_output=True, text=True, timeout=15, check=False)
            self.assertEqual(run.returncode, 0)
            self.assertEqual(json.loads(run.stdout), {"result": 5})
            self.assertEqual(run.stderr, "")
            # An observed existing target must not be approved for create again.
            changed = {**document, "mode": "EXTENSION",
                       "existing": [{"path": "app", "kind": "dir"},
                                    {"path": "app/main.py", "kind": "file"}]}
            with self.assertRaisesRegex(planner.PlanError, "TARGET_EXISTS"):
                planner.check(changed)
        self.assertFalse(root.exists())

    def test_changed_artifact_invalidates_pinned_plan(self):
        document = fixture()
        digest = planner.check(document)["plan_sha256"]
        document["artifacts"]["app/main.py"] = base64.b64encode(PROGRAM + b"# changed\n").decode("ascii")
        script = SCRIPTS / "create_plan.py"
        run = subprocess.run([sys.executable, "-I", "-B", str(script), "--expect-plan-sha256", digest],
                             input=json.dumps(document), capture_output=True, text=True, timeout=15,
                             check=False)
        self.assertEqual(run.returncode, 2)
        self.assertEqual(json.loads(run.stdout)["reason"], "PLAN_CHANGED")


if __name__ == "__main__":
    unittest.main()
