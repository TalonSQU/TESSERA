"""Advisory coordination projection tests, using declared snapshots only."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from plan_coordination import coordinate, fingerprint, PlanError


def task(name, stream, status="READY", read_only=False, writes=None):
    return {"id": name, "stream": stream, "priority": "P1", "status": status,
            "depends_on": [], "write_scope": [] if read_only else (writes or [name]),
            "resources": [], "read_only": read_only, "evidence": []}


def fixture(*tasks):
    data = {"streams": ["one", "two", "three", "four"], "tasks": list(tasks)}
    digest = fingerprint(data)
    context = {"schema_version": 1, "actor": "alice", "snapshot_sha256": digest,
               "observed_snapshot_sha256": digest, "authorized": [t["id"] for t in tasks],
               "tasks": {t["id"]: {"owner": "alice", "read_scope": []} for t in tasks}}
    return data, context


class CoordinationTests(unittest.TestCase):
    def test_owner_and_authority_do_not_assign_work(self):
        data, ctx = fixture(task("a", "one"), task("b", "two"), task("c", "three"))
        ctx["tasks"]["a"]["owner"] = "bob"
        ctx["tasks"]["b"]["owner"] = None
        ctx["authorized"].remove("c")
        report = coordinate(data, ctx)
        self.assertEqual(report["plan"]["selection"], [])
        self.assertEqual(report["suppressed"]["a"]["reason"], "OWNER_UNCONFIRMED_OR_OTHER")
        self.assertEqual(report["suppressed"]["c"]["reason"], "AUTHORITY_NOT_DECLARED")
        self.assertFalse(report["execution_authorized"])

    def test_read_write_conflict_with_held_work(self):
        data, ctx = fixture(task("a", "one", "IN_PROGRESS", writes=["src"]),
                            task("b", "two", read_only=True), task("c", "three", read_only=True))
        ctx["tasks"]["b"]["read_scope"] = ["src/file.py"]
        ctx["tasks"]["c"]["read_scope"] = ["docs"]
        original = deepcopy(data)
        report = coordinate(data, ctx)
        self.assertEqual([x["id"] for x in report["plan"]["selection"]], ["c"])
        self.assertEqual(report["suppressed"]["b"]["conflicts"], ["a"])
        self.assertEqual(data, original)

    def test_selected_read_blocks_writer_but_read_read_is_allowed(self):
        data, ctx = fixture(task("a", "one", read_only=True), task("b", "two", read_only=True),
                            task("c", "three", writes=["src"]))
        ctx["tasks"]["a"]["read_scope"] = ["src"]
        ctx["tasks"]["b"]["read_scope"] = ["src"]
        report = coordinate(data, ctx)
        self.assertEqual([x["id"] for x in report["plan"]["selection"]], ["a", "b"])
        self.assertEqual(report["suppressed"]["c"]["conflicts"], ["a", "b"])

    def test_other_actor_failed_ci_keeps_write_slot(self):
        data, ctx = fixture(task("a", "one", "CI_FAILED"), task("b", "two"), task("c", "three"))
        ctx["tasks"]["a"]["owner"] = "bob"
        report = coordinate(data, ctx, 2)
        self.assertEqual(report["plan"]["write_budget"]["held"], 1)
        self.assertEqual([x["id"] for x in report["plan"]["selection"]], ["b"])

    def test_stale_and_incomplete_context_rejected(self):
        data, ctx = fixture(task("a", "one"))
        ctx["observed_snapshot_sha256"] = "0" * 64
        with self.assertRaisesRegex(PlanError, "COORDINATION_STALE"):
            coordinate(data, ctx)
        ctx["observed_snapshot_sha256"] = ctx["snapshot_sha256"]
        del ctx["tasks"]["a"]
        with self.assertRaisesRegex(PlanError, "COORDINATION_TASKS"):
            coordinate(data, ctx)

    def test_invalid_or_duplicate_read_scope_rejected(self):
        data, ctx = fixture(task("a", "one"))
        for paths in (["../secret"], ["Src", "src"]):
            ctx["tasks"]["a"]["read_scope"] = paths
            with self.assertRaises(PlanError):
                coordinate(data, ctx)


if __name__ == "__main__":
    unittest.main()
