import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import producer_run as pr


class ProducerRunTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def test_unique_owned_runs_and_completion_never_overwrites(self):
        a = pr.create(self.root, "project", "build", disposable=True, now=100)
        b = pr.create(self.root, "project", "build", now=100)
        self.assertNotEqual(a["run_id"], b["run_id"])
        path = self.root / a["directory"]
        marker = json.loads((path / "owner.json").read_bytes())
        self.assertTrue(marker["disposable"])
        self.assertEqual((path / a["stdout"]).read_bytes(), b"")
        result = pr.complete(self.root, a["run_id"], "project", "build", now=101)
        self.assertEqual(result["status"], "COMPLETED_REPORTED")
        self.assertEqual(result["process_inactive"], "NOT_VERIFIED")
        old = (path / "completed.json").read_bytes()
        with self.assertRaises(FileExistsError):
            pr.complete(self.root, a["run_id"], "project", "build", now=102)
        self.assertEqual((path / "completed.json").read_bytes(), old)

    def test_wrong_owner_time_or_missing_log_refused(self):
        run = pr.create(self.root, "project", "build", now=100)
        for owner, producer, now in (("other", "build", 101), ("project", "other", 101),
                                     ("project", "build", 99)):
            with self.assertRaises(ValueError):
                pr.complete(self.root, run["run_id"], owner, producer, now=now)
        path = self.root / run["directory"]
        self.assertFalse((path / "completed.json").exists())
        (path / "stderr.log").unlink()
        with self.assertRaises(OSError):
            pr.complete(self.root, run["run_id"], "project", "build", now=101)
        self.assertFalse((path / "completed.json").exists())

    def test_invalid_marker_and_paths_refused(self):
        run = pr.create(self.root, "project", "build", now=100)
        path = self.root / run["directory"]
        (path / "owner.json").write_text('{"run_id":1,"run_id":2}', encoding="utf-8")
        with self.assertRaises(ValueError):
            pr.complete(self.root, run["run_id"], "project", "build", now=101)
        for value in ("../escape", "", "a" * 31):
            with self.assertRaises(ValueError):
                pr.complete(self.root, value, "project", "build", now=101)
        with self.assertRaises(ValueError):
            pr.create(self.root, "../owner", "build")

    def test_cli_and_no_cleanup(self):
        command = [sys.executable, "-B", str(SCRIPTS / "producer_run.py")]
        p = subprocess.run(command + ["create", "--root", str(self.root), "--owner", "project",
                                       "--producer", "build"], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0)
        run = json.loads(p.stdout)
        p = subprocess.run(command + ["complete", "--root", str(self.root), "--owner", "project",
                                       "--producer", "build", "--run-id", run["run_id"]],
                           capture_output=True, text=True)
        self.assertEqual(p.returncode, 0)
        self.assertTrue((self.root / run["directory"] / "stdout.log").exists())
        self.assertFalse(json.loads(p.stdout)["deletion_authorized"])


if __name__ == "__main__":
    unittest.main()
