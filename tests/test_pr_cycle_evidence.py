import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "tools"))
from pr_cycle_evidence import measure


def event(kind, second, ident):
    return {"event": kind, "created_at": f"2026-12-21T00:00:{second:02}Z", "id": ident}


class CycleTests(unittest.TestCase):
    def test_explicit_interval(self):
        r = measure([event("merged", 15, 2), event("ready_for_review", 5, 1)])
        self.assertEqual(r["ready_to_merge_seconds"], 10)
        self.assertEqual(r["acceptance"], "NOT_VERIFIED")

    def test_draft_reset(self):
        rows = [event("ready_for_review", 1, 1), event("convert_to_draft", 2, 2),
                event("ready_for_review", 4, 3), event("merged", 7, 4)]
        self.assertEqual(measure(rows)["ready_to_merge_seconds"], 3)
        self.assertEqual(measure(rows[:2] + rows[3:])["status"], "UNKNOWN")

    def test_missing_and_ambiguous(self):
        self.assertEqual(measure([event("merged", 1, 1)])["reason"], "READY_EVENT_MISSING")
        self.assertEqual(measure([])["reason"], "MERGE_EVENT_MISSING")
        self.assertEqual(measure([event("ready_for_review", 1, 1), event("merged", 1, 2)])["status"], "UNKNOWN")

    def test_invalid(self):
        row = event("ready_for_review", 1, 1)
        for rows in ([row, row], [dict(row, created_at="bad")], [dict(row, id=True)]):
            with self.assertRaises(ValueError):
                measure(rows)

class CliTests(unittest.TestCase):
    def test_timeline_mode(self):
        import json
        import subprocess
        import tempfile
        tool = pathlib.Path(__file__).resolve().parents[1] / "tools/plan_repo_resources.py"
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "timeline.json"
            path.write_text(json.dumps([event("ready_for_review", 2, 1),
                                        event("merged", 9, 2)]), encoding="utf-8")
            cmd = [sys.executable, "-B", str(tool), "--timeline", str(path)]
            result = subprocess.run(cmd, capture_output=True, text=True, check=True)
            self.assertEqual(json.loads(result.stdout)["ready_to_merge_seconds"], 7)
            path.write_text('{"event":1,"event":2}', encoding="utf-8")
            self.assertNotEqual(subprocess.run(cmd, capture_output=True).returncode, 0)
            self.assertNotEqual(subprocess.run(cmd + ["--tasks", str(path)], capture_output=True).returncode, 0)


    def test_deep_json_rejected_without_traceback(self):
        import subprocess
        import tempfile
        tool = pathlib.Path(__file__).resolve().parents[1] / "tools/plan_repo_resources.py"
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "deep.json"
            path.write_bytes(b"[" * 10000 + b"]" * 10000)
            for mode in ("--timeline", "--tasks"):
                with self.subTest(mode=mode):
                    result = subprocess.run([sys.executable, "-B", str(tool), mode, str(path)],
                                            capture_output=True, text=True, timeout=15)
                    self.assertEqual(result.returncode, 1)
                    self.assertEqual(result.stdout, "")
                    self.assertNotIn("Traceback", result.stderr)
                    allowed = ({"REF_PLAN_INPUT_INVALID", "REF_PLAN_FORMAT"} if mode == "--tasks"
                               else {"REF_PLAN_INPUT_INVALID"})
                    self.assertIn(result.stderr.strip(), allowed)


if __name__ == "__main__":
    unittest.main()
