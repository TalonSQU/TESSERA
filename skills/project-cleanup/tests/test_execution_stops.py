"""Bounded diagnostics for refused cleanup operations."""
import contextlib
import errno
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import cleanup_executor as executor
import cleanup_plan as planner


class ExecutionStopTests(unittest.TestCase):
    def test_error_categories_do_not_claim_policy_cause(self):
        locked = OSError(errno.EACCES, "private path")
        locked.winerror = 32
        self.assertEqual(executor.failure_kind(locked), "SHARING_OR_LOCK_VIOLATION")
        self.assertEqual(executor.failure_kind(PermissionError(errno.EACCES, "private")), "ACCESS_DENIED")
        self.assertEqual(executor.failure_kind(OSError(errno.EXDEV, "private")), "FILESYSTEM_OPERATION_UNSUPPORTED")
        self.assertIsNone(executor.failure_kind(executor.ExecutionError("OBJECT_CHANGED")))

    @unittest.skipUnless(shutil.which('git'), 'Git unavailable')
    def test_stage_denial_preserves_source_without_retry(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "project"
            root.mkdir()
            env = {k: v for k, v in os.environ.items() if not k.upper().startswith('GIT_')}
            env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM='1', GIT_TERMINAL_PROMPT='0')
            subprocess.run(['git', '-C', str(root), 'init', '-q'], env=env, check=True, capture_output=True)
            (root / '.git' / 'info' / 'exclude').write_text('build/\n', encoding='utf-8')
            target = root / "build" / "cache.tmp"
            target.parent.mkdir()
            target.write_bytes(b"keep")
            capture = {"head-ref.txt": b"a" * 40 + b"\n", "head.z": b"", "index.z": b"",
                       "ignored.z": b"build/cache.tmp\0", "untracked.z": b""}
            plan = planner.plan(root, capture, dict(capture), [b"build"], True)
            plan_path = Path(folder) / "plan.json"
            plan_path.write_text(json.dumps(plan), encoding="utf-8")
            with patch.object(executor.os, "link", side_effect=PermissionError(errno.EACCES, "private")) as link:
                with self.assertRaises(executor.ExecutionError) as caught:
                    executor.stage(root, plan_path, "build/cache.tmp", "build/cache.tmp")
            self.assertEqual(caught.exception.failure_kind, "ACCESS_DENIED")
            self.assertEqual(link.call_count, 1)
            self.assertEqual(target.read_bytes(), b"keep")

    def test_cli_reports_recovery_without_raw_error(self):
        error = executor.ExecutionError("STAGE_NEEDS_RECOVERY", "ACCESS_DENIED")
        argv = ["cleanup_executor", "stage", "--root", "root", "--plan", "plan",
                "--relative-path", "file", "--confirm", "file"]
        output = io.StringIO()
        with patch.object(sys, "argv", argv), patch.object(executor, "stage", side_effect=error), contextlib.redirect_stdout(output):
            self.assertEqual(executor.main(), 2)
        result = json.loads(output.getvalue())
        self.assertEqual(result["failure_kind"], "ACCESS_DENIED")
        self.assertEqual(result["policy_cause"], "NOT_VERIFIED")
        self.assertTrue(result["recovery_required"])
        self.assertFalse(result["deletion_authorized"])

    def test_cli_filesystem_error_is_sanitized(self):
        argv = ["cleanup_executor", "restore", "--root", "root", "--operation-id", "a" * 32]
        output = io.StringIO()
        with patch.object(sys, "argv", argv), patch.object(executor, "restore", side_effect=PermissionError(errno.EACCES, "private")), contextlib.redirect_stdout(output):
            self.assertEqual(executor.main(), 2)
        result = json.loads(output.getvalue())
        self.assertEqual(result["failure_kind"], "ACCESS_DENIED")
        self.assertEqual(result["policy_cause"], "NOT_VERIFIED")
        self.assertNotIn("private", output.getvalue())
