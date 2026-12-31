"""Replay two public TESSERA observations captured via the GitHub connector."""
import hashlib
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills" / "repository-workflow" / "scripts"))
from plan_tasks import PlanError
from task_snapshot import digest, scan

FIXTURE = ROOT / "tests" / "fixtures" / "tessera-20261231-observations.json"
SHA256 = "3223c7d6243c7338b0dad0a6740902605146fc8078833ca17d3f4070c62dc36b"
HEAD = "dc90b5a69119aec152512233624afdbea451f3ac"


class RepositoryObservationPilotTests(unittest.TestCase):
    def test_recorded_public_observations(self):
        raw = FIXTURE.read_bytes()
        self.assertEqual(hashlib.sha256(raw.replace(b"\r\n", b"\n")).hexdigest(), SHA256)
        data = json.loads(raw)
        self.assertEqual(data["transport"], "GITHUB_CONNECTOR_READ_ONLY")
        first, t1 = scan(data["first"])
        second, t2 = scan(data["second"])
        self.assertLessEqual(t1, t2)
        self.assertEqual(first, second)
        self.assertEqual(second["head"], HEAD)
        self.assertEqual(second["repository"], "TalonSQU/TESSERA")
        self.assertEqual(len(second["issues"]), 23)
        self.assertEqual(len(second["pulls"]), 0)
        self.assertEqual(digest(first), digest(second))

    def test_changed_head_is_rejected(self):
        data = json.loads(FIXTURE.read_bytes())["first"]
        data["head_after"] = "0" * 40
        with self.assertRaisesRegex(PlanError, "SNAPSHOT_HEAD_DRIFT"):
            scan(data)


if __name__ == "__main__":
    unittest.main()
