import hashlib
import importlib.util
import io
import pathlib
import tempfile
import unittest

try:
    from PIL import Image
except ImportError:
    Image = None

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / 'scripts' / 'source_inventory.py'
spec = importlib.util.spec_from_file_location('source_inventory', SCRIPT)
inventory = importlib.util.module_from_spec(spec)
spec.loader.exec_module(inventory)


@unittest.skipIf(Image is None, 'Pillow is optional')
class SourceInventoryTests(unittest.TestCase):
    def test_exact_bytes_orientation_and_dpi(self):
        with tempfile.TemporaryDirectory() as folder:
            path = pathlib.Path(folder) / 'photo.jpg'
            image = Image.new('RGB', (1200, 600))
            exif = Image.Exif()
            exif[274] = 6
            image.save(path, exif=exif, icc_profile=b'example-profile')
            before = path.read_bytes()
            result = inventory.inspect_sources([path], target_mm=(50.8, 101.6), min_dpi=300)
            row = result['sources'][0]
            self.assertEqual(row['sha256'], hashlib.sha256(before).hexdigest())
            self.assertEqual(row['oriented_px'], [600, 1200])
            self.assertEqual(row['effective_dpi'], [300.0, 300.0])
            self.assertEqual(row['icc_sha256'], hashlib.sha256(b'example-profile').hexdigest())
            self.assertEqual(row['resolution'], 'PASS')
            self.assertEqual(path.read_bytes(), before)
            self.assertNotIn(str(path), str(result))

    def test_duplicate_invalid_and_low_resolution_are_distinct(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = pathlib.Path(folder)
            first = folder / 'one.png'
            Image.new('RGB', (20, 10)).save(first)
            second = folder / 'two.png'
            second.write_bytes(first.read_bytes())
            broken = folder / 'broken.png'
            broken.write_bytes(b'not an image')
            result = inventory.inspect_sources([first, second, broken], target_mm=(50, 50))
            self.assertEqual(result['status'], 'REVIEW')
            self.assertEqual(result['sources'][0]['resolution'], 'LOW_DPI')
            self.assertEqual(result['sources'][1]['duplicate_of'], 1)
            self.assertEqual(result['sources'][2]['status'], 'INVALID_IMAGE')

    def test_invalid_limits_and_missing_target(self):
        with self.assertRaises(ValueError):
            inventory.inspect_sources([], target_mm=(1, 1))
        with self.assertRaises(ValueError):
            inventory.inspect_sources([pathlib.Path('unused')], target_mm=(float('nan'), 1))
        with self.assertRaises(ValueError):
            inventory.inspect_sources([pathlib.Path('unused')], target_mm=(10, 10), min_dpi=0)
        with self.assertRaises(ValueError):
            inventory.inspect_sources([pathlib.Path('unused')] * 101)

    def test_count_mismatch_and_truncated_image_require_review(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = pathlib.Path(folder)
            good = folder / 'good.jpg'
            Image.new('RGB', (100, 100)).save(good)
            truncated = folder / 'truncated.jpg'
            truncated.write_bytes(good.read_bytes()[:100])
            result = inventory.inspect_sources([good, truncated], expected_count=3)
            self.assertEqual(result['status'], 'REVIEW')
            self.assertEqual(result['sources'][0]['resolution'], 'NOT_ASSESSED')
            self.assertEqual(result['sources'][1]['status'], 'INVALID_IMAGE')
            self.assertEqual(result['expected_count'], 3)

    def test_multiframe_sources_are_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            path = pathlib.Path(folder) / 'pages.tiff'
            first = Image.new('RGB', (20, 20))
            first.save(path, save_all=True, append_images=[Image.new('RGB', (20, 20), 'red')])
            result = inventory.inspect_sources([path])
            self.assertEqual(result['sources'][0]['status'], 'INVALID_IMAGE')
