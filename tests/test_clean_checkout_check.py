import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / 'skills/project-audit/scripts/clean_checkout_check.py'


class CleanCheckoutCheckTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.repo = Path(self.tmp.name) / 'source'
        self.repo.mkdir()
        self.git('init')
        self.git('config', 'user.name', 'Test')
        self.git('config', 'user.email', 'test@example.invalid')
        (self.repo / '.gitattributes').write_bytes(b'asset.js -text\n')
        (self.repo / 'asset.js').write_bytes(b'hello\n')
        self.git('add', '.')
        self.git('commit', '-m', 'fixture')
        self.sha = self.git('rev-parse', 'HEAD').strip()

    def git(self, *args):
        return subprocess.check_output(['git', *args], cwd=self.repo, stderr=subprocess.DEVNULL, text=True)

    def run_check(self, command):
        p = subprocess.run([sys.executable, '-B', str(SCRIPT), '--repo', str(self.repo),
                            '--revision', self.sha, '--', *command], capture_output=True, text=True)
        return p.returncode, json.loads(p.stdout)

    def test_runs_in_clean_checkout_without_changing_source(self):
        code, result = self.run_check([sys.executable, '-c', "from pathlib import Path; assert Path('asset.js').read_bytes() == b'hello\\n'; Path('extra').write_text('x')"])
        self.assertEqual((code, result['status'], result['command_exit']), (0, 'PASS', 0))
        self.assertFalse((self.repo / 'extra').exists())

    def test_dirty_source_is_blocked_without_running_command(self):
        (self.repo / 'asset.js').write_bytes(b'changed')
        code, result = self.run_check([sys.executable, '-c', 'raise SystemExit(99)'])
        self.assertEqual((code, result['reason']), (2, 'SOURCE_DIRTY'))
        self.assertEqual((self.repo / 'asset.js').read_bytes(), b'changed')

    def test_failed_check_preserves_exit_code(self):
        code, result = self.run_check([sys.executable, '-c', 'raise SystemExit(7)'])
        self.assertEqual((code, result['status'], result['command_exit']), (1, 'CHECK_FAILED', 7))

    def test_checkout_honors_git_line_ending_rules(self):
        (self.repo / '.gitattributes').write_bytes(b'asset.js text eol=crlf\n')
        self.git('add', '.gitattributes', 'asset.js')
        self.git('commit', '-m', 'line endings')
        self.sha = self.git('rev-parse', 'HEAD').strip()
        code, result = self.run_check([sys.executable, '-c', "from pathlib import Path; assert Path('asset.js').read_bytes() == b'hello\\r\\n'"])
        self.assertEqual((code, result['status']), (0, 'PASS'))

    def test_stale_generated_hash_fails(self):
        code, result = self.run_check([sys.executable, '-c', "import hashlib; from pathlib import Path; assert hashlib.sha256(Path('asset.js').read_bytes()).hexdigest() == 'stale'"])
        self.assertEqual((code, result['status']), (1, 'CHECK_FAILED'))
