"""Test advisory binding of check observations to the existing task snapshot."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from task_check_binding import plan
from test_task_snapshot import packet


def example():
    return {"schema_version": 1, "snapshot": packet(), "checks": [{
        "pr_number": 2, "base_sha": "a" * 40,
        "data": {"scope": {"repository_id": 9, "pr_head": "b" * 40, "target_sha": "b" * 40},
                 "expected": [{"name": "validate", "app_id": 7}],
                 "observation": {"repository_id": 9, "target_sha": "b" * 40, "total_count": 1,
                                 "runs": [{"id": 1, "name": "validate", "app_id": 7,
                                           "head_sha": "b" * 40, "status": "in_progress",
                                           "conclusion": None}]}}}]}


def pr_status(result):
    return next(t["status"] for t in result["snapshot_plan"]["snapshot"]["tasks"] if t["id"] == "pr-2")


def example_v2():
    data = example()
    data["schema_version"] = 2
    data["status_checks"] = [{"pr_number": 2, "base_sha": "a" * 40,
                              "data": {"scope": {"repository_id": 9, "target_sha": "b" * 40},
                                       "expected": ["external"],
                                       "observation": {"repository_id": 9, "target_sha": "b" * 40,
                                                       "total_count": 1, "statuses": [
                                                           {"id": 1, "context": "external",
                                                            "state": "success"}]}}}]
    return data


class TaskCheckBindingTests(unittest.TestCase):
    def test_wait_and_independent_work(self):
        data = example()
        before = deepcopy(data)
        result = plan(data)
        self.assertEqual(data, before)
        self.assertEqual(pr_status(result), "WAIT_CI")
        self.assertEqual(result["snapshot_plan"]["cycle"]["next_action"]["id"], "issue-1")
        self.assertFalse(result["execution_authorized"])

    def test_success_and_missing_never_authorize_integration(self):
        data = example()
        data["checks"][0]["data"]["observation"]["runs"][0].update(status="completed", conclusion="success")
        self.assertEqual(pr_status(plan(data)), "BLOCKED")
        data["checks"] = []
        result = plan(data)
        self.assertEqual(pr_status(result), "BLOCKED")
        self.assertEqual(result["unobserved_prs"], [2])

    def test_terminal_failure_recommends_repair_only(self):
        data = example()
        run = data["checks"][0]["data"]["observation"]["runs"][0]
        for conclusion in ("failure", "timed_out"):
            run.update(status="completed", conclusion=conclusion)
            result = plan(data)
            self.assertEqual(pr_status(result), "CI_FAILED")
            self.assertEqual(result["snapshot_plan"]["cycle"]["next_action"]["action"], "FIX_CI")
            self.assertFalse(result["execution_authorized"])
        for conclusion in ("neutral", "skipped", "cancelled", "startup_failure"):
            run.update(status="completed", conclusion=conclusion)
            self.assertEqual(pr_status(plan(data)), "BLOCKED")

    def test_mixed_pending_failure_and_missing_do_not_suggest_repair(self):
        data = example()
        checks = data["checks"][0]["data"]
        checks["observation"]["runs"][0].update(status="completed", conclusion="failure")
        checks["expected"].append({"name": "other", "app_id": 7})
        self.assertEqual(pr_status(plan(data)), "BLOCKED")
        checks["observation"]["runs"].append({"id": 2, "name": "other", "app_id": 7,
                                              "head_sha": "b" * 40, "status": "queued",
                                              "conclusion": None})
        checks["observation"]["total_count"] = 2
        self.assertEqual(pr_status(plan(data)), "BLOCKED")

    def test_status_binding_wait_failure_and_missing(self):
        data = example_v2()
        check = data["checks"][0]["data"]["observation"]["runs"][0]
        status = data["status_checks"][0]["data"]["observation"]["statuses"][0]
        check.update(status="completed", conclusion="success")
        self.assertEqual(pr_status(plan(data)), "BLOCKED")
        status["state"] = "pending"
        self.assertEqual(pr_status(plan(data)), "WAIT_CI")
        status["state"] = "failure"
        result = plan(data)
        self.assertEqual(pr_status(result), "CI_FAILED")
        self.assertEqual(result["snapshot_plan"]["cycle"]["next_action"]["action"], "FIX_CI")
        self.assertFalse(result["execution_authorized"])
        check.update(status="in_progress", conclusion=None)
        self.assertEqual(pr_status(plan(data)), "BLOCKED")
        data["status_checks"] = []
        self.assertEqual(plan(data)["unobserved_status_prs"], [2])
        self.assertEqual(pr_status(plan(data)), "BLOCKED")

    def test_status_scope_and_duplicate_rejected(self):
        for mutate in (lambda d: d["status_checks"][0].update(base_sha="c" * 40),
                       lambda d: d["status_checks"][0]["data"]["scope"].update(repository_id=10),
                       lambda d: d["status_checks"][0]["data"]["scope"].update(target_sha="c" * 40),
                       lambda d: d["status_checks"].append(deepcopy(d["status_checks"][0])),
                       lambda d: d.update(checks=[])):
            data = example_v2()
            mutate(data)
            with self.assertRaises(ValueError):
                plan(data)

    def test_mismatched_and_duplicate_bindings_fail(self):
        for mutate in (lambda d: d["checks"][0].update(base_sha="c" * 40),
                       lambda d: d["checks"][0]["data"]["scope"].update(repository_id=10),
                       lambda d: d["checks"][0]["data"]["scope"].update(pr_head="c" * 40),
                       lambda d: d["checks"][0].update(pr_number=1),
                       lambda d: d["checks"].append(deepcopy(d["checks"][0]))):
            data = example()
            mutate(data)
            with self.assertRaises(ValueError):
                plan(data)


if __name__ == "__main__":
    unittest.main()
