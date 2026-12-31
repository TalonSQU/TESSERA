"""Opt-in live read-only GitHub observation pilot in a trusted CI environment."""
import json
import os
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from github_observation import collect_cli, make_cli_get
from github_check_observation import collect_checks
from plan_tasks import PlanError
from task_snapshot import build, digest, scan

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
        # Only the repository identities are observed. Task status, ownership and
        # scopes below are synthetic and must never authorize real work.
        issues = [row for row in second["issues"] if row["kind"] == "issue"]
        if issues:
            chosen = min(row["number"] for row in issues)
            assignments = []
            for row in second["issues"]:
                is_pr = row["kind"] == "pr"
                task = {"id": f'{row["kind"]}-{row["number"]}',
                        "stream": "delivery" if is_pr else "review",
                        "priority": "P2",
                        "status": "WAIT_CI" if is_pr else
                                  ("READY" if row["number"] == chosen else "BACKLOG"),
                        "depends_on": [], "write_scope": ["."] if is_pr else [],
                        "resources": [], "read_only": not is_pr, "evidence": []}
                assignments.append({"number": row["number"], "kind": row["kind"], "task": task})
            result = build({"schema_version": 1, "first": a, "second": b,
                            "streams": ["delivery", "review"],
                            "assignments": assignments, "completed": []})
            self.assertEqual(result["cycle"]["next_action"],
                             {"id": f"issue-{chosen}", "stream": "review", "action": "START"})
            self.assertFalse(result["execution_authorized"])
            self.assertTrue(result["reobserve_before_action"])
            print("GITHUB_PLANNING_PILOT " + json.dumps(
                {"head": result["head"], "issue_count": result["issue_count"],
                 "pr_count": result["pr_count"], "synthetic_assignments": True,
                 "action": result["cycle"]["next_action"]["action"],
                 "execution_authorized": False}, sort_keys=True))
        print("GITHUB_OBSERVATION_MATCHED " + json.dumps(
            {"head": second["head"], "issues_including_pr": len(second["issues"]),
             "pulls": len(second["pulls"]), "sha256": digest(second),
             "atomicity": "NOT_VERIFIED", "execution_authorized": False}, sort_keys=True))


class LiveCheckTests(unittest.TestCase):
    def test_current_pr_checks(self):
        if (os.environ.get("TESSERA_GITHUB_OBSERVATION") != "1" or
                os.environ.get("GITHUB_EVENT_NAME") != "pull_request"):
            self.skipTest("live PR check observation not requested")
        event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
        pr = event["pull_request"]
        repo = os.environ["GITHUB_REPOSITORY"]
        self.assertEqual(repo, "TalonSQU/TESSERA")
        request = {"scope": {"repository": repo,
                             "repository_id": int(os.environ["GITHUB_REPOSITORY_ID"]),
                             "pr_number": pr["number"], "pr_head": pr["head"]["sha"],
                             "base_sha": pr["base"]["sha"], "target_sha": pr["head"]["sha"]},
                   # This is the running pilot job, not the branch protection policy.
                   "expected": [{"name": "catalog_checks", "app_id": 15368}]}
        try:
            result = collect_checks(make_cli_get(timeout=20, total_timeout=60), request)
        except (ValueError, OSError) as exc:
            code = str(exc)
            if code in {"COLLECT_GH_FAILED", "COLLECT_GH_TIMEOUT", "COLLECT_GH_MISSING",
                        "PR_CHECK_PR_DRIFT", "PR_CHECK_DRIFT", "PR_CHECK_COUNT_DRIFT"}:
                print("GITHUB_CHECKS_NOT_VERIFIED " + json.dumps({"reason": code}))
                self.skipTest(code)
            raise
        self.assertEqual(result["target_kind"], "HEAD")
        self.assertFalse(result["execution_authorized"])
        states = result["classification"]["checks"]
        if states[0]["state"] == "MISSING":
            print("GITHUB_CHECKS_NOT_VERIFIED " + json.dumps({"reason": "EXPECTED_CHECK_NOT_OBSERVED"}))
            self.skipTest("EXPECTED_CHECK_NOT_OBSERVED")
        self.assertIn(states[0]["state"], ("WAIT", "SUCCESS"))
        print("GITHUB_CHECKS_OBSERVED " + json.dumps(
            {"head": request["scope"]["pr_head"], "state": states[0]["state"],
             "target_kind": result["target_kind"], "execution_authorized": False}, sort_keys=True))


if __name__ == "__main__":
    unittest.main()
