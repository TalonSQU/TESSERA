"""Team projection regressions, without Git or network access."""
import contextlib
import copy
import io
import json
import pathlib
import runpy
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "tools"))
from plan_team_work import PlanError, plan_team_work, review_team_work, fingerprint


def task(name, stream, status="READY", write=None, resources=None, deps=None):
    scope = [name] if write is None else write
    return {"id": name, "stream": stream, "priority": "P1", "status": status,
            "depends_on": deps or [], "write_scope": scope, "read_only": not scope,
            "resources": resources or [], "evidence": ["fixture"] if status == "COMPLETE" else []}


def snapshot(*rows, owners=None, reads=None):
    return {"actor": "assistant", "assignments": {r["id"]: "assistant" for r in rows} | (owners or {}),
            "live_read_scope": {r["id"]: [] for r in rows} | (reads or {}),
            "plan": {"streams": list(dict.fromkeys(r["stream"] for r in rows)), "tasks": list(rows)}}


def chosen(result):
    return [x["id"] for x in result["selection"]]


class TeamPlanTests(unittest.TestCase):
    def test_other_and_unassigned_ready_are_not_selected(self):
        data = snapshot(task("a-human", "core"), task("b-unassigned", "core"),
                        task("c-own", "core"), owners={"a-human": "human", "b-unassigned": None})
        before = copy.deepcopy(data)
        result = plan_team_work(data)
        self.assertEqual(chosen(result), ["c-own"])
        self.assertEqual(result["assignment_deferred"], {"a-human": "OTHER_ASSIGNEE", "b-unassigned": "UNASSIGNED"})
        self.assertEqual(data, before)
        self.assertFalse(result["execution_authorized"])
        self.assertEqual(result["reservation"], "NOT_ACQUIRED")

    def test_other_failed_ci_holds_scope_without_selecting_retry(self):
        data = snapshot(task("human-ci", "core", "CI_FAILED", write=["core"]),
                        task("conflict", "one", write=["core/sub"]), task("independent", "two"),
                        owners={"human-ci": "human"})
        result = plan_team_work(data)
        self.assertEqual(chosen(result), ["independent"])
        self.assertIn("human-ci", result["waiting"])
        self.assertEqual(result["deferred"]["conflict"]["conflicts"], ["human-ci"])
        self.assertEqual(result["write_budget"]["held"], 1)

    def test_live_reader_blocks_writer_and_writer_blocks_reader(self):
        for held_writes, ready_writes, held_reads, ready_reads in (
                (["Core"], [], [], ["core/sub"]),
                ([], ["CORE/sub"], ["core"], [])):
            with self.subTest(held_writes=held_writes):
                data = snapshot(task("human", "core", "IN_PROGRESS", write=held_writes),
                                task("candidate", "one", write=ready_writes),
                                task("independent", "two", write=[]),
                                owners={"human": "human"},
                                reads={"human": held_reads, "candidate": ready_reads})
                result = plan_team_work(data)
                self.assertEqual(chosen(result), ["independent"])
                self.assertEqual(result["deferred"]["candidate"]["conflicts"], ["human"])

    def test_read_read_does_not_conflict(self):
        data = snapshot(task("human", "core", "IN_PROGRESS", write=[]),
                        task("candidate", "one", write=[]), owners={"human": "human"},
                        reads={"human": ["docs"], "candidate": ["docs/readme"]})
        self.assertEqual(chosen(plan_team_work(data)), ["candidate"])

    def test_two_new_tasks_with_read_write_conflict(self):
        data = snapshot(task("writer", "core", write=["src"]), task("reader", "one", write=[]),
                        reads={"reader": ["src/a"]})
        result = plan_team_work(data)
        self.assertEqual(chosen(result), ["writer"])
        self.assertEqual(result["deferred"]["reader"]["conflicts"], ["writer"])

    def test_existing_held_conflict_prevents_new_recommendations(self):
        data = snapshot(task("writer", "core", "WAIT_CI", write=["src"]),
                        task("reader", "one", "IN_PROGRESS", write=[]),
                        task("independent", "two", write=[]), owners={"writer": "human"},
                        reads={"reader": ["src/a"]})
        result = plan_team_work(data)
        self.assertEqual(result["team_state"], "HELD_CONFLICT")
        self.assertEqual(result["held_conflicts"], [["reader", "writer"]])
        self.assertEqual(chosen(result), [])
        self.assertEqual(result["write_budget"]["held"], result["write_budget"]["after_selection"])

    def test_waiting_human_and_own_ci_consume_budget(self):
        data = snapshot(task("human", "core", "WAIT_OWNER"), task("own-ci", "one", "WAIT_CI"),
                        task("new-write", "two"), task("new-read", "three", write=[]),
                        owners={"human": "human"})
        result = plan_team_work(data)
        self.assertEqual(chosen(result), ["new-read"])
        self.assertEqual(result["deferred"]["new-write"]["reason"], "WRITE_BUDGET")

    def test_dependency_remains_unmet_after_assignment_filter(self):
        data = snapshot(task("human", "core"), task("own", "one", deps=["human"]),
                        owners={"human": "human"})
        result = plan_team_work(data)
        self.assertEqual(chosen(result), [])
        self.assertEqual(result["deferred"]["own"]["dependencies"], ["human"])

    def test_own_failed_ci_can_resume(self):
        data = snapshot(task("own", "core", "CI_FAILED"))
        self.assertEqual(plan_team_work(data)["selection"], [{"id": "own", "stream": "core", "action": "FIX_CI"}])

    def test_invalid_assignments_scope_and_resource_fail_closed(self):
        data = snapshot(task("own", "core"))
        for changed, error in (({**data, "assignments": {}}, "TEAM_SELECTION"),
                               ({**data, "live_read_scope": {}}, "TEAM_SELECTION"),
                               ({**data, "live_read_scope": {"own": ["../escape"]}}, "PLAN_SCOPE"),
                               ({**data, "assignments": {"own": False}}, "PLAN_IDS")):
            with self.subTest(error=error), self.assertRaisesRegex(PlanError, error):
                plan_team_work(changed)
        with self.assertRaisesRegex(PlanError, "TEAM_RESOURCE_RESERVED"):
            plan_team_work(snapshot(task("own", "core", resources=["TEAM-RW-0-1"])))


    def test_cli_with_script_directory_absent_from_import_path(self):
        data = snapshot(task("own", "core"))
        script = pathlib.Path(__file__).resolve().parents[1] / "tools" / "plan_team_work.py"
        with tempfile.TemporaryDirectory() as temp:
            path = pathlib.Path(temp) / "snapshot.json"
            path.write_text(json.dumps(data), encoding="utf-8")
            output = io.StringIO()
            paths = [p for p in sys.path if p != str(script.parent)]
            with mock.patch.object(sys, "path", paths), mock.patch.object(
                    sys, "argv", [str(script), "--tasks", str(path)]), mock.patch.dict(
                    sys.modules), contextlib.redirect_stdout(output):
                sys.modules.pop("plan_work", None)
                with self.assertRaises(SystemExit) as exc:
                    runpy.run_path(str(script), run_name="__main__")
            self.assertEqual(exc.exception.code, 0)
            self.assertEqual(chosen(json.loads(output.getvalue())), ["own"])
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), data)


