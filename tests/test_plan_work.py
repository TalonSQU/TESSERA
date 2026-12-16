"""Catalog queue budget regressions; no Git, network or task mutation."""
import copy
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "tools"))
from plan_work import PlanError, plan_work


def task(name, stream, status="READY", read_only=False):
    return {"id": name, "stream": stream, "priority": "P1", "status": status,
            "depends_on": [], "write_scope": [] if read_only else [name],
            "resources": [], "read_only": read_only, "evidence": []}


def snapshot(*rows):
    return {"streams": ["core", "one", "two", "three"], "tasks": list(rows)}


class WorkBudgetTests(unittest.TestCase):
    def test_catalog_adapter_reuses_portable_budget(self):
        from plan_tasks import plan_work as portable
        self.assertIs(plan_work, portable)

    def test_default_budget(self):
        data = snapshot(task("a", "core"), task("b", "one"), task("c", "two"))
        before = copy.deepcopy(data)
        result = plan_work(data)
        self.assertEqual([x["id"] for x in result["selection"]], ["a", "b"])
        self.assertEqual(result["deferred"]["c"]["reason"], "WRITE_BUDGET")
        self.assertEqual(result["write_budget"], {"max_active": 2, "held": 0, "after_selection": 2})
        self.assertEqual(data, before)

    def test_waiting_counts_and_read_only_can_continue(self):
        data = snapshot(task("a", "core", "WAIT_CI"), task("b", "one", "WAIT_OWNER"),
                        task("c", "two"), task("d", "three", read_only=True))
        result = plan_work(data)
        self.assertEqual([x["id"] for x in result["selection"]], ["d"])
        self.assertEqual(result["deferred"]["c"]["reason"], "WRITE_BUDGET")

    def test_read_only_fallback_in_same_stream_after_write_budget(self):
        data = snapshot(task("held-a", "core", "WAIT_CI"),
                        task("held-b", "one", "WAIT_OWNER"),
                        task("a-writer", "two"),
                        task("z-reader", "two", read_only=True))
        result = plan_work(data)
        self.assertEqual([x["id"] for x in result["selection"]], ["z-reader"])
        self.assertEqual(result["deferred"]["a-writer"]["reason"], "WRITE_BUDGET")

    def test_failed_ci_resume_does_not_consume_new_slot(self):
        data = snapshot(task("a", "core", "CI_FAILED"), task("b", "one", "IN_PROGRESS"),
                        task("c", "two"))
        result = plan_work(data)
        self.assertEqual(result["selection"], [{"id": "a", "stream": "core", "action": "FIX_CI"}])
        self.assertEqual(result["write_budget"]["after_selection"], 2)

    def test_no_new_write_when_already_over_budget(self):
        data = snapshot(task("a", "core", "IN_PROGRESS"), task("b", "one", "WAIT_CI"),
                        task("c", "two", "READY_TO_INTEGRATE"), task("d", "three"))
        result = plan_work(data)
        self.assertEqual(result["status"], "NO_READY_WORK")
        self.assertEqual(result["write_budget"]["held"], 3)

    def test_custom_budget_and_invalid_values(self):
        data = snapshot(task("a", "core"), task("b", "one"))
        self.assertEqual(len(plan_work(data, 1)["selection"]), 1)
        for value in (0, -1, True, 1001, "2"):
            with self.subTest(value=value), self.assertRaisesRegex(PlanError, "WORK_BUDGET_INVALID"):
                plan_work(data, value)

    def test_invalid_snapshot_still_fails_closed(self):
        with self.assertRaises(PlanError):
            plan_work({"streams": ["core"], "tasks": [{"id": "a"}]})


if __name__ == "__main__":
    unittest.main()
