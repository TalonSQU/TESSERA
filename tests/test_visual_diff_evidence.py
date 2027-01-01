"""Check consistency of the recorded measurement metadata."""
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class VisualDiffEvidenceTests(unittest.TestCase):
    def test_recorded_measurement_metadata(self):
        folder = ROOT / 'docs/audits/visual-diff-5112640'
        control, after = [json.loads((folder / (name + '-result.json')).read_bytes())
                          for name in ('control', 'after')]
        self.assertEqual(control['before_sha256'], after['before_sha256'])
        self.assertNotEqual(control['after_sha256'], after['after_sha256'])
        for result, count in ((control, 28), (after, 283447)):
            self.assertEqual(result['status'], 'MEASURED')
            self.assertEqual(result['changed_pixels'], count)
            self.assertEqual((result['width'], result['height'], result['threshold']), (1024, 768, 0))
            x1, y1, x2, y2 = result['bounds']
            self.assertTrue(0 <= x1 < x2 <= 1024 and 0 <= y1 < y2 <= 768)
            self.assertEqual(result['visual_quality'], 'NOT_VERIFIED')
            self.assertEqual(result['build_identity'], 'NOT_VERIFIED')