class TeamReviewTests(unittest.TestCase):
    def review(self, data, authorized):
        digest = fingerprint(data)
        return {"schema_version": 1, "snapshot_sha256": digest,
                "observed_snapshot_sha256": digest, "authorized": authorized}

    def test_only_declared_authority_is_selected(self):
        data = snapshot(task("a", "one"), task("b", "two"), task("c", "three"),
                        owners={"c": "human"})
        original = copy.deepcopy(data)
        result = review_team_work(data, self.review(data, ["b", "c"]))
        self.assertEqual(chosen(result), ["b"])
        self.assertEqual(result["assignment_deferred"]["a"], "AUTHORITY_NOT_DECLARED")
        self.assertEqual(result["assignment_deferred"]["c"], "OTHER_ASSIGNEE")
        self.assertEqual(result["snapshot_comparison"], "MATCH_SUPPLIED")
        self.assertFalse(result["execution_authorized"])
        self.assertEqual(data, original)

    def test_stale_snapshot_and_unknown_authority_are_rejected(self):
        data = snapshot(task("a", "one"))
        review = self.review(data, ["a"])
        review["observed_snapshot_sha256"] = "0" * 64
        with self.assertRaisesRegex(PlanError, "TEAM_REVIEW_STALE"):
            review_team_work(data, review)
        review = self.review(data, ["unknown"])
        with self.assertRaisesRegex(PlanError, "TEAM_REVIEW_AUTHORITY"):
            review_team_work(data, review)

    def test_withheld_failed_ci_keeps_held_scope(self):
        data = snapshot(task("failed", "one", "CI_FAILED", write=["src"]),
                        task("reader", "two", write=[]),
                        reads={"reader": ["src/file.py"]})
        result = review_team_work(data, self.review(data, ["reader"]))
        self.assertEqual(chosen(result), [])
        self.assertEqual(result["write_budget"]["held"], 1)
        self.assertEqual(result["assignment_deferred"]["failed"], "AUTHORITY_NOT_DECLARED")


if __name__ == "__main__":
    unittest.main()
