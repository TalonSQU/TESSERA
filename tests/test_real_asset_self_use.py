"""Exercise the editor CLI on a synthetic card derived from the TESSERA catalog."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
try:
    from PIL import Image, ImageDraw
except ImportError:
    Image = None


@unittest.skipIf(Image is None, 'Pillow is optional')
class RealAssetSelfUseTests(unittest.TestCase):
    def test_catalog_card_cli(self):
        catalog = json.loads((ROOT / 'CATALOG.json').read_text(encoding='utf-8'))
        ids = [row['id'] for row in catalog['skills']]
        self.assertGreater(len(ids), 1)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / 'card.png'
            image = Image.new('RGB', (len(ids) * 10 + 2, 22), 'white')
            draw = ImageDraw.Draw(image)
            for index, name in enumerate(ids):
                color = tuple(hashlib.sha256(name.encode()).digest()[:3])
                draw.rectangle((index * 10 + 1, 1, index * 10 + 10, 20), fill=color)
            image.save(source)
            policy = {'schema_version': 1, 'source_sha256': hashlib.sha256(source.read_bytes()).hexdigest(),
                      'source_kind': 'synthetic', 'authorized': True, 'retain_icc': False,
                      'coordinate_space': 'EXIF_ORIENTED_PIXELS', 'allowed_operations': ['crop', 'rotate'],
                      'protected': [[1, 1, len(ids) * 10 + 1, 21]]}
            recipe = {'schema_version': 1, 'crop': [1, 1, len(ids) * 10 + 1, 21], 'rotate_cw': 90}
            for name, value in (('policy.json', policy), ('recipe.json', recipe)):
                (root / name).write_text(json.dumps(value), encoding='utf-8')
            script = ROOT / 'skills/real-asset-composer/scripts/edit_photo.py'
            for command in ('build', 'verify'):
                result = subprocess.run([sys.executable, '-B', str(script), command, '--source', str(source),
                                         '--policy', str(root / 'policy.json'), '--policy-sha256',
                                         hashlib.sha256(json.dumps(policy, sort_keys=True, separators=(',', ':'), ensure_ascii=True).encode()).hexdigest(), '--recipe', str(root / 'recipe.json'),
                                         '--output-dir', str(root / 'output')], capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(json.loads(result.stdout)['status'], 'PASS')
