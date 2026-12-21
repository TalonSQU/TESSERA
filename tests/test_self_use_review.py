import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "tools"))
from self_use_review import review, core


def fixture():
    fingerprint = "a" * 64
    record = dict(id="E1", snapshot_id="S1", fingerprint=fingerprint, scope="tool",
                  kind="CHECK", result="PASS", source="fixture",
                  observed_at="2026-12-21T00:00:00Z", limitations=[])
    register = dict(schema_version=1, snapshot=dict(id="S1", fingerprint=fingerprint,
                    as_of="2026-12-21T01:00:00Z"), evidence=[record],
                    criteria=[dict(id="C1", scope="tool", evidence_ids=["E1"])])
    row = dict(id="C1", disposition="USED", reason="Applicable tool", fallback=None, next_step="Review result")
    return dict(register=register, dispositions=[row])


class SelfUseTests(unittest.TestCase):
    def test_recorded_use_is_limited(self):
        r = review(fixture())
        self.assertEqual(r["criteria"][0]["use_evidence"], "PASS_RECORDED")
        self.assertEqual(r["native_activation"], "NOT_VERIFIED")
        self.assertEqual(r["scope_completeness"], "NOT_VERIFIED")

    def test_stale_and_indirect_not_use(self):
        for field, value in (("fingerprint", "b" * 64), ("kind", "OWNER_REPORT")):
            data = fixture()
            data["register"]["evidence"][0][field] = value
            self.assertEqual(review(data)["criteria"][0]["use_evidence"], "NOT_VERIFIED")

    def test_exceptions_require_reason_and_fallback(self):
        data = fixture()
        data["dispositions"][0]["disposition"] = "UNSAFE"
        with self.assertRaises(core.EvidenceError):
            review(data)
        data["dispositions"][0]["fallback"] = "Read-only review"
        self.assertEqual(review(data)["criteria"][0]["use_evidence"], "NOT_VERIFIED")

    def test_missing_and_duplicate_dispositions(self):
        data = fixture()
        data["dispositions"] = []
        with self.assertRaises(core.EvidenceError):
            review(data)
        data = fixture()
        data["dispositions"][0]["id"] = "C2"
        with self.assertRaises(core.EvidenceError):
            review(data)


class CliTests(unittest.TestCase):
    def test_cli_inputs_and_exit_codes(self):
        import json
        import subprocess
        import tempfile
        tool = pathlib.Path(__file__).resolve().parents[1] / "tools/self_use_review.py"
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "input.json"
            command = [sys.executable, "-B", str(tool), "--input", str(path)]

            def run():
                return subprocess.run(command, capture_output=True, text=True, timeout=15)

            path.write_text(json.dumps(fixture()), encoding="utf-8")
            result = run()
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout)["status"], "DECLARATIONS_REVIEWED")
            for name, raw in (
                ("duplicate", b'{"a":1,"a":2}'),
                ("oversized", b" " * (core.MAX_BYTES + 1)),
                ("invalid", b"{"),
                ("deep", b"[" * 10000 + b"]" * 10000),
            ):
                with self.subTest(name=name):
                    path.write_bytes(raw)
                    result = run()
                    self.assertEqual(result.returncode, 1)
                    self.assertEqual(result.stdout, "")
                    self.assertNotIn("Traceback", result.stderr)


if __name__ == "__main__":
    unittest.main()
