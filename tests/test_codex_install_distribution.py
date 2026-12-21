"""Public installation and distribution contracts for Codex."""
import io
import pathlib
import subprocess
import sys
import tempfile
import unittest
import zipfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))


class CodexDistributionTests(unittest.TestCase):
    def test_router_exposes_installation_intent_in_both_languages(self):
        router = ROOT / 'tools/integrations/codex/tessera'
        for path, phrase in ((router / 'SKILL.md', 'Установи TESSERA'),
                             (router / 'references/SKILL.en.md', 'Install TESSERA')):
            with self.subTest(path=path.name):
                body = path.read_text(encoding='utf-8')
                self.assertIn(phrase, body)
                self.assertIn('UPDATE.md', body)
                self.assertIn('CATALOG.json', body)

    def test_default_preview_selects_all_without_writing(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = pathlib.Path(tmp) / 'skills'
            result = subprocess.run([sys.executable, '-B', str(ROOT / 'tools/install_codex.py'),
                                     '--target-root', str(target)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('PLAN repository-workflow', result.stdout)
            self.assertIn('PLAN tessera', result.stdout)
            self.assertFalse(target.exists())

    def test_release_archive_contains_codex_installer_and_router(self):
        from build_catalog_package import package_bytes
        version = (ROOT / 'VERSION').read_text(encoding='utf-8').strip()
        with zipfile.ZipFile(io.BytesIO(package_bytes(ROOT, version, 'a' * 40))) as archive:
            prefix = 'TESSERA-' + version + '/'
            self.assertIn(prefix + 'tools/install_codex.py', archive.namelist())
            self.assertIn(prefix + 'tools/integrations/codex/tessera/SKILL.md', archive.namelist())


    def test_installed_catalog_matches_packaged_runtime_bytes(self):
        from build_catalog_package import package_bytes
        import json
        version = (ROOT / 'VERSION').read_text(encoding='utf-8').strip()
        names = {row['id'] for row in json.loads(
            (ROOT / 'CATALOG.json').read_text(encoding='utf-8'))['skills']}
        with zipfile.ZipFile(io.BytesIO(package_bytes(ROOT, version, 'a' * 40))) as archive:
            prefix = 'TESSERA-' + version + '/'
            with tempfile.TemporaryDirectory() as tmp:
                target = pathlib.Path(tmp) / 'skills'
                result = subprocess.run(
                    [sys.executable, '-B', str(ROOT / 'tools/install_codex.py'),
                     '--target-root', str(target), '--all', '--apply'],
                    capture_output=True, text=True, check=False)
                self.assertEqual(result.returncode, 0, result.stderr)
                for name in sorted(names):
                    expected = {entry[len(prefix + 'skills/' + name + '/'):]: archive.read(entry)
                                for entry in archive.namelist()
                                if entry.startswith(prefix + 'skills/' + name + '/')}
                    actual = {p.relative_to(target / name).as_posix(): p.read_bytes()
                              for p in (target / name).rglob('*') if p.is_file()}
                    self.assertTrue(expected, name)
                    self.assertEqual(actual, expected, name)
                self.assertEqual((target / 'tessera/SKILL.md').read_bytes(),
                                 archive.read(prefix + 'tools/integrations/codex/tessera/SKILL.md'))


    def test_router_covers_catalog_in_both_languages(self):
        import json
        import re
        catalog = json.loads((ROOT / 'CATALOG.json').read_text(encoding='utf-8'))
        expected = {row['id'] for row in catalog['skills']}
        router = ROOT / 'tools/integrations/codex/tessera'
        for path in (router / 'SKILL.md', router / 'references/SKILL.en.md'):
            with self.subTest(path=path.name):
                body = path.read_text(encoding='utf-8')
                rows = re.findall(r'(?m)^\|[^|\n]+\| ([a-z0-9]+(?:-[a-z0-9]+)*) \|$', body)
                self.assertEqual(len(rows), len(expected))
                self.assertEqual(set(rows), expected)


if __name__ == '__main__':
    unittest.main()
