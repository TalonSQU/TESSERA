"""Fresh Codex installation in disposable directories only."""
import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]


class CodexInstallTests(unittest.TestCase):
    def invoke(self, target, *args):
        return subprocess.run(
            [sys.executable, '-B', str(ROOT / 'tools/install_codex.py'),
             '--target-root', str(target), *args],
            capture_output=True, text=True, encoding='utf-8', check=False,
        )

    def test_preview_install_and_repeat(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = pathlib.Path(tmp) / 'skills'
            preview = self.invoke(target, '--skill', 'repository-workflow')
            self.assertEqual(preview.returncode, 0, preview.stderr)
            self.assertFalse(target.exists())
            result = self.invoke(target, '--skill', 'repository-workflow', '--apply')
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue((target / 'tessera' / 'SKILL.md').is_file())
            self.assertTrue((target / 'repository-workflow' / 'SKILL.md').is_file())
            again = self.invoke(target, '--skill', 'repository-workflow', '--apply')
            self.assertEqual(again.returncode, 0, again.stderr)
            self.assertIn('SKIP', again.stdout)

    def test_preserves_modified_and_unrelated_skills(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = pathlib.Path(tmp) / 'skills'
            existing = target / 'repository-workflow'
            existing.mkdir(parents=True)
            (existing / 'SKILL.md').write_text('local changes', encoding='utf-8')
            unrelated = target / 'other.txt'
            unrelated.write_text('keep', encoding='utf-8')
            result = self.invoke(target, '--skill', 'repository-workflow', '--apply')
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual((existing / 'SKILL.md').read_text(encoding='utf-8'), 'local changes')
            self.assertEqual(unrelated.read_text(encoding='utf-8'), 'keep')
            self.assertFalse((target / 'tessera').exists())

    def test_unknown_selection_writes_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = pathlib.Path(tmp) / 'skills'
            result = self.invoke(target, '--skill', '../escape', '--apply')
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(target.exists())


if __name__ == '__main__':
    unittest.main()
