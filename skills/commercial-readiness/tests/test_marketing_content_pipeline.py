import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
import os
import io
import shutil
from contextlib import redirect_stdout, redirect_stderr

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import marketing_content_pipeline as check


def digest(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def fixture():
    evidence = [{"claim": "price", "source": "catalog", "source_sha256": "a" * 64,
                 "verdict": "VERIFIED"}]
    events = [
        {"item": "card", "stage": "PREPARE", "at": "2026-12-28T10:00:00Z",
         "actor": "writer", "content_sha256": "b" * 64},
        {"item": "card", "stage": "VERIFY", "at": "2026-12-28T10:01:00Z",
         "actor": "reviewer", "content_sha256": "b" * 64, "evidence": evidence},
        {"item": "card", "stage": "APPROVE", "at": "2026-12-28T10:02:00Z",
         "actor": "owner", "content_sha256": "b" * 64, "decision": "APPROVED",
         "verification_sha256": None}]
    events[1]["prepare_sha256"] = digest(events[0])
    events[2]["verification_sha256"] = digest(events[1])
    events.append({"item": "card", "stage": "PUBLISH", "at": "2026-12-28T10:03:00Z",
                   "actor": "publisher", "content_sha256": "b" * 64,
                   "approval_sha256": digest(events[2])})
    return {"schema_version": 1, "as_of": "2026-12-28T11:00:00Z",
            "expected": [{"id": "card", "claims": ["price"]}],
            "reviewers": ["reviewer"], "approvers": ["owner"], "publishers": ["publisher"], "events": events}


class PipelineTests(unittest.TestCase):
    def test_documented_example_command_is_portable_and_never_overwrites(self):
        skill = Path(check.__file__).resolve().parents[1]
        commands = []
        for name in ("PIPELINE.md", "PIPELINE.en.md"):
            lines = (skill / "references" / name).read_text(encoding="utf-8").splitlines()
            command = next((line for line in lines if line.startswith('python -B -c "')), None)
            self.assertIsNotNone(command, "portable example command missing")
            commands.append(command.removeprefix('python -B -c "').removesuffix('"'))
        self.assertEqual(commands[0], commands[1])
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "scripts").mkdir()
            shutil.copyfile(check.__file__, root / "scripts" / "marketing_content_pipeline.py")
            command = [sys.executable, "-B", "-c", commands[0]]
            self.assertEqual(subprocess.run(command, cwd=root, capture_output=True).returncode, 0)
            example = root / "marketing_pipeline.json"
            original = example.read_bytes()
            self.assertEqual(check.evaluate(json.loads(original))['status'], 'COMPLETE_RECORDED')
            self.assertNotEqual(subprocess.run(command, cwd=root, capture_output=True).returncode, 0)
            self.assertEqual(example.read_bytes(), original)
            run = subprocess.run([sys.executable, "-B", str(root / "scripts" /
                                 "marketing_content_pipeline.py"), "--input", str(example)],
                                 cwd=root, capture_output=True)
            self.assertEqual(run.returncode, 0, run.stderr)

    def test_cli_example_is_portable_valid_json(self):
        run = subprocess.run([sys.executable, "-B", check.__file__, "--example"], capture_output=True)
        self.assertEqual((run.returncode, run.stderr), (0, b""))
        self.assertEqual(hashlib.sha256(run.stdout).hexdigest(),
                         "57b1683a03f5e425c8a2dda8450957072f3545459af494c683d44700402e7acf")
        self.assertEqual(check.evaluate(json.loads(run.stdout))["status"], "COMPLETE_RECORDED")

    def test_cli_rejects_replacement_during_open(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "input.json"
            other = Path(directory) / "other.json"
            path.write_text(json.dumps(fixture()), encoding="utf-8")
            other.write_text(json.dumps(fixture()), encoding="utf-8")
            original_open = check.open_file
            def replace_before_open(target):
                os.replace(other, path)
                return original_open(target)
            with mock.patch.object(sys, "argv", ["pipeline", "--input", str(path)]), \
                 mock.patch.object(check, "open_file", replace_before_open), \
                 redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                self.assertEqual(check.main(), 2)

    def test_prepare_actor_and_time_are_bound_to_verification(self):
        for field, value in (("actor", "other-writer"), ("at", "2026-12-28T10:00:30Z")):
            with self.subTest(field=field):
                data = fixture()
                data["events"][0][field] = value
                codes = {f["code"] for f in check.evaluate(data)["findings"]}
                self.assertIn("PREPARE_NOT_BOUND", codes)

    def test_missing_prepare_binding_blocks(self):
        data = fixture()
        data["events"][1]["prepare_sha256"] = None
        data["events"][2]["verification_sha256"] = digest(data["events"][1])
        data["events"][3]["approval_sha256"] = digest(data["events"][2])
        self.assertIn("PREPARE_NOT_BOUND", {f["code"] for f in check.evaluate(data)["findings"]})

    def test_symlink_input_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "input.json"
            link = Path(directory) / "link.json"
            path.write_bytes(b"data")
            try:
                link.symlink_to(path)
            except OSError as exc:
                self.skipTest(f"symlink unavailable: {exc}")
            with self.assertRaises((ValueError, OSError)):
                check.read_input(link)

    @unittest.skipIf(os.name == "nt", "POSIX open flags")
    def test_replaced_file_is_rejected_after_open(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "input.json"
            other = Path(directory) / "other.json"
            path.write_bytes(b"first")
            other.write_bytes(b"other")
            real_open = os.open
            def replace_before_open(name, flags):
                os.replace(other, path)
                return real_open(name, flags)
            with mock.patch.object(check.os, "open", side_effect=replace_before_open):
                with self.assertRaises((ValueError, OSError)):
                    check.read_input(path)

    @unittest.skipIf(os.name == "nt", "POSIX FIFO")
    def test_fifo_replacement_does_not_block(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "input.json"
            path.write_bytes(b"first")
            real_open = os.open
            def replace_before_open(name, flags):
                self.assertTrue(flags & os.O_NONBLOCK)
                path.unlink()
                os.mkfifo(path)
                return real_open(name, flags)
            with mock.patch.object(check.os, "open", side_effect=replace_before_open):
                with self.assertRaises((ValueError, OSError)):
                    check.read_input(path)

    def test_complete_record_is_not_publication_authority(self):
        result = check.evaluate(fixture())
        self.assertEqual(result["status"], "COMPLETE_RECORDED")
        self.assertFalse(result["publication_authorized"])
        self.assertEqual(result["source_authenticity"], "NOT_VERIFIED")

    def test_conflicting_source_digests_block(self):
        data = fixture()
        data["expected"][0]["claims"].append("stock")
        data["events"][1]["evidence"].append(
            {"claim": "stock", "source": "catalog", "source_sha256": "c" * 64,
             "verdict": "VERIFIED"})
        data["events"][2]["verification_sha256"] = digest(data["events"][1])
        data["events"][3]["approval_sha256"] = digest(data["events"][2])
        report = check.evaluate(data)
        self.assertEqual(report["status"], "INCOMPLETE_RECORDED")
        self.assertIn("SOURCE_CONFLICT", {f["code"] for f in report["findings"]})

    def test_missing_stages_and_claims_block(self):
        data = fixture()
        data["events"][1]["evidence"] = []
        data["events"].pop()
        report = check.evaluate(data)
        codes = {f["code"] for f in report["findings"]}
        self.assertTrue({"CLAIM_COVERAGE", "MISSING_STAGE", "VERIFICATION_NOT_BOUND"} <= codes)

    def test_changed_content_and_approval_are_not_bound(self):
        data = fixture()
        data["events"][2]["content_sha256"] = "d" * 64
        data["events"][3]["approval_sha256"] = "e" * 64
        codes = {f["code"] for f in check.evaluate(data)["findings"]}
        self.assertTrue({"CONTENT_NOT_BOUND", "APPROVAL_NOT_BOUND"} <= codes)

    def test_verification_actor_and_time_are_bound_to_approval(self):
        for field, value in (("actor", "other-reviewer"), ("at", "2026-12-28T10:01:30Z")):
            with self.subTest(field=field):
                data = fixture()
                data["reviewers"].append("other-reviewer")
                data["events"][1][field] = value
                codes = {f["code"] for f in check.evaluate(data)["findings"]}
                self.assertIn("VERIFICATION_NOT_BOUND", codes)

    def test_actor_verdict_and_order_are_checked(self):
        data = fixture()
        data["events"][1]["actor"] = "unlisted"
        data["events"][1]["evidence"][0]["verdict"] = "CONFLICT"
        data["events"][2]["decision"] = "REJECTED"
        data["events"][1], data["events"][2] = data["events"][2], data["events"][1]
        codes = {f["code"] for f in check.evaluate(data)["findings"]}
        self.assertTrue({"ACTOR_NOT_LISTED", "EVIDENCE_UNCONFIRMED",
                         "APPROVAL_MISSING", "STAGE_ORDER"} <= codes)

    def test_duplicate_and_future_events_rejected(self):
        data = fixture()
        data["events"].append(data["events"][0])
        with self.assertRaises(ValueError):
            check.evaluate(data)
        data = fixture()
        data["events"][0]["at"] = "2027-01-01T00:00:00Z"
        with self.assertRaises(ValueError):
            check.evaluate(data)

    def test_cli_exit_codes_and_duplicate_json_keys(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "pipeline.json"
            command = [sys.executable, "-B", check.__file__, "--input", str(path)]
            path.write_text(json.dumps(fixture()), encoding="utf-8")
            run = subprocess.run(command, capture_output=True, text=True)
            self.assertEqual(run.returncode, 0)
            self.assertFalse(json.loads(run.stdout)["publication_authorized"])
            data = fixture()
            data["events"] = []
            path.write_text(json.dumps(data), encoding="utf-8")
            self.assertEqual(subprocess.run(command, capture_output=True).returncode, 1)
            for content in ('{"x":1,"x":2}', " " * (check.LIMIT + 1)):
                path.write_text(content, encoding="utf-8")
                self.assertEqual(subprocess.run(command, capture_output=True).returncode, 2)


if __name__ == "__main__":
    unittest.main()
