import copy
import os
import pathlib
import sys
import tempfile
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import verify_collage as verifier
import collage

try:
    from PIL import Image
except ImportError:
    Image = None


@unittest.skipIf(Image is None, 'Pillow is optional')
class RenderVerificationTests(unittest.TestCase):
    def fixture(self, root):
        for i in range(2):
            Image.new('RGB', (300, 450), (i * 100, 20, 40)).save(root / f'{i}.png')
        spec = {'size_mm': [100, 100], 'dpi': 72, 'frames': [
            {'image': '0.png', 'rect_mm': [5, 5, 40, 90], 'fit': 'contain'},
            {'image': '1.png', 'rect_mm': [55, 5, 40, 90], 'fit': 'contain'}]}
        report = collage.compose(spec, root, root / 'out.png', root / 'report.json')
        return spec, report

    def test_real_render_and_unchanged_sources(self):
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            spec, report = self.fixture(root)
            result = verifier.verify(spec, report, root, root / 'out.png', expected_count=2)
            self.assertEqual(result['status'], 'PASS')
            self.assertEqual(result['visual_qa'], 'NOT_VERIFIED')
            self.assertEqual(result['print_qa'], 'NOT_VERIFIED')

    def test_tampered_hash_and_overlap(self):
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            spec, report = self.fixture(root)
            bad = copy.deepcopy(report)
            bad['sources'][0]['sha256'] = '0' * 64
            bad['output_sha256'] = '0' * 64
            bad['status'] = 'PASS'
            spec['frames'][1]['rect_mm'] = [10, 5, 40, 90]
            result = verifier.verify(spec, bad, root, root / 'out.png', expected_count=3)
            self.assertEqual(result['status'], 'REVIEW')
            self.assertTrue({'SOURCE_HASH', 'OUTPUT_HASH', 'SLOT_OVERLAP', 'PHOTO_COUNT', 'REPORT_STATUS'}
                            <= set(result['issues']))

    def test_changed_source_and_missing_dpi(self):
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            spec, report = self.fixture(root)
            Image.new('RGB', (10, 10), (1, 2, 3)).save(root / '0.png')
            Image.new('RGB', (284, 284)).save(root / 'out.png')
            result = verifier.verify(spec, report, root, root / 'out.png')
            self.assertTrue({'SOURCE_HASH', 'SOURCE_DIMENSIONS', 'LOW_SOURCE_DPI', 'OUTPUT_DPI',
                             'OUTPUT_HASH'} <= set(result['issues']))

    def test_seven_synthetic_sources(self):
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            frames = []
            for i in range(7):
                Image.new('RGB', (600, 900), (i * 30, 20, 40)).save(root / f'{i}.png')
                frames.append({'image': f'{i}.png', 'rect_mm': [10 + (i % 3) * 95, 10 + (i // 3) * 125, 85, 110]})
            spec = {'size_mm': [300, 400], 'dpi': 72, 'frames': frames}
            report = collage.compose(spec, root, root / 'out.png', root / 'report.json')
            self.assertEqual(verifier.verify(spec, report, root, root / 'out.png', expected_count=7)['status'], 'PASS')

    def test_output_must_not_alias_sources_or_background(self):
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            spec, report = self.fixture(root)
            alias = root / 'alias.png'
            try:
                os.link(root / '0.png', alias)
            except OSError:
                self.skipTest('hardlinks unavailable')
            self.assertIn('OUTPUT_ALIASES_SOURCE', verifier.verify(spec, report, root, alias)['issues'])
            spec['background'] = 'out.png'
            report['background_sha256'] = report['output_sha256']
            self.assertIn('OUTPUT_ALIASES_SOURCE', verifier.verify(spec, report, root, root / 'out.png')['issues'])

    def test_extreme_json_numbers_are_rejected(self):
        with self.assertRaises(ValueError):
            verifier.verify({'size_mm': [10 ** 1000, 100], 'dpi': 72, 'frames': []}, {}, '.', 'missing')
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            spec, report = self.fixture(root)
            spec['frames'][0]['rect_mm'][0] = 10 ** 1000
            with self.assertRaises(ValueError):
                verifier.verify(spec, report, root, root / 'out.png')

    def test_output_change_during_verification_is_reported(self):
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            spec, report = self.fixture(root)
            original = verifier.hash_stream

            def change_after_hash(stream, limit):
                result = original(stream, limit)
                with (root / 'out.png').open('ab') as changed:
                    changed.write(b'X')
                return result

            with mock.patch.object(verifier, 'hash_stream', side_effect=change_after_hash):
                result = verifier.verify(spec, report, root, root / 'out.png')
            self.assertIn('OUTPUT_CHANGED', result['issues'])

    def test_tiff_rational_dpi(self):
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            spec, _ = self.fixture(root)
            report = collage.compose(spec, root, root / 'out.tiff', root / 'tiff-report.json')
            self.assertEqual(verifier.verify(spec, report, root, root / 'out.tiff')['status'], 'PASS')
