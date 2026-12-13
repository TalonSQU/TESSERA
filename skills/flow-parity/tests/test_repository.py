"""Portable skill package and fixture checks adapted from upstream."""
import hashlib
import re
import sys
import unittest
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import flow_parity as fp


class RepositoryTests(unittest.TestCase):
    def test_skill_frontmatter(self):
        text = (ROOT / 'SKILL.md').read_text(encoding='utf-8')
        head = text.split('---\n', 2)[1]
        self.assertRegex(head, r'(?m)^name: flow-parity$')
        self.assertRegex(head, r'(?m)^license: MIT$')
        self.assertIn('description: >-', head)
        self.assertFalse((ROOT / 'references/SKILL.en.md').read_text(encoding='utf-8').startswith('---\n'))

    def test_references_exist(self):
        for path in (ROOT / 'references').glob('*.md'):
            if not path.name.endswith('.en.md'):
                translation = path.with_name(path.stem + '.en.md')
                self.assertTrue(translation.is_file(), path.name)
                self.assertIn('English', path.read_text(encoding='utf-8')[:1500])
                self.assertIn(path.name, translation.read_text(encoding='utf-8')[:1500])

    def test_required_bilingual_docs(self):
        for name in ('README', 'CHANGELOG'):
            self.assertTrue((ROOT / (name + '.md')).is_file())
            self.assertTrue((ROOT / (name + '.en.md')).is_file())
        self.assertEqual((ROOT / 'VERSION').read_text().strip(), '0.0.1')
        # Normalize checkout line endings, but verify the entire original MIT text.
        license_text = (ROOT / 'LICENSE.txt').read_text(encoding='utf-8')
        self.assertEqual(hashlib.sha256(license_text.encode('utf-8')).hexdigest(),
                         '5b0c008c5a1ea9f8a60820b1cfd73d32837f53160da1682be9ae7c1a55a3150c')

    def test_relative_markdown_links_stay_in_distributed_tree(self):
        packaged = {ROOT / n for n in ('SKILL.md', 'README.md', 'README.en.md', 'CHANGELOG.md', 'CHANGELOG.en.md', 'LICENSE.txt', 'VERSION')}
        packaged.update((ROOT / 'references').glob('*.md'))
        packaged.update((ROOT / 'scripts').glob('*.py'))
        for source in sorted(packaged):
            if source.suffix != '.md':
                continue
            for dest in re.findall(r'\]\(([^)\s]+)\)', source.read_text(encoding='utf-8')):
                parts = urlsplit(dest)
                if parts.scheme in ('http', 'https'):
                    continue
                self.assertFalse(parts.scheme or parts.netloc or parts.query)
                resolved = (source.parent / parts.path).resolve()
                self.assertIn(resolved, packaged, f'{source.name}: {dest}')

    def test_manifest_unhashable_flow_id(self):
        doc = fp.load(ROOT / 'tests/demo.json')
        doc['tests'][0]['flow_id'] = {'invalid': 'object'}
        self.assertTrue(any('unknown flow_id' in e for e in fp.validate(doc)))

    def test_synthetic_fixture_disclosed(self):
        doc = fp.load(ROOT / 'tests/demo.json')
        self.assertIn('DEMO ONLY', doc['project'])
        self.assertTrue((ROOT / doc['sources'][0]['locator']).is_file())
        self.assertFalse(fp.evaluate(doc)['release_authorized'])


if __name__ == '__main__':
    unittest.main()
