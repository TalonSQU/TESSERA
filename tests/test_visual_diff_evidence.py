"""Verify the recorded screenshot measurements against retained PNG bytes."""
import hashlib
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'skills/design-direction/scripts'))
from visual_diff import measure

try:
    import PIL
except ImportError:
    PIL = None


class VisualDiffEvidenceTests(unittest.TestCase):
    def test_recorded_screenshot_hashes(self):
        folder = ROOT / 'docs/audits/visual-diff-5112640'
        hashes = {
            'before': '5defdaf53cd4fbb282504a4a3ad9b5ae838f4eb84f34ca8025ca406930981473',
            'control': '84edbc4f9a8d1af157d6100bc2448ccff1e882491b286604f49af825880a1354',
            'after': 'f821ab70ce4b1c3796be36c727915e0c91e5e4e176d455ff73256367d402f7bf',
        }
        for name, digest in hashes.items():
            self.assertEqual(hashlib.sha256((folder / (name + '.png')).read_bytes()).hexdigest(), digest)

    @unittest.skipIf(PIL is None, 'optional Pillow unavailable')
    def test_recorded_screenshots_replay(self):
        folder = ROOT / 'docs/audits/visual-diff-5112640'
        before = (folder / 'before.png').read_bytes()
        for name in ('control', 'after'):
            recorded = json.loads((folder / (name + '-result.json')).read_bytes())
            self.assertEqual(measure(before, (folder / (name + '.png')).read_bytes()), recorded)
