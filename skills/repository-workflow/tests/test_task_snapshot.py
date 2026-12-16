import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from task_snapshot import PlanError, build


def task(name, stream, status, scope=(), deps=(), evidence=(), resources=()):
    return {"id": name, "stream": stream, "priority": "P1", "status": status,
            "depends_on": list(deps), "write_scope": list(scope), "resources": list(resources),
            "read_only": not scope, "evidence": list(evidence)}


def packet():
    def pages(rows):
        return [{"page": 1, "rows": rows}, {"page": 2, "rows": []}] if rows else [{"page": 1, "rows": []}]
    row = {"repository_id": 9, "state": "open", "updated_at": "2026-01-01T10:00:00Z"}
    scan = {"repository": "owner/repo", "repository_id": 9, "head_before": "a" * 40,
            "head_after": "a" * 40, "observed_at": "2026-01-01T10:01:00Z", "open_count": 2,
            "issues": pages([dict(row, number=1, id=100, kind="issue"), dict(row, number=2, id=101, kind="pr")]),
            "pulls": pages([dict(row, number=2, id=300, head_sha="b" * 40, base_sha="a" * 40)])}
    return {"schema_version": 1, "first": scan, "second": copy.deepcopy(scan),
            "streams": ["integration", "core"], "completed": [], "assignments": [
                {"number": 1, "kind": "issue", "task": task("issue-1", "core", "READY", ("src",))},
                {"number": 2, "kind": "pr", "task": task("pr-2", "integration", "WAIT_CI", ("docs",))}]}


class SnapshotTests(unittest.TestCase):
    def test_independent_work_and_pr_counts(self):
        result = build(packet())
        self.assertEqual((result["issue_count"], result["pr_count"]), (1, 1))
        self.assertEqual(result["cycle"]["next_action"]["id"], "issue-1")
        self.assertEqual(result["cycle"]["write_budget"], {"max_active": 2, "held": 1, "after_selection": 2})
        self.assertFalse(result["execution_authorized"])
        self.assertEqual(result["atomicity"], "NOT_VERIFIED")
        self.assertIsNone(build(packet(), max_active=1)["cycle"]["next_action"])

    def test_normalization_and_review_priority(self):
        data = packet()
        original = build(data)["observation_sha256"]
        data["second"]["issues"][0]["rows"].reverse()
        self.assertEqual(build(data)["observation_sha256"], original)
        data["assignments"][1]["task"].update(status="READY_TO_INTEGRATE", evidence=["ci-receipt"])
        self.assertEqual(build(data)["cycle"]["next_action"]["action"], "REVIEW_INTEGRATION")

    def test_empty_repository(self):
        data = packet()
        for scan in (data["first"], data["second"]):
            scan.update(open_count=0, issues=[{"page": 1, "rows": []}], pulls=[{"page": 1, "rows": []}])
        data["assignments"] = []
        self.assertIsNone(build(data)["cycle"]["next_action"])

    def test_pagination_refusals(self):
        for mutation, code in ((lambda s: s["issues"].pop(), "TERMINAL_PAGE"),
                               (lambda s: s["issues"][1].update(page=3), "PAGE_SEQUENCE"),
                               (lambda s: s["issues"].insert(1, {"page": 2, "rows": []}), "TERMINAL_PAGE")):
            with self.subTest(code=code):
                data = packet()
                mutation(data["second"])
                with self.assertRaisesRegex(PlanError, code):
                    build(data)

    def test_count_duplicate_and_cross_repo(self):
        for mutation, code in ((lambda s: s.update(open_count=3), "COUNT_MISMATCH"),
                               (lambda s: s["issues"][0]["rows"].append(s["issues"][0]["rows"][0]), "DUPLICATE_ITEM"),
                               (lambda s: s["issues"][0]["rows"][0].update(repository_id=8), "ITEM_IDENTITY")):
            with self.subTest(code=code):
                data = packet()
                mutation(data["second"])
                with self.assertRaisesRegex(PlanError, code):
                    build(data)

    def test_missing_pr_and_pr_kind_confusion(self):
        data = packet()
        data["second"]["pulls"] = [{"page": 1, "rows": []}]
        with self.assertRaisesRegex(PlanError, "PR_COVERAGE"):
            build(data)
        data = packet()
        data["assignments"][1]["kind"] = "issue"
        with self.assertRaisesRegex(PlanError, "ASSIGNMENT_IDENTITY"):
            build(data)

    def test_drift_and_future(self):
        for mutation, code in ((lambda s: s.update(head_after="c" * 40), "HEAD_DRIFT"),
                               (lambda s: s["pulls"][0]["rows"][0].update(head_sha="c" * 40), "OBSERVATION_DRIFT"),
                               (lambda s: s["issues"][0]["rows"][0].update(updated_at="2026-01-01T10:02:00Z"), "FUTURE_ITEM"),
                               (lambda s: s.update(observed_at="2026-01-01T10:00:30Z"), "TIME_ORDER")):
            with self.subTest(code=code):
                data = packet()
                mutation(data["second"])
                with self.assertRaisesRegex(PlanError, code):
                    build(data)

    def test_unassigned_and_open_complete_refused(self):
        data = packet()
        data["assignments"].pop(0)
        with self.assertRaisesRegex(PlanError, "ASSIGNMENT_COVERAGE"):
            build(data)
        data = packet()
        data["assignments"][0]["task"].update(status="COMPLETE", evidence=["claimed"])
        with self.assertRaisesRegex(PlanError, "OPEN_COMPLETE"):
            build(data)
        data = packet()
        data["assignments"][1]["task"].update(status="READY")
        with self.assertRaisesRegex(PlanError, "PR_NOT_HELD"):
            build(data)

    def test_dependencies_reuse_planner(self):
        data = packet()
        data["assignments"][0]["task"]["depends_on"] = ["previous"]
        with self.assertRaisesRegex(PlanError, "UNKNOWN_DEPENDENCY"):
            build(data)
        data["completed"] = [task("previous", "core", "COMPLETE", evidence=["receipt"])]
        self.assertEqual(build(data)["cycle"]["next_action"]["id"], "issue-1")
        data["completed"][0]["evidence"] = []
        with self.assertRaisesRegex(PlanError, "COMPLETE_WITHOUT_EVIDENCE"):
            build(data)

    def test_cli_malformed_and_valid(self):
        runner = Path(__file__).resolve().parents[1] / "scripts" / "task_snapshot.py"
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "snapshot.json"
            for raw, status, code in ((json.dumps(packet()), "OBSERVATIONS_MATCH", 0),
                                      ('{"schema_version":1,"schema_version":1}', "BLOCKED", 2)):
                path.write_text(raw, encoding="utf-8")
                proc = subprocess.run([sys.executable, "-B", str(runner), "--input", str(path)],
                                      capture_output=True, text=True, timeout=15, check=False)
                self.assertEqual(proc.returncode, code, proc.stderr)
                self.assertEqual(json.loads(proc.stdout if code == 0 else proc.stderr)["status"], status)


if __name__ == "__main__":
    unittest.main()
