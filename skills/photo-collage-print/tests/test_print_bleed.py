import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))

try:
    from PIL import Image, ImageCms
except ImportError:
    Image = None

import print_bleed


@unittest.skipIf(Image is None, 'Pillow is optional')
class PrintBleedTests(unittest.TestCase):
    def test_cli_reports_geometry_without_private_paths(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, preview = root / 'art.png', root / 'trim.png'
            with Image.new('RGB', (240, 340), 'red') as image:
                image.save(source, dpi=(254, 254))
            command = [sys.executable, '-B', str(ROOT / 'scripts' / 'print_bleed.py'), str(source),
                       str(preview), '--trim-mm', '20', '30', '--bleed-mm', '2', '--dpi', '254']
            result = subprocess.run(command, capture_output=True, text=True, check=True)
            self.assertEqual(json.loads(result.stdout)['status'], 'TRIM_PREVIEW_CREATED')
            self.assertNotIn(str(root), result.stdout)
            failure = subprocess.run(command, capture_output=True, text=True)
            self.assertNotEqual(failure.returncode, 0)
            self.assertEqual(failure.stderr.strip(), 'BLEED_PREVIEW_BLOCKED')

    def test_rejects_trim_only_input_and_wrong_density_without_output(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, preview = root / 'art.png', root / 'trim.png'
            for size, density, error in (((200, 300), 254, 'BLEED_IMAGE_SIZE'),
                                         ((240, 340), 300, 'BLEED_IMAGE_DPI')):
                with self.subTest(size=size, density=density):
                    with Image.new('RGB', size) as image:
                        image.save(source, dpi=(density, density))
                    with self.assertRaisesRegex(ValueError, error):
                        print_bleed.trim_preview(source, preview, trim_mm=(20, 30), bleed_mm=2, dpi=254)
                    self.assertFalse(preview.exists())

    def test_never_overwrites_or_creates_missing_bleed(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, preview = root / 'art.tiff', root / 'trim.png'
            with Image.new('RGB', (240, 340), 'green') as image:
                image.save(source, dpi=(254, 254))
            preview.write_bytes(b'owner data')
            with self.assertRaises(FileExistsError):
                print_bleed.trim_preview(source, preview, trim_mm=(20, 30), bleed_mm=2, dpi=254)
            self.assertEqual(preview.read_bytes(), b'owner data')
            preview.unlink()
            with self.assertRaisesRegex(ValueError, 'BLEED_GEOMETRY'):
                print_bleed.trim_preview(source, preview, trim_mm=(20, 30), bleed_mm=0, dpi=254)
            self.assertFalse(preview.exists())

    def test_tiff_preview_without_profile_stays_unverified(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, preview = root / 'art.png', root / 'trim.tiff'
            with Image.new('RGB', (240, 340), 'blue') as image:
                image.save(source, dpi=(254, 254))
            result = print_bleed.trim_preview(source, preview, trim_mm=(20, 30), bleed_mm=2, dpi=254)
            self.assertIsNone(result['icc_sha256'])
            self.assertEqual(result['print_qa'], 'NOT_VERIFIED')
            with Image.open(preview) as image:
                self.assertEqual(image.size, (200, 300))
                self.assertEqual(image.getpixel((199, 299)), (0, 0, 255))
            tiff_source = root / 'art.tiff'
            with Image.new('RGB', (240, 340), 'green') as image:
                image.save(tiff_source, format='TIFF', dpi=(254, 254))
            result = print_bleed.trim_preview(tiff_source, root / 'trim.png',
                                               trim_mm=(20, 30), bleed_mm=2, dpi=254)
            self.assertEqual(result['print_qa'], 'NOT_VERIFIED')

    def test_trim_preview_uses_only_supplied_pixels_and_preserves_icc(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, preview = root / 'art.png', root / 'trim.png'
            profile = ImageCms.ImageCmsProfile(ImageCms.createProfile('sRGB')).tobytes()
            with Image.new('RGB', (240, 340), 'red') as image:
                image.paste((12, 34, 56), (20, 20, 220, 320))
                image.save(source, dpi=(254, 254), icc_profile=profile)
            before = hashlib.sha256(source.read_bytes()).hexdigest()
            result = print_bleed.trim_preview(source, preview, trim_mm=(20, 30), bleed_mm=2, dpi=254)
            self.assertEqual(result['trim_box_px'], [20, 20, 220, 320])
            self.assertEqual(result['print_qa'], 'NOT_VERIFIED')
            self.assertEqual(result['source_sha256'], before)
            self.assertEqual(hashlib.sha256(source.read_bytes()).hexdigest(), before)
            with Image.open(preview) as image:
                self.assertEqual(image.size, (200, 300))
                self.assertEqual(image.getpixel((0, 0)), (12, 34, 56))
                self.assertEqual(image.info['icc_profile'], profile)
                self.assertAlmostEqual(image.info['dpi'][0], 254, delta=1)

