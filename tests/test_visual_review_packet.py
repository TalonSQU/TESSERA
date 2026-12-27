import hashlib
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import prepare_visual_review as review

try:
    from PIL import Image
except ImportError:
    Image = None


@unittest.skipIf(Image is None, 'Pillow is optional')
class VisualReviewTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.source = self.root / 'source.png'
        image = Image.new('RGB', (12, 8), (20, 50, 90))
        image.save(self.source)
        self.policy = {'schema_version': 1, 'source_sha256': hashlib.sha256(self.source.read_bytes()).hexdigest(),
                       'source_kind': 'synthetic', 'authorized': True, 'retain_icc': False,
                       'coordinate_space': review.editor.COORDINATES,
                       'allowed_operations': ['crop', 'rotate'], 'protected': [[2, 2, 5, 5]]}
        self.recipe = {'schema_version': 1, 'crop': [1, 0, 10, 8], 'rotate_cw': 90}
        self.pin = review.editor.sha(review.editor.canonical(self.policy))
        self.edit = self.root / 'edit'
        review.editor.build(self.source, self.policy, self.recipe, self.edit, policy_sha256=self.pin)

    def packet(self, destination):
        return review.prepare(self.source, self.policy, self.recipe, self.edit, destination, self.pin)

    def test_packet_binds_artifacts_and_leaves_visual_review_open(self):
        dest = self.root / 'review'
        report = self.packet(dest)
        self.assertEqual(report['technical_check'], 'PASS')
        self.assertEqual(report['visual_qa'], 'NOT_VERIFIED')
        self.assertEqual(report['preview_sha256'], review.editor.sha((dest / 'comparison.png').read_bytes()))
        with Image.open(dest / 'comparison.png') as image:
            self.assertEqual(image.size, (1200, 650))
            self.assertFalse(image.getexif())
            self.assertNotIn('icc_profile', image.info)
        self.assertEqual(set(p.name for p in dest.iterdir()), {'comparison.png', 'review.json'})

    def test_tampering_blocks_before_output(self):
        (self.edit / 'edited.png').write_bytes(b'changed')
        dest = self.root / 'review'
        with self.assertRaises((ValueError, OSError)):
            self.packet(dest)
        self.assertFalse(dest.exists())

    def test_existing_destination_is_preserved(self):
        dest = self.root / 'review'
        dest.mkdir()
        marker = dest / 'keep'
        marker.write_text('keep', encoding='utf-8')
        with self.assertRaises(FileExistsError):
            self.packet(dest)
        self.assertEqual(marker.read_text(encoding='utf-8'), 'keep')

    def test_wrong_policy_pin_is_rejected(self):
        with self.assertRaises(ValueError):
            review.prepare(self.source, self.policy, self.recipe, self.edit, self.root / 'review', '0' * 64)
        self.assertFalse((self.root / 'review').exists())


if __name__ == '__main__':
    unittest.main()
