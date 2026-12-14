"""Exercise both bundled examples and the portable CLI layout on an isolated fixture."""
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from test_asset_pack import png

ROOT = Path(__file__).resolve().parents[1]


class AssetPackIntegrationTests(unittest.TestCase):
    def test_examples_and_cli(self):
        docs = [ROOT / 'references' / name for name in ('ASSET_PACK.md', 'ASSET_PACK.en.md')]
        examples = [json.loads(re.search(r'```json\n(.*?)\n```', p.read_text(encoding='utf-8'), re.S).group(1)) for p in docs]
        self.assertEqual(examples[0], examples[1])
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            scope = root / 'scope.json'
            scope.write_text(json.dumps(examples[0]), encoding='utf-8')
            images = root / 'images'
            images.mkdir()
            (images / 'one.png').write_bytes(png())
            archive = root / 'new.zip'
            cmd = [sys.executable, '-B', str(ROOT / 'scripts/asset_pack.py')]
            opts = ['--scope', str(scope), '--archive', str(archive)]
            built = subprocess.run(cmd + ['build', *opts, '--images', str(images)], capture_output=True, timeout=10)
            self.assertEqual(built.returncode, 0, built.stderr)
            original = archive.read_bytes()
            digest = hashlib.sha256(original).hexdigest()
            checked = subprocess.run(cmd + ['verify', *opts, '--expect-sha256', digest], capture_output=True, timeout=10)
            self.assertEqual(checked.returncode, 0, checked.stderr)
            result = json.loads(checked.stdout)
            self.assertEqual(result['archive_identity'], 'MATCH_RECORDED')
            self.assertEqual(result['variants'], 1)
            self.assertFalse(result['release_authorized'])
            wrong = subprocess.run(cmd + ['verify', *opts, '--expect-sha256', '0'*64], capture_output=True, timeout=10)
            self.assertEqual(wrong.returncode, 2)
            self.assertIn(b'EXPECT_ARCHIVE_MISMATCH', wrong.stderr)
            repeated = subprocess.run(cmd + ['build', *opts, '--images', str(images)], capture_output=True, timeout=10)
            self.assertEqual(repeated.returncode, 2)
            self.assertEqual(archive.read_bytes(), original)


if __name__ == '__main__':
    unittest.main()
