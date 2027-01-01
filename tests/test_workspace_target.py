import os
from pathlib import Path
import json
import hashlib
import io
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'skills/project-cleanup/scripts'))
import workspace_target as workspace
import cleanup_executor as executor


class WorkspaceTargetTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name)
        self.project = self.base / 'project'
        self.project.mkdir()
        self.local = self.project / '.tessera-local'
        self.local.mkdir()

    def test_new_target_is_read_only(self):
        target = workspace.inspect_target(self.project, 'review-1')
        self.assertEqual(target, self.local / 'review-1')
        self.assertFalse(target.exists())

    @unittest.skipUnless(shutil.which('git'), 'Git unavailable')
    def test_fake_nested_git_marker_does_not_authorize_overlap(self):
        env = {k: v for k, v in os.environ.items() if not k.upper().startswith('GIT_')}
        env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM='1')
        subprocess.run(['git', 'init', '-q', str(self.base)], env=env, check=True, capture_output=True)
        (self.project / '.git').mkdir()
        with self.assertRaises(ValueError):
            workspace.inspect_target(self.project, 'new')

    @unittest.skipUnless(shutil.which('git'), 'Git unavailable')
    def test_git_ignore_check_requires_ignored_untracked_directory(self):
        config = self.base / 'empty-config'
        config.write_bytes(b'')
        env = {k: v for k, v in os.environ.items() if not k.upper().startswith('GIT_')}
        env.update(GIT_CONFIG_GLOBAL=str(config), GIT_CONFIG_NOSYSTEM='1', GIT_TERMINAL_PROMPT='0')
        subprocess.run(['git', 'init', '-q', str(self.project)], env=env, check=True, capture_output=True)
        with self.assertRaisesRegex(ValueError, 'WORKSPACE_NOT_IGNORED'):
            workspace.verify_ignored(self.project, '.tessera-local')
        (self.project / '.gitignore').write_text('.tessera-local/\n', encoding='utf-8')
        self.assertEqual(workspace.verify_ignored(self.project, '.tessera-local'), 'VERIFIED_IGNORED')
        cli = subprocess.run([sys.executable, '-B', workspace.__file__, '--project', str(self.project),
                              '--name', 'new', '--verify-ignore'], capture_output=True, text=True)
        self.assertEqual((cli.returncode, json.loads(cli.stdout)['ignore_status']), (0, 'VERIFIED_IGNORED'))
        (self.local / 'keep.txt').write_bytes(b'preserve')
        subprocess.run(['git', '-C', str(self.project), 'add', '-f', '.tessera-local/keep.txt'],
                       env=env, check=True, capture_output=True)
        with self.assertRaisesRegex(ValueError, 'WORKSPACE_TRACKED_CONTENT'):
            workspace.verify_ignored(self.project, '.tessera-local')
        self.assertEqual((self.local / 'keep.txt').read_bytes(), b'preserve')

    def test_git_ignore_check_refuses_unverified_root_and_missing_git(self):
        with self.assertRaisesRegex(ValueError, 'WORKSPACE_GIT_ROOT_UNVERIFIED'):
            workspace.verify_ignored(self.project, '.tessera-local')
        (self.project / '.git').mkdir()
        with mock.patch.object(workspace.subprocess, 'run', side_effect=FileNotFoundError):
            with self.assertRaisesRegex(ValueError, 'WORKSPACE_GIT_CHECK_FAILED'):
                workspace.verify_ignored(self.project, '.tessera-local')

    def test_traversal_and_device_names_are_refused(self):
        for name in ('../outside', '/absolute', 'a/b', 'CON', 'NUL.txt', 'trailing.', ''):
            with self.subTest(name=name), self.assertRaises(ValueError):
                workspace.inspect_target(self.project, name)

    def test_existing_repository_and_browser_are_protected(self):
        for name, marker in (('repo', '.git'), ('browser', 'SingletonLock'), ('other', 'keep')):
            target = self.local / name
            target.mkdir()
            (target / marker).write_text('preserve', encoding='utf-8')
            with self.subTest(name=name), self.assertRaises(ValueError):
                workspace.inspect_target(self.project, name)
            self.assertEqual((target / marker).read_text(encoding='utf-8'), 'preserve')

    def test_existing_worktree_and_clone_are_never_available(self):
        worktree = self.local / 'worktree'
        worktree.mkdir()
        (worktree / '.git').write_text('gitdir: elsewhere', encoding='utf-8')
        clone = self.local / 'clone'
        (clone / '.git').mkdir(parents=True)
        for name, reason in (('worktree', 'WORKTREE_PROTECTED'), ('clone', 'REPOSITORY_PROTECTED')):
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, reason):
                workspace.inspect_target(self.project, name)

    def test_case_alias_and_parent_change_are_refused(self):
        (self.local / 'Existing').mkdir()
        (self.local / 'Ａlias').mkdir()
        with self.assertRaisesRegex(ValueError, 'WORKSPACE_EXISTS'):
            workspace.inspect_target(self.project, 'existing')
        with self.assertRaisesRegex(ValueError, 'WORKSPACE_EXISTS'):
            workspace.inspect_target(self.project, 'Alias')
        with mock.patch.object(workspace, 'directory_identity', side_effect=[(1, 1, 1), (1, 2, 1)]):
            with self.assertRaisesRegex(ValueError, 'WORKSPACE_PARENT_CHANGED'):
                workspace.inspect_target(self.project, 'new')
        self.assertFalse((self.local / 'new').exists())

    def test_workspace_parent_cannot_be_another_repository(self):
        (self.local / '.git').mkdir()
        with self.assertRaisesRegex(ValueError, 'WORKSPACE_PARENT_REPOSITORY'):
            workspace.inspect_target(self.project, 'new')

    def test_workspace_parent_cannot_be_a_browser_profile_or_inside_another_repo(self):
        (self.local / 'SingletonLock').write_bytes(b'preserve')
        with self.assertRaisesRegex(ValueError, 'BROWSER_PROFILE_PROTECTED'):
            workspace.inspect_target(self.project, 'new')
        external = self.base / 'external'
        external.mkdir()
        (external / 'Local State').write_bytes(b'preserve')
        child = external / 'child'
        child.mkdir()
        with self.assertRaisesRegex(ValueError, 'BROWSER_PROFILE_PROTECTED'):
            workspace.inspect_target(self.project, 'new', child)
        (external / 'Local State').unlink()
        (external / '.git').mkdir()
        with self.assertRaisesRegex(ValueError, 'WORKSPACE_PARENT_REPOSITORY'):
            workspace.inspect_target(self.project, 'new', child)

    def test_project_inside_browser_profile_or_another_repo_is_refused(self):
        (self.base / 'SingletonLock').write_bytes(b'preserve')
        with self.assertRaisesRegex(ValueError, 'BROWSER_PROFILE_PROTECTED'):
            workspace.inspect_target(self.project, 'new')
        (self.base / 'SingletonLock').unlink()
        (self.base / '.git').mkdir()
        with self.assertRaisesRegex(ValueError, 'WORKSPACE_PARENT_REPOSITORY'):
            workspace.inspect_target(self.project, 'new')

    @unittest.skipUnless(shutil.which('git'), 'Git unavailable')
    def test_explicit_project_with_own_git_root_can_be_nested(self):
        env = {k: v for k, v in os.environ.items() if not k.upper().startswith('GIT_')}
        env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM='1')
        for root in (self.base, self.project):
            subprocess.run(['git', 'init', '-q', str(root)], env=env, check=True, capture_output=True)
        self.assertEqual(workspace.inspect_target(self.project, 'new'), self.local / 'new')
        (self.base / 'SingletonLock').write_bytes(b'preserve')
        with self.assertRaisesRegex(ValueError, 'BROWSER_PROFILE_PROTECTED'):
            workspace.inspect_target(self.project, 'new')

    @unittest.skipUnless(shutil.which('git'), 'Git unavailable')
    def test_real_nested_worktree_can_verify_its_own_ignore(self):
        config = self.base / 'empty-config'
        config.write_bytes(b'')
        env = {k: v for k, v in os.environ.items() if not k.upper().startswith('GIT_')}
        env.update(GIT_CONFIG_GLOBAL=str(config), GIT_CONFIG_NOSYSTEM='1', GIT_TERMINAL_PROMPT='0')
        def git(*args):
            return subprocess.run(['git', *map(str, args)], env=env, check=True, capture_output=True)
        git('init', '-q', self.project)
        (self.project / '.gitignore').write_text('.tessera-local/\n', encoding='utf-8')
        git('-C', self.project, 'add', '.gitignore')
        git('-C', self.project, '-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid',
            'commit', '-q', '-m', 'fixture')
        nested = self.local / 'nested'
        git('-C', self.project, 'worktree', 'add', '-q', '--detach', nested, 'HEAD')
        (nested / '.tessera-local').mkdir()
        self.assertEqual(workspace.inspect_target(nested, 'new'), nested / '.tessera-local' / 'new')
        self.assertEqual(workspace.verify_ignored(nested, '.tessera-local'), 'VERIFIED_IGNORED')
        self.assertTrue((nested / '.git').is_file())

    def test_explicit_git_status_is_only_a_report(self):
        self.assertEqual(workspace.reported_git_status(b''), 'CLEAN_REPORTED')
        self.assertEqual(workspace.reported_git_status(b' M src/file.py\0?? new.txt\0'), 'DIRTY_REPORTED')
        self.assertEqual(workspace.reported_git_status(b'R  new.txt\0old.txt\0'), 'DIRTY_REPORTED')
        self.assertEqual(workspace.reported_git_status(b'broken'), 'UNKNOWN')
        self.assertEqual(workspace.reported_git_status(b'?? ../outside\0'), 'UNKNOWN')

    @unittest.skipUnless(shutil.which('git'), 'Git unavailable')
    def test_real_worktree_status_never_authorizes_reuse(self):
        clone, worktree = self.local / 'clone', self.local / 'worktree'
        config = self.base / 'empty-config'
        config.write_bytes(b'')
        env = {k: v for k, v in os.environ.items() if not k.upper().startswith('GIT_')}
        env.update(GIT_CONFIG_GLOBAL=str(config), GIT_CONFIG_NOSYSTEM='1', GIT_TERMINAL_PROMPT='0')
        def git(*args):
            return subprocess.check_output(['git', *map(str, args)], env=env, stderr=subprocess.DEVNULL)
        git('init', '-q', clone)
        git('-C', clone, '-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid',
            'commit', '-q', '--allow-empty', '-m', 'fixture')
        git('-C', clone, 'worktree', 'add', '-q', '--detach', worktree, 'HEAD')
        clean = git('-C', worktree, 'status', '--porcelain=v1', '-z', '--untracked-files=all')
        self.assertEqual(workspace.reported_git_status(clean), 'CLEAN_REPORTED')
        (worktree / 'keep.txt').write_text('preserve', encoding='utf-8')
        dirty = git('-C', worktree, 'status', '--porcelain=v1', '-z', '--untracked-files=all')
        self.assertEqual(workspace.reported_git_status(dirty), 'DIRTY_REPORTED')
        capture = self.base / 'status.bin'
        capture.write_bytes(dirty)
        cli = subprocess.run([sys.executable, '-B', workspace.__file__, '--project', str(self.project),
                              '--name', 'worktree', '--status-capture', str(capture)], capture_output=True, text=True)
        report = json.loads(cli.stdout)
        self.assertEqual((cli.returncode, report['reason'], report['reported_git_status']),
                         (1, 'WORKTREE_PROTECTED', 'DIRTY_REPORTED'))
        self.assertEqual(report['capture_binding'], 'NOT_VERIFIED')
        self.assertNotIn('keep.txt', cli.stdout)
        self.assertEqual((worktree / 'keep.txt').read_text(encoding='utf-8'), 'preserve')

    def test_redirected_parent_and_target_are_refused(self):
        outside = self.base / 'outside'
        outside.mkdir()
        try:
            (self.local / 'alias').symlink_to(outside, target_is_directory=True)
        except OSError:
            self.skipTest('symlinks unavailable')
        with self.assertRaises(ValueError):
            workspace.inspect_target(self.project, 'alias')
        self.local.rename(self.project / 'old')
        self.local.symlink_to(outside, target_is_directory=True)
        with self.assertRaises(ValueError):
            workspace.inspect_target(self.project, 'new')

    @unittest.skipUnless(os.name == 'nt', 'Windows junction fixture')
    def test_windows_junction_is_refused_without_touching_target(self):
        outside = self.base / 'outside'
        outside.mkdir()
        (outside / 'keep.txt').write_bytes(b'preserve')
        junction = self.local / 'alias'
        result = subprocess.run(['cmd', '/d', '/c', 'mklink', '/J', str(junction), str(outside)],
                                capture_output=True)
        if result.returncode:
            self.skipTest('junction creation unavailable')
        try:
            with self.assertRaisesRegex(ValueError, 'WORKSPACE_REDIRECTED'):
                workspace.inspect_target(self.project, 'alias')
            self.assertEqual((outside / 'keep.txt').read_bytes(), b'preserve')
        finally:
            os.rmdir(junction)

    def test_external_root_must_be_explicit_and_disjoint(self):
        external = self.base / 'external'
        external.mkdir()
        self.assertEqual(workspace.inspect_target(self.project, 'pilot', external), external / 'pilot')
        for root in (self.project, self.local, self.base, Path('relative')):
            with self.subTest(root=root), self.assertRaises(ValueError):
                workspace.inspect_target(self.project, 'pilot', root)

    def test_project_can_select_an_existing_ignored_directory(self):
        alternate = self.project / '.agent-work'
        alternate.mkdir()
        (self.project / '.env').mkdir()
        self.assertEqual(workspace.inspect_target(self.project, 'pilot', local_directory='.agent-work'),
                         alternate / 'pilot')
        for value in ('../outside', '.git', '.ssh', '.env', 'a/b'):
            with self.subTest(value=value), self.assertRaises(ValueError):
                workspace.inspect_target(self.project, 'pilot', local_directory=value)

    @unittest.skipUnless(shutil.which('git'), 'Git unavailable')
    def test_restore_untracked_fixture_preserves_source_and_refuses_conflicts(self):
        config = self.base / 'empty-config'
        config.write_bytes(b'')
        env = {k: v for k, v in os.environ.items() if not k.upper().startswith('GIT_')}
        env.update(GIT_CONFIG_GLOBAL=str(config), GIT_CONFIG_NOSYSTEM='1', GIT_TERMINAL_PROMPT='0')
        subprocess.run(['git', 'init', '-q', str(self.project)], check=True, capture_output=True, env=env)
        original = self.project / 'note.txt'
        original.write_bytes(b'original data')
        nested = self.project / 'nested'
        nested.mkdir()
        (nested / 'note.txt').write_bytes(b'nested data')
        (self.project / 'failure.txt').write_bytes(b'preserve failure source')
        (self.project / '.ｅｎｖ').write_bytes(b'protected fixture')
        capture = self.base / 'status.bin'
        capture.write_bytes(subprocess.check_output(
            ['git', '-C', str(self.project), 'status', '--porcelain=v1', '-z', '--untracked-files=all'], env=env))
        (self.project / '.workspace-recovery-fixture').write_bytes(b'TESSERA_DISPOSABLE_FIXTURE_V1\n')
        recovery = self.local / 'recovery'
        recovery.mkdir()
        (self.project / '.ｅｎｖ').rename(recovery / 'protected')
        protected_digest = hashlib.sha256((recovery / 'protected').read_bytes()).hexdigest()
        with self.assertRaisesRegex(ValueError, 'DESTINATION_PROTECTED'):
            executor.restore_untracked_fixture(self.project, capture, '.tessera-local/recovery/protected',
                '.ｅｎｖ', protected_digest, '.ｅｎｖ')
        self.assertFalse((self.project / '.ｅｎｖ').exists())
        source = recovery / 'payload'
        original.rename(source)
        (nested / 'note.txt').rename(recovery / 'payload2')
        (self.project / 'failure.txt').rename(recovery / 'payload3')
        digest = hashlib.sha256(source.read_bytes()).hexdigest()
        args = (self.project, capture, '.tessera-local/recovery/payload', 'note.txt', digest, 'note.txt')
        with self.assertRaisesRegex(ValueError, 'SOURCE_DIGEST_MISMATCH'):
            executor.restore_untracked_fixture(*args[:4], '0' * 64, args[5])
        self.assertFalse(original.exists())
        result = executor.restore_untracked_fixture(*args)
        self.assertEqual(result['status'], 'RESTORED_FIXTURE')
        self.assertEqual(original.read_bytes(), source.read_bytes())
        original.write_bytes(b'new user data')
        with self.assertRaises(ValueError):
            executor.restore_untracked_fixture(*args)
        self.assertEqual(original.read_bytes(), b'new user data')
        self.assertEqual(source.read_bytes(), b'original data')
        nested_digest = hashlib.sha256((recovery / 'payload2').read_bytes()).hexdigest()
        cli = subprocess.run([sys.executable, '-B', executor.__file__, 'restore-untracked-fixture',
            '--root', str(self.project), '--status-capture', str(capture),
            '--source', '.tessera-local/recovery/payload2', '--destination', 'nested/note.txt',
            '--sha256', nested_digest, '--confirm-fixture', 'nested/note.txt'], capture_output=True, text=True)
        self.assertEqual((cli.returncode, json.loads(cli.stdout)['status']), (0, 'RESTORED_FIXTURE'))
        self.assertEqual((nested / 'note.txt').read_bytes(), b'nested data')
        def interrupted(reader, writer, **kwargs):
            writer.write(reader.read(3))
            raise OSError('fixture interruption')
        failure_digest = hashlib.sha256((recovery / 'payload3').read_bytes()).hexdigest()
        with mock.patch.object(executor, 'copy_fixture_bytes', side_effect=interrupted):
            with self.assertRaisesRegex(ValueError, 'RESTORE_NEEDS_RECOVERY'):
                executor.restore_untracked_fixture(self.project, capture, '.tessera-local/recovery/payload3',
                    'failure.txt', failure_digest, 'failure.txt')
        self.assertEqual((recovery / 'payload3').read_bytes(), b'preserve failure source')
        self.assertEqual((self.project / 'failure.txt').read_bytes(), b'pre')

    def test_fixture_copy_is_bounded_when_source_grows(self):
        output = io.BytesIO()
        with self.assertRaisesRegex(ValueError, 'SOURCE_CHANGED'):
            executor.copy_fixture_bytes(io.BytesIO(b'abcd'), output, 3)
        self.assertEqual(output.getvalue(), b'abc')

    def test_restore_untracked_fixture_rejects_missing_marker_and_wrong_digest(self):
        with self.assertRaises(ValueError):
            executor.restore_untracked_fixture(self.project, self.base / 'missing',
                '.tessera-local/recovery/payload', 'note.txt', '0' * 64, 'note.txt')


if __name__ == '__main__':
    unittest.main()
