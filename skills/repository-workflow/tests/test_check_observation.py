"""Tests for supplied check-run classification. Includes a recorded public PR projection."""
import json
from copy import deepcopy
from pathlib import Path
import subprocess
import sys
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "check_observation.py"
sys.path.insert(0, str(SCRIPT.parent))
from check_observation import classify


def fixture():
    sha = "a" * 40
    return {"scope": {"repository_id": 123, "pr_head": "b" * 40, "target_sha": sha},
            "expected": [{"name": "validate", "app_id": 7}],
            "observation": {"repository_id": 123, "target_sha": sha, "total_count": 1,
                            "runs": [{"id": 1, "name": "validate", "app_id": 7,
                                      "head_sha": sha, "status": "completed", "conclusion": "success"}]}}


class CheckObservationTests(unittest.TestCase):
    def test_observed_pr_checks_replay(self):
        path = Path(__file__).parent / "fixtures" / "pr405_checks.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(data["scope"]["pr_head"], "f0bfecabe45f96a96ff08641c1924ca72dcb0f0a")
        result = classify(data)
        self.assertEqual(result["decision"], "WAIT_CI")
        self.assertEqual({row["state"] for row in result["checks"]}, {"WAIT", "SUCCESS"})
        self.assertFalse(result["execution_authorized"])

    def test_success_is_advisory_only(self):
        result = classify(fixture())
        self.assertEqual(result["decision"], "SUCCESS_RECORDED")
        self.assertFalse(result["execution_authorized"])
        self.assertEqual(result["required_policy"], "NOT_VERIFIED")
        self.assertEqual(result["commit_statuses"], "NOT_CHECKED")
        self.assertEqual(result["target_relation"], "NOT_VERIFIED")

    def test_pending_and_failure(self):
        for status in ("queued", "in_progress", "requested", "waiting", "pending"):
            data = fixture()
            data["observation"]["runs"][0].update(status=status, conclusion=None)
            self.assertEqual(classify(data)["decision"], "WAIT_CI")
        for conclusion in ("failure", "cancelled", "neutral", "skipped", "timed_out",
                           "action_required", "stale", "startup_failure"):
            data = fixture()
            data["observation"]["runs"][0]["conclusion"] = conclusion
            self.assertEqual(classify(data)["decision"], "REVIEW_CI")

    def test_wrong_app_missing_and_duplicate(self):
        data = fixture()
        data["observation"]["runs"][0]["app_id"] = 8
        self.assertEqual(classify(data)["decision"], "REOBSERVE")
        data = fixture()
        extra = deepcopy(data["observation"]["runs"][0])
        extra["id"] = 2
        data["observation"]["runs"].append(extra)
        data["observation"]["total_count"] = 2
        self.assertEqual(classify(data)["checks"][0]["state"], "AMBIGUOUS")

    def test_scope_and_coverage(self):
        for change in (lambda d: d["observation"].update(repository_id=456),
                       lambda d: d["observation"].update(target_sha="c" * 40),
                       lambda d: d["observation"]["runs"][0].update(head_sha="c" * 40),
                       lambda d: d["observation"].update(total_count=2),
                       lambda d: d["scope"].update(repository_id=True),
                       lambda d: d["scope"].update(pr_head="abc"),
                       lambda d: d["expected"].append(d["expected"][0]),
                       lambda d: d["observation"]["runs"][0].update(status="queued"),
                       lambda d: d["observation"]["runs"][0].update(conclusion=None)):
            data = fixture()
            change(data)
            with self.assertRaises(ValueError):
                classify(data)

    def test_duplicate_run_id(self):
        data = fixture()
        data["observation"]["runs"].append(deepcopy(data["observation"]["runs"][0]))
        data["observation"]["total_count"] = 2
        with self.assertRaises(ValueError):
            classify(data)

    def test_cli_rejects_duplicate_keys_and_large_input(self):
        for raw in (b'{"scope":1,"scope":2}', b"x" * (2 * 1024 * 1024 + 1)):
            proc = subprocess.run([sys.executable, "-B", str(SCRIPT)], input=raw,
                                  capture_output=True, timeout=10)
            self.assertEqual(proc.returncode, 2)
            self.assertIn(b'"BLOCKED"', proc.stdout)


if __name__ == "__main__":
    unittest.main()
