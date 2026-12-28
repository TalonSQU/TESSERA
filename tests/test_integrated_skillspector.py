import pathlib
import os
import sys
import tempfile
import unittest
import contextlib
import io
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "tools"))
import check_integrated_skillspector as s


class IntegratedSkillSpectorTests(unittest.TestCase):
    def test_failure_codes_are_fixed_and_never_echo_exception_text(self):
        self.assertEqual(s.failure_code(RuntimeError("INTEGRATED_SP_COVERAGE")), "INTEGRATED_SP_COVERAGE")
        self.assertEqual(s.failure_code(RuntimeError("private/path secret")), "OTHER")
        self.assertEqual(s.failure_code(OSError("private/path secret")), "OS_ERROR")
        self.assertEqual(s.failure_code(ValueError("private/path secret")), "INVALID_DATA")

    def test_failure_receipts_are_validated_and_never_expose_raw_data(self):
        with tempfile.TemporaryDirectory() as folder:
            root = pathlib.Path(folder).resolve()
            receipts = root / "sp-failures"
            receipts.mkdir()
            adapter = (mock.patch.object(s, "read_file", side_effect=lambda path, limit: path.read_bytes())
                       if os.name == "nt" else contextlib.nullcontext())
            with adapter:
                s.record_failure(root, RuntimeError("INTEGRATED_SP_COVERAGE"))
                s.record_failure(root, OSError("private/path secret"))
                self.assertEqual(s.failure_codes(root), ["INTEGRATED_SP_COVERAGE", "OS_ERROR"])
                (receipts / ("a" * 32)).write_text("private/path secret", encoding="ascii")
                self.assertEqual(s.failure_codes(root), ["INVALID_RECEIPT"])

    def test_adapter_still_fails_closed_when_receipt_cannot_be_written(self):
        with tempfile.TemporaryDirectory() as folder:
            with mock.patch.object(s, "accept", side_effect=RuntimeError("private/path secret")), \
                    contextlib.redirect_stderr(io.StringIO()) as stderr:
                self.assertEqual(s.main([], folder, folder), 2)
            self.assertEqual(stderr.getvalue(), "BLOCKED: INTEGRATED_SP_FAILED\n")

    def test_control_consumes_only_its_expected_rejection(self):
        with tempfile.TemporaryDirectory() as folder:
            root = pathlib.Path(folder).resolve()
            (root / "sp-failures").mkdir()
            adapter = (mock.patch.object(s, "read_file", side_effect=lambda path, limit: path.read_bytes())
                       if os.name == "nt" else contextlib.nullcontext())
            with adapter:
                s.record_failure(root, RuntimeError("INTEGRATED_SP_COVERAGE"))
                with self.assertRaises(RuntimeError):
                    s.consume_control_failure(root)
                self.assertEqual(s.failure_codes(root), ["INTEGRATED_SP_COVERAGE"])
                receipt = next((root / "sp-failures").iterdir())
                receipt.unlink()
                s.record_failure(root, RuntimeError("INTEGRATED_SP_ROOT"))
                s.consume_control_failure(root)
                self.assertEqual(s.failure_codes(root), [])

    def test_contract(self):
        with tempfile.TemporaryDirectory() as folder:
            root = pathlib.Path(folder).resolve()
            skill = root / "skills" / "fixture"
            skill.mkdir(parents=True)
            (skill / "SKILL.md").write_text("fixture")
            args = ["scan", str(skill), "--format", "json", "--no-llm"]
            self.assertEqual(s.contract(args, root), skill)
            self.assertIsNone(s.contract(["--version"], root))
            for bad in (args[:-1], args+["--baseline", "other"], ["scan", str(root), *args[2:]]):
                with self.assertRaises(RuntimeError):
                    s.contract(bad, root)

    def test_scope_link(self):
        with tempfile.TemporaryDirectory() as folder:
            root = pathlib.Path(folder).resolve()
            skill = root / "fixture"
            skill.mkdir()
            (skill / "SKILL.md").write_text("fixture")
            (root / "skills").mkdir()
            link = root / "skills" / "fixture"
            link.symlink_to(skill, target_is_directory=True)
            with self.assertRaises(RuntimeError):
                s.contract(["scan", str(link), "--format", "json", "--no-llm"], root)

    def test_docker_profile(self):
        args = s.docker_args("fixture", pathlib.PurePosixPath("/fixture-stage"), pathlib.PurePosixPath("/fixture-packages"), "fixture")
        self.assertEqual(args[-5:], ["scan", "/stage/fixture", "--format", "json", "--no-llm"])
        for flag in ("--network=none", "--read-only", "--cap-drop=ALL", "--memory=1g"):
            self.assertIn(flag, args)
        self.assertEqual(args.count("--mount"), 2)
        with self.assertRaises(RuntimeError):
            s.docker_args("fixture", pathlib.PurePosixPath("/fixture"), pathlib.PurePosixPath("/fixture/packages"), None)

    def test_report_coverage(self):
        good = {"analysis_status": "complete", "missing_files": 0, "coverage_percent": 100}
        with mock.patch.object(s, "summary", return_value=good):
            self.assertEqual(s.checked_report(0, b"{}", {}), good)
        for bad in ({**good, "missing_files": 1}, {**good, "coverage_percent": 99},
                    {**good, "analysis_status": "partial"}):
            with mock.patch.object(s, "summary", return_value=bad), self.assertRaises(RuntimeError):
                s.checked_report(0, b"{}", {})

    def test_coverage_caveats_have_a_fixed_distinct_failure(self):
        report = {"analysis_status": "complete_with_caveats", "missing_files": 0,
                  "coverage_percent": 100}
        with mock.patch.object(s, "summary", return_value=report):
            with self.assertRaisesRegex(RuntimeError, "^INTEGRATED_SP_COVERAGE_CAVEATS$"):
                s.checked_report(0, b"{}", {})
        self.assertEqual(s.failure_code(RuntimeError("INTEGRATED_SP_COVERAGE_CAVEATS")),
                         "INTEGRATED_SP_COVERAGE_CAVEATS")

    def test_cleanup_timeout(self):
        with mock.patch.object(s, "invoke", side_effect=[(0, b""), TimeoutError(), (0, b"")]) as run:
            with self.assertRaises(TimeoutError):
                s.run_container(pathlib.PurePosixPath("/fixture-stage"), pathlib.PurePosixPath("/fixture-home"),
                                pathlib.PurePosixPath("/fixture-packages"), None)
            self.assertEqual(run.call_args_list[-1].args[0][:2], ["rm", "--force"])


if __name__ == "__main__":
    unittest.main()
