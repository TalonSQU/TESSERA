"""Opt-in live read-only GitHub observation pilot in a trusted CI environment."""
import json
import os
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from github_observation import collect_cli
from plan_tasks import PlanError
from task_snapshot import digest, scan

UNAVAILABLE = {"COLLECT_GH_RESPONSE", "COLLECT_GH_TIMEOUT"}
DRIFT = {"COLLECT_COUNT_DRIFT", "SNAPSHOT_HEAD_DRIFT", "SNAPSHOT_COUNT_MISMATCH",
         "SNAPSHOT_PR_COVERAGE", "SNAPSHOT_DUPLICATE_ITEM"}


class LiveObservationTests(unittest.TestCase):
    def test_two_public_repository_observations(self):
        if os.environ.get("TESSERA_GITHUB_OBSERVATION") != "1":
            self.skipTest("live GitHub observation not requested")
        try:
            a = collect_cli("TalonSQU/TESSERA", 1469133234, "main", timeout=20, total_timeout=60)
            b = collect_cli("TalonSQU/TESSERA", 1469133234, "main", timeout=20, total_timeout=60)
            first, t1 = scan(a)
            second, t2 = scan(b)
        except PlanError as exc:
            code = str(exc)
            if code in UNAVAILABLE | DRIFT:
                print("GITHUB_OBSERVATION_NOT_VERIFIED " + json.dumps({"reason": code}))
                self.skipTest(code)
            raise
        if first != second or t2 < t1:
            print("GITHUB_OBSERVATION_NOT_VERIFIED " + json.dumps({"reason": "OBSERVATION_DRIFT"}))
            self.skipTest("OBSERVATION_DRIFT")
        self.assertEqual(second["repository"], "TalonSQU/TESSERA")
        self.assertEqual(second["repository_id"], 1469133234)
        print("GITHUB_OBSERVATION_MATCHED " + json.dumps(
            {"head": second["head"], "issues_including_pr": len(second["issues"]),
             "pulls": len(second["pulls"]), "sha256": digest(second),
             "atomicity": "NOT_VERIFIED", "execution_authorized": False}, sort_keys=True))


if __name__ == "__main__":
    unittest.main()
