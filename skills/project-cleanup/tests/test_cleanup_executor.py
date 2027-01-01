"""Disposable fixtures for the public cleanup executor CLI."""
import hashlib
import json
import os
import shutil
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import cleanup_plan as planner
import cleanup_executor as executor


def fixture_git(root, *args):
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith('GIT_')}
    env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM='1', GIT_TERMINAL_PROMPT='0')
    return subprocess.check_output(['git', '-C', str(root), *args], env=env, stderr=subprocess.DEVNULL)


def make_git_fixture(root):
    root.mkdir(parents=True)
    fixture_git(root, 'init', '-q')
    (root / '.git' / 'info' / 'exclude').write_text('build/\n', encoding='utf-8')


class CleanupExecutorTests(unittest.TestCase):
    def test_ignored_target_added_to_index_after_plan_is_protected(self):
        if not shutil.which('git'):
            self.skipTest('Git unavailable')
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / 'project'
            make_git_fixture(root)
            target = root / 'build' / 'cache.tmp'
            target.parent.mkdir()
            target.write_bytes(b'protected bytes')
            capture = {"head-ref.txt": b"a" * 40 + b"\n", "head.z": b"", "index.z": b"",
                       "ignored.z": b"build/cache.tmp\0", "untracked.z": b""}
            report = planner.plan(root, capture, dict(capture), [b'build'], True)
            plan_path = Path(folder) / 'plan.json'
            plan_path.write_text(json.dumps(report), encoding='utf-8')
            fixture_git(root, 'add', '-f', 'build/cache.tmp')
            with self.assertRaisesRegex(executor.ExecutionError, 'IGNORED'):
                executor.stage(root, plan_path, 'build/cache.tmp', 'build/cache.tmp')
            self.assertEqual(target.read_bytes(), b'protected bytes')
            self.assertFalse((root / '.cleanup-quarantine').exists())

    @unittest.skipUnless(shutil.which('git'), 'Git unavailable')
    def test_ignored_target_added_to_index_after_link_keeps_source(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / 'project'
            make_git_fixture(root)
            target = root / 'build' / 'cache.tmp'
            target.parent.mkdir()
            target.write_bytes(b'protected bytes')
            capture = {"head-ref.txt": b"a" * 40 + b"\n", "head.z": b"", "index.z": b"",
                       "ignored.z": b"build/cache.tmp\0", "untracked.z": b""}
            report = planner.plan(root, capture, dict(capture), [b'build'], True)
            plan_path = Path(folder) / 'plan.json'
            plan_path.write_text(json.dumps(report), encoding='utf-8')
            real_link = os.link
            def track_after_link(source, destination, **kwargs):
                real_link(source, destination, **kwargs)
                fixture_git(root, 'add', '-f', 'build/cache.tmp')
            with patch.object(executor.os, 'link', side_effect=track_after_link):
                with self.assertRaisesRegex(executor.ExecutionError, 'STAGE_NEEDS_RECOVERY'):
                    executor.stage(root, plan_path, 'build/cache.tmp', 'build/cache.tmp')
            self.assertEqual(target.read_bytes(), b'protected bytes')
            payload = next((root / '.cleanup-quarantine').glob('*/payload'))
            self.assertEqual(payload.read_bytes(), b'protected bytes')
            executor.restore(root, payload.parent.name)
            self.assertEqual(target.read_bytes(), b'protected bytes')

    @unittest.skipUnless(shutil.which("git"), "Git unavailable")
    def test_explicit_untracked_review_stage_and_recover(self):
        with tempfile.TemporaryDirectory() as folder:
            base, root = Path(folder), Path(folder) / "project"
            root.mkdir()
            config = base / "empty-config"
            config.write_bytes(b"")
            env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
            env.update(GIT_CONFIG_GLOBAL=str(config), GIT_CONFIG_NOSYSTEM="1", GIT_TERMINAL_PROMPT="0")
            def git(*args):
                return subprocess.check_output(["git", "-C", str(root), *args], env=env, stderr=subprocess.DEVNULL)
            git("init", "-q")
            (root / ".gitignore").write_text(".cleanup-quarantine/\n", encoding="utf-8")
            git("add", ".gitignore")
            git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid", "commit", "-q", "-m", "fixture")
            target = root / "tmp" / "cache.tmp"
            target.parent.mkdir()
            target.write_bytes(b"unique fixture bytes")
            capture = dict(zip(planner.NAMES, (git("rev-parse", "HEAD"), git("ls-tree", "-r", "-z", "HEAD"),
                git("ls-files", "-s", "-z"), git("ls-files", "--others", "--ignored", "--exclude-standard", "-z"),
                git("ls-files", "--others", "--exclude-standard", "-z")), strict=True))
            default = planner.plan(root, capture, dict(capture), [b"tmp"], True)
            self.assertEqual(default["private_review"], [])
            report = planner.plan(root, capture, dict(capture), [b"tmp"], True, include_untracked=True)
            self.assertEqual(report["private_review"][0]["source_state"], "UNTRACKED")
            plan_path = base / "plan.json"
            plan_path.write_text(json.dumps(report), encoding="utf-8")
            real_unlink = Path.unlink
            def interrupted(path, *args, **kwargs):
                if path == target:
                    raise OSError("fixture interruption")
                return real_unlink(path, *args, **kwargs)
            with patch.object(Path, "unlink", interrupted):
                with self.assertRaisesRegex(executor.ExecutionError, "STAGE_NEEDS_RECOVERY"):
                    executor.stage(root, plan_path, "tmp/cache.tmp", "tmp/cache.tmp")
            payload = next((root / ".cleanup-quarantine").glob("*/payload"))
            self.assertEqual(payload.read_bytes(), b"unique fixture bytes")
            executor.restore(root, payload.parent.name)
            report = planner.plan(root, capture, dict(capture), [b"tmp"], True, include_untracked=True)
            plan_path.write_text(json.dumps(report), encoding="utf-8")
            staged = executor.stage(root, plan_path, "tmp/cache.tmp", "tmp/cache.tmp")
            self.assertFalse(target.exists())
            executor.restore(root, staged["operation_id"])
            self.assertEqual(target.read_bytes(), b"unique fixture bytes")
            git("add", "tmp/cache.tmp")
            with self.assertRaisesRegex(executor.ExecutionError, "UNTRACKED"):
                executor.stage(root, plan_path, "tmp/cache.tmp", "tmp/cache.tmp")
            self.assertEqual(target.read_bytes(), b"unique fixture bytes")

    def test_interrupted_stage_with_two_links_is_recoverable(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "project"
            make_git_fixture(root)
            target = root / "build" / "cache.tmp"
            target.parent.mkdir()
            original = b"synthetic cache bytes"
            target.write_bytes(original)
            before_size = target.stat().st_size
            before_digest = hashlib.sha256(original).hexdigest()
            capture = {"head-ref.txt": b"a" * 40 + b"\n", "head.z": b"", "index.z": b"",
                       "ignored.z": b"build/cache.tmp\0", "untracked.z": b""}
            plan = planner.plan(root, capture, dict(capture), [b"build"], True)
            plan_path = Path(folder) / "plan.json"
            plan_path.write_text(json.dumps(plan), encoding="utf-8")
            real_unlink = Path.unlink

            def interrupt_source_unlink(path, *args, **kwargs):
                if path == target:
                    raise OSError("synthetic interruption")
                return real_unlink(path, *args, **kwargs)

            with patch.object(Path, "unlink", interrupt_source_unlink):
                with self.assertRaisesRegex(executor.ExecutionError, "STAGE_NEEDS_RECOVERY"):
                    executor.stage(root, plan_path, "build/cache.tmp", "build/cache.tmp")

            payloads = list((root / ".cleanup-quarantine").glob("*/payload"))
            self.assertEqual(len(payloads), 1)
            payload = payloads[0]
            self.assertEqual(target.read_bytes(), original)
            self.assertEqual(payload.read_bytes(), original)
            self.assertEqual(target.stat().st_ino, payload.stat().st_ino)
            restored = executor.restore(root, payload.parent.name)
            self.assertEqual(restored["status"], "RESTORED")
            self.assertEqual(target.read_bytes(), original)
            self.assertFalse(payload.exists())

    def test_stage_never_replaces_quarantine_payload_created_after_precheck(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "project"
            make_git_fixture(root)
            target = root / "build" / "cache.tmp"
            target.parent.mkdir()
            original = b"planned cache bytes"
            collision = b"concurrent quarantine data"
            target.write_bytes(original)
            capture = {"head-ref.txt": b"a" * 40 + b"\n", "head.z": b"", "index.z": b"",
                       "ignored.z": b"build/cache.tmp\0", "untracked.z": b""}
            plan = planner.plan(root, capture, dict(capture), [b"build"], True)
            plan_path = Path(folder) / "plan.json"
            plan_path.write_text(json.dumps(plan), encoding="utf-8")
            operation_id = "a" * 32
            operation_dir = root / ".cleanup-quarantine" / operation_id
            payload = operation_dir / "payload"
            real_link = executor.os.link

            def create_collision_then_link(source, destination, **kwargs):
                payload.write_bytes(collision)
                real_link(source, destination, **kwargs)

            with patch.object(executor.uuid, "uuid4", return_value=SimpleNamespace(hex=operation_id)), \
                    patch.object(executor.os, "link", side_effect=create_collision_then_link):
                with self.assertRaises(executor.ExecutionError):
                    executor.stage(root, plan_path, "build/cache.tmp", "build/cache.tmp")

            self.assertEqual(target.read_bytes(), original)
            self.assertEqual(payload.read_bytes(), collision)

    def test_interrupted_restore_with_two_links_is_recoverable(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "project"
            make_git_fixture(root)
            target = root / "build" / "cache.tmp"
            target.parent.mkdir()
            original = b"synthetic cache bytes"
            target.write_bytes(original)
            sha = b"a" * 40
            capture = {"head-ref.txt": sha + b"\n", "head.z": b"", "index.z": b"",
                       "ignored.z": b"build/cache.tmp\0", "untracked.z": b""}
            plan = planner.plan(root, capture, dict(capture), [b"build"], True)
            plan_path = Path(folder) / "plan.json"
            plan_path.write_text(json.dumps(plan), encoding="utf-8")
            staged = executor.stage(root, plan_path, "build/cache.tmp", "build/cache.tmp")
            payload = root / ".cleanup-quarantine" / staged["operation_id"] / "payload"
            real_unlink = Path.unlink

            def interrupt_payload_unlink(path, *args, **kwargs):
                if path == payload:
                    raise OSError("synthetic interruption")
                return real_unlink(path, *args, **kwargs)

            with patch.object(Path, "unlink", interrupt_payload_unlink):
                with self.assertRaises(executor.ExecutionError):
                    executor.restore(root, staged["operation_id"])

            self.assertEqual(target.read_bytes(), original)
            self.assertEqual(payload.read_bytes(), original)
            self.assertEqual(target.stat().st_ino, payload.stat().st_ino)
            restored = executor.restore(root, staged["operation_id"])
            self.assertEqual(restored["status"], "RESTORED")
            self.assertEqual(target.read_bytes(), original)
            self.assertFalse(payload.exists())

    def test_restore_does_not_overwrite_destination_created_during_move(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "project"
            make_git_fixture(root)
            target = root / "build" / "cache.tmp"
            target.parent.mkdir()
            original = b"synthetic cache bytes"
            target.write_bytes(original)
            sha = b"a" * 40
            capture = {
                "head-ref.txt": sha + b"\n",
                "head.z": b"",
                "index.z": b"",
                "ignored.z": b"build/cache.tmp\0",
                "untracked.z": b"",
            }
            plan = planner.plan(root, capture, dict(capture), [b"build"], True)
            plan_path = Path(folder) / "plan.json"
            plan_path.write_text(json.dumps(plan), encoding="utf-8")
            staged = executor.stage(root, plan_path, "build/cache.tmp", "build/cache.tmp")
            self.assertEqual(staged["status"], "STAGED")
            payload = root / ".cleanup-quarantine" / staged["operation_id"] / "payload"
            concurrent = b"concurrent destination data"
            real_link = executor.os.link

            def create_destination_then_link(source, destination, **kwargs):
                if Path(source) == payload and Path(destination) == target:
                    target.write_bytes(concurrent)
                return real_link(source, destination, **kwargs)

            with patch.object(executor.os, "link", side_effect=create_destination_then_link):
                with self.assertRaises(executor.ExecutionError):
                    executor.restore(root, staged["operation_id"])

            self.assertEqual(target.read_bytes(), concurrent)
            self.assertEqual(payload.read_bytes(), original)

    def test_owner_confirmed_file_can_be_staged_and_restored_without_overwrite(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "project"
            make_git_fixture(root)
            target = root / "build" / "cache.tmp"
            target.parent.mkdir()
            original = b"synthetic cache bytes"
            target.write_bytes(original)
            before_size = len(original)
            before_digest = hashlib.sha256(original).hexdigest()
            sha = b"a" * 40
            capture = {
                "head-ref.txt": sha + b"\n",
                "head.z": b"",
                "index.z": b"",
                "ignored.z": b"build/cache.tmp\0",
                "untracked.z": b"",
            }
            plan = planner.plan(root, capture, dict(capture), [b"build"], True)
            plan_path = Path(folder) / "plan.json"
            plan_path.write_text(json.dumps(plan), encoding="utf-8")

            staged = subprocess.run(
                [sys.executable, "-B", str(SCRIPTS / "cleanup_executor.py"),
                 "stage", "--root", str(root), "--plan", str(plan_path),
                 "--relative-path", "build/cache.tmp", "--confirm", "build/cache.tmp"],
                capture_output=True, text=True, timeout=15, check=False,
            )
            self.assertEqual(staged.returncode, 0, staged.stdout + staged.stderr)
            staged_result = json.loads(staged.stdout)
            self.assertEqual(staged_result["status"], "STAGED")
            self.assertEqual(staged_result["logical_bytes"], before_size)
            self.assertEqual(staged_result["file_sha256"], before_digest)
            self.assertFalse(staged_result["deletion_authorized"])
            self.assertIsNone(staged_result["physical_reclaimable_bytes"])
            self.assertFalse(target.exists())
            operation_id = staged_result["operation_id"]
            payload = root / ".cleanup-quarantine" / operation_id / "payload"
            self.assertEqual(payload.stat().st_size, before_size)
            self.assertEqual(payload.read_bytes(), original)

            target.write_bytes(b"new destination data")
            collision = subprocess.run(
                [sys.executable, "-B", str(SCRIPTS / "cleanup_executor.py"),
                 "restore", "--root", str(root), "--operation-id", operation_id],
                capture_output=True, text=True, timeout=15, check=False,
            )
            self.assertEqual(collision.returncode, 2)
            self.assertEqual(target.read_bytes(), b"new destination data")
            self.assertTrue((root / ".cleanup-quarantine" / operation_id / "payload").is_file())
            target.unlink()

            restored = subprocess.run(
                [sys.executable, "-B", str(SCRIPTS / "cleanup_executor.py"),
                 "restore", "--root", str(root), "--operation-id", operation_id],
                capture_output=True, text=True, timeout=15, check=False,
            )
            self.assertEqual(restored.returncode, 0, restored.stdout + restored.stderr)
            self.assertEqual(json.loads(restored.stdout)["status"], "RESTORED")
            self.assertEqual(target.stat().st_size, before_size)
            self.assertEqual(hashlib.sha256(target.read_bytes()).hexdigest(), before_digest)
            self.assertEqual(target.read_bytes(), original)

    def test_file_changed_after_plan_is_not_staged(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "project"
            make_git_fixture(root)
            target = root / "build" / "cache.tmp"
            target.parent.mkdir()
            target.write_bytes(b"planned bytes")
            sha = b"a" * 40
            capture = {
                "head-ref.txt": sha + b"\n",
                "head.z": b"",
                "index.z": b"",
                "ignored.z": b"build/cache.tmp\0",
                "untracked.z": b"",
            }
            plan = planner.plan(root, capture, dict(capture), [b"build"], True)
            plan_path = Path(folder) / "plan.json"
            plan_path.write_text(json.dumps(plan), encoding="utf-8")
            target.write_bytes(b"changed bytes with a different size")

            staged = subprocess.run(
                [sys.executable, "-B", str(SCRIPTS / "cleanup_executor.py"),
                 "stage", "--root", str(root), "--plan", str(plan_path),
                 "--relative-path", "build/cache.tmp", "--confirm", "build/cache.tmp"],
                capture_output=True, text=True, timeout=15, check=False,
            )
            self.assertEqual(staged.returncode, 2)
            self.assertEqual(target.read_bytes(), b"changed bytes with a different size")
            self.assertFalse((root / ".cleanup-quarantine").exists())


if __name__ == "__main__":
    unittest.main()
