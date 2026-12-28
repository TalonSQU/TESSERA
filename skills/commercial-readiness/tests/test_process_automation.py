import json
import pathlib
import re
import subprocess
import sys
import unittest

SCRIPTS = pathlib.Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import process_automation as check


def example():
    read = {"id": "inspect", "owner": "sales", "depends_on": [], "input_from": [], "output": "order-data",
            "action": "READ", "resource": "orders", "grant_ref": "read-orders", "retry_limit": 1,
            "on_failure": "RETRY", "on_uncertain": "STOP", "idempotency_key": None, "readback": None}
    write = {"id": "update", "owner": "sales", "depends_on": ["inspect"], "input_from": ["inspect"],
             "output": "updated-order", "action": "WRITE", "resource": "orders", "grant_ref": "write-orders",
             "retry_limit": 0, "on_failure": "STOP", "on_uncertain": "RECONCILE", "idempotency_key": "order-update",
             "readback": {"resource": "orders", "procedure": "read-order", "grant_ref": "readback-orders"}}
    grants = [{"id": name, "process": "order-review", "owner": "sales", "step": step,
               "resource": "orders", "action": action, "status": "APPROVED"}
              for name, step, action in (("read-orders", "inspect", "READ"), ("write-orders", "update", "WRITE"),
                                         ("readback-orders", "update", "READ"))]
    return {"schema_version": 1, "process": "order-review", "trigger": "manual-request",
            "expected_steps": ["inspect", "update"], "steps": [read, write], "grants": grants}


class ProcessAutomationTests(unittest.TestCase):
    def test_scoped_plan_is_only_reviewable(self):
        result = check.evaluate(example())
        self.assertEqual(result["status"], "PLAN_REVIEWABLE")
        self.assertFalse(result["execution_authorized"])
        self.assertEqual(result["permissions"], "NOT_VERIFIED")

    def test_missing_and_wrong_permissions_block(self):
        for mutation in (lambda d: d["grants"].pop(), lambda d: d["grants"][1].update(resource="other"),
                         lambda d: d["grants"][1].update(status="UNKNOWN"),
                         lambda d: d["steps"][1].update(grant_ref=None)):
            data = example()
            mutation(data)
            with self.subTest(data=data):
                self.assertEqual(check.evaluate(data)["status"], "BLOCKED")

    def test_unsafe_writes_and_graphs_block(self):
        for mutation in (lambda d: d["steps"][1].update(retry_limit=1),
                         lambda d: d["steps"][1].update(on_uncertain="RETRY"),
                         lambda d: d["steps"][1].update(idempotency_key=None),
                         lambda d: d["steps"][1]["readback"].update(resource="other"),
                         lambda d: d["steps"][0].update(depends_on=["update"]),
                         lambda d: d["steps"][1].update(input_from=["missing"]),
                         lambda d: d["steps"].pop()):
            data = example()
            mutation(data)
            with self.subTest(data=data):
                self.assertEqual(check.evaluate(data)["status"], "BLOCKED")

    def test_invalid_cli_and_duplicate_steps(self):
        data = example()
        data["steps"].append(data["steps"][0])
        with self.assertRaises(ValueError):
            check.evaluate(data)
        result = subprocess.run([sys.executable, "-B", str(SCRIPTS / "process_automation.py")],
                                input='{"a":1,"a":2}', text=True, capture_output=True)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(json.loads(result.stdout), {"status": "INVALID"})

    def test_write_keys_cannot_be_shared_across_steps(self):
        data = example()
        write = {**data["steps"][1], "id": "notify", "output": "notification", "grant_ref": "notify-write",
                 "readback": {"resource": "orders", "procedure": "read-order", "grant_ref": "notify-read"}}
        data["steps"].append(write)
        data["expected_steps"].append("notify")
        data["grants"].extend({"id": ref, "process": "order-review", "owner": "sales", "step": "notify", "resource": "orders", "action": action,
                               "status": "APPROVED"} for ref, action in (("notify-write", "WRITE"), ("notify-read", "READ")))
        self.assertEqual(check.evaluate(data)["status"], "BLOCKED")
        write["idempotency_key"] = "notify-order"
        self.assertEqual(check.evaluate(data)["status"], "PLAN_REVIEWABLE")

    def test_bilingual_example(self):
        refs = SCRIPTS.parent / "references"
        samples = []
        for name in ("PROCESS_AUTOMATION.md", "PROCESS_AUTOMATION.en.md"):
            blocks = re.findall(r"```json\s*\n(.*?)\n```", (refs / name).read_text(encoding="utf-8"), re.S)
            self.assertEqual(len(blocks), 1)
            samples.append(json.loads(blocks[0]))
        self.assertEqual(samples[0], samples[1])
        self.assertEqual(check.evaluate(samples[0])["status"], "PLAN_REVIEWABLE")

    def test_conflicting_grants_block_in_either_order(self):
        for status in ("DENIED", "UNKNOWN"):
            for reverse in (False, True):
                data = example()
                conflict = {**data["grants"][1], "id": "conflict", "status": status}
                data["grants"].append(conflict)
                if reverse:
                    data["grants"].reverse()
                with self.subTest(status=status, reverse=reverse):
                    result = check.evaluate(data)
                    self.assertEqual(result["status"], "BLOCKED")
                    self.assertIn({"code": "GRANT_CONFLICT", "step": "update"}, result["findings"])

    def test_conflicting_readback_permission_blocks(self):
        data = example()
        data["grants"].append({**data["grants"][2], "id": "readback-denied", "status": "DENIED"})
        result = check.evaluate(data)
        self.assertEqual(result["status"], "BLOCKED")
        self.assertIn({"code": "WRITE_READBACK_NOT_SCOPED", "step": "update"}, result["findings"])

    def test_owner_and_process_bind_actions_and_readback(self):
        for index in (0, 1, 2):
            for field in ("owner", "process"):
                data = example()
                data["grants"][index][field] = "other"
                with self.subTest(index=index, field=field):
                    self.assertEqual(check.evaluate(data)["status"], "BLOCKED")

    def test_unrelated_scopes_do_not_conflict(self):
        for field in ("owner", "process", "step", "resource"):
            data = example()
            data["grants"].append({**data["grants"][1], "id": "unrelated", field: "other", "status": "DENIED"})
            with self.subTest(field=field):
                self.assertEqual(check.evaluate(data)["status"], "PLAN_REVIEWABLE")
