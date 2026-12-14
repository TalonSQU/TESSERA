"""Synthetic offline contract regressions; no external effects."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import task_contract as c

EXAMPLE = (ROOT / 'examples' / 'complete-task.md').read_bytes()


class ContractTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.folder = Path(self.tmp.name)
        self.file = self.folder / 'Задача с пробелами.md'
        self.file.write_bytes(EXAMPLE)

    def cli(self, *args):
        return subprocess.run([sys.executable, '-B', str(ROOT / 'scripts' / 'task_contract.py'),
                               *map(str, args)], capture_output=True, encoding='utf-8', timeout=5)

    def reject(self, raw, code=None):
        with self.assertRaisesRegex(c.Refusal, code or 'CONTRACT_'):
            c.parse(raw)

    def test_exact_upstream_example(self):
        self.assertEqual(hashlib.sha1(b'blob '+str(len(EXAMPLE)).encode()+b'\0'+EXAMPLE, usedforsecurity=False).hexdigest(),
                         '4d48a135e081531beff22384e0374e99532d738b')
        self.assertEqual(tuple(c.parse(EXAMPLE)), c.FIELDS)

    def test_report_not_authority(self):
        report = c.report(EXAMPLE)
        self.assertEqual(report['status'], 'STRUCTURE_VALID')
        self.assertFalse(report['authorization_granted'])
        self.assertEqual(report['semantic_acceptance'], 'NOT_VERIFIED')
        self.assertEqual(report['execution'], 'NOT_RUN')
        self.assertEqual(report['input_sha256'], hashlib.sha256(EXAMPLE).hexdigest())
        self.assertNotIn(c.parse(EXAMPLE)['GOAL'], json.dumps(report, ensure_ascii=False))

    def test_template_incomplete_and_no_write(self):
        before = set(self.folder.iterdir())
        result = self.cli('template')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.reject(result.stdout.encode(), 'PLACEHOLDER')
        self.assertEqual(set(self.folder.iterdir()), before)

    def test_compile_preserves_each_field(self):
        text = c.compile_contract(EXAMPLE)
        for k, v in c.parse(EXAMPLE).items():
            self.assertIn('## '+k+'\n'+v, text)
        self.assertIn('grants no permission', text)

    def test_crlf_and_bom(self):
        self.assertEqual(c.parse(b'\xef\xbb\xbf'+EXAMPLE.replace(b'\n', b'\r\n')), c.parse(EXAMPLE))

    def test_fenced_contract(self):
        self.reject(b'```markdown\n'+EXAMPLE+b'```\n', 'TITLE')
        self.reject(EXAMPLE.replace(b'## GOAL\n', b'## GOAL\n```\n'), 'BODY_FORMAT')
        self.reject(EXAMPLE+b'~~~\n', 'BODY_FORMAT')

    def test_unknown_heading(self):
        self.reject(EXAMPLE+b'\n## unexpected lower case\nfixture\n', 'HEADING')
        self.reject(EXAMPLE+b'\n### OTHER\nfixture\n', 'BODY_FORMAT')

    def test_duplicate_heading(self):
        self.reject(EXAMPLE+b'\n## GOAL\nfixture\n', 'HEADING')

    def test_missing_and_order(self):
        self.reject(EXAMPLE.replace(b'## GOAL\n', b'## SCOPE\n'), 'HEADING')
        self.reject(EXAMPLE.split(b'## REPORT')[0], 'FIELDS')

    def test_empty_field(self):
        a, b = EXAMPLE.split(b'## GOAL\n', 1)
        self.reject(a+b'## GOAL\n\n## SCOPE'+b.split(b'## SCOPE', 1)[1], 'EMPTY')

    def test_placeholder(self):
        for value in (b'TODO', b'todo:', b'line TODO later'):
            self.reject(EXAMPLE+b'\n'+value+b'\n', 'PLACEHOLDER')

    def test_control_and_invisible(self):
        for value in ('\x00', '\x1b', '\u202e', '\u2028', '\u200b', '\r', '\t'):
            self.reject(EXAMPLE+value.encode(), 'CONTROL')

    def test_block_formats_and_preamble(self):
        for value in (b'    ## FAKE', b'> quoted', b'<div>', b'---', b'===', b'***', b'=', b'-'):
            self.reject(EXAMPLE+b'\n'+value+b'\n', 'BODY_FORMAT')
        self.reject(EXAMPLE.replace(b'## GOAL', b'loose text\n## GOAL',1), 'PREAMBLE')

    def test_size_and_line_bounds(self):
        self.reject(b'', 'SIZE')
        self.reject(b'a'*(c.MAX_BYTES+1), 'SIZE')
        self.reject(EXAMPLE+b'a'*(c.MAX_LINE+1), 'LINE_LIMIT')

    def test_unicode_cli_explicit_decode(self):
        result = self.cli('check', self.file)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)['fields'], 11)
        result = self.cli('compile', self.file)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(c.parse(EXAMPLE)['GOAL'], result.stdout)
        self.assertEqual(self.file.read_bytes(), EXAMPLE)

    def test_missing_and_invalid_utf8_no_raw_path(self):
        for path in (self.folder/'private-path', self.file):
            if path == self.file:
                path.write_bytes(b'\xff')
            result = self.cli('check', path)
            self.assertEqual(result.returncode, 2)
            self.assertEqual(result.stderr.strip(), 'CONTRACT_INPUT_INVALID')
            self.assertNotIn(str(path), result.stderr)
            self.assertEqual(result.stdout, '')

    def test_file_size(self):
        for raw in (b'', b'x'*(c.MAX_BYTES+1)):
            self.file.write_bytes(raw)
            with self.assertRaisesRegex(c.Refusal, 'CONTRACT_FILE'):
                c.read_contract(self.file)

    def test_directory_refused(self):
        with self.assertRaisesRegex(c.Refusal, 'CONTRACT_FILE'):
            c.read_contract(self.folder)

    def test_final_symlink_refused(self):
        link = self.folder/'link.md'
        try: link.symlink_to(self.file)
        except (OSError, NotImplementedError): self.skipTest('symlinks unavailable')
        with self.assertRaisesRegex(c.Refusal, 'CONTRACT_FILE'):
            c.read_contract(link)

    def test_parent_symlink_refused(self):
        real = self.folder/'real'; real.mkdir()
        (real/'task.md').write_bytes(EXAMPLE)
        link = self.folder/'link'
        try: link.symlink_to(real, target_is_directory=True)
        except (OSError, NotImplementedError): self.skipTest('symlinks unavailable')
        with self.assertRaisesRegex(c.Refusal, 'CONTRACT_PARENT'):
            c.read_contract(link/'task.md')

    def test_hardlink_refused(self):
        link = self.folder/'link.md'
        try: os.link(self.file, link)
        except (OSError, NotImplementedError): self.skipTest('hardlinks unavailable')
        for p in (link, self.file):
            with self.assertRaisesRegex(c.Refusal, 'CONTRACT_FILE'):
                c.read_contract(p)

    @unittest.skipUnless(hasattr(os, 'mkfifo'), 'FIFO unavailable')
    def test_fifo_refused_without_hang(self):
        fifo = self.folder/'fifo'; os.mkfifo(fifo)
        result = self.cli('check', fifo)
        self.assertEqual(result.returncode, 2)
        self.assertIn('CONTRACT_FILE', result.stderr)

    def test_dotdot_and_device(self):
        for p in (self.folder/'..'/'outside.md', self.folder/'NUL.txt', self.folder/'CON .md'):
            with self.assertRaisesRegex(c.Refusal, 'CONTRACT_PATH'):
                c.checked_path(p)

    def test_invalid_title(self):
        for title in (b'# TASK: ', b'# TASK: TODO', b'# OTHER: title', b'# TASK: '+b'x'*151):
            self.reject(title+b'\n'+EXAMPLE.split(b'\n', 1)[1], 'TITLE')

    def test_bad_path_anchor(self):
        from pathlib import PureWindowsPath
        for value in (r'C:task.md', r'\task.md', r'\\server\share\task.md', r'\\?\C:\task.md'):
            with mock.patch.object(c, 'Path', PureWindowsPath):
                with self.assertRaisesRegex(c.Refusal, 'CONTRACT_PATH'):
                    c.checked_path(value)

    def test_change_during_open_refused(self):
        real_open = os.open
        def modified(path, flags):
            self.file.write_bytes(EXAMPLE+b'x')
            return real_open(path, flags)
        with mock.patch.object(c.os, 'open', side_effect=modified):
            with self.assertRaisesRegex(c.Refusal, 'CONTRACT_CHANGED'):
                c.read_contract(self.file)

    def test_invalid_compile_does_not_emit_content(self):
        self.file.write_bytes(EXAMPLE+b'\nTODO\n')
        result = self.cli('compile', self.file)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, '')
        self.assertEqual(result.stderr.strip(), 'CONTRACT_PLACEHOLDER')


if __name__ == '__main__':
    unittest.main()
