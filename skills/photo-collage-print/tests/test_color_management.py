import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import batch_export
import collage
import verify_collage

try:
    from PIL import Image, ImageCms
except ImportError:
    Image = None


@unittest.skipIf(Image is None, 'Pillow with color management is optional')
class ColorManagementTests(unittest.TestCase):
    def fixture(self, root):
        profile = ImageCms.ImageCmsProfile(ImageCms.createProfile('sRGB')).tobytes()
        (root / 'target.icc').write_bytes(profile)
        for i in range(2):
            Image.new('RGB', (300, 450), (30 + i * 80, 60, 90)).save(
                root / f'{i}.png', icc_profile=profile if i else None)
        return {'size_mm': [100, 100], 'dpi': 72, 'color_management': {
            'target_icc': 'target.icc', 'assume_srgb': True}, 'frames': [
                {'image': '0.png', 'rect_mm': [5, 5, 40, 90]},
                {'image': '1.png', 'rect_mm': [55, 5, 40, 90]}]}

    def test_explicit_profile_is_embedded_and_verified(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            spec = self.fixture(root)
            output, report = root / 'out.png', root / 'report.json'
            result = collage.compose(spec, root, output, report)
            self.assertEqual(result['color_management']['target_sha256'],
                             hashlib.sha256((root / 'target.icc').read_bytes()).hexdigest())
            with Image.open(output) as image:
                self.assertEqual(image.info['icc_profile'], (root / 'target.icc').read_bytes())
            self.assertEqual(verify_collage.verify(spec, result, root, output)['status'], 'PASS')
            with Image.open(output) as image:
                image.load()
                image.info.pop('icc_profile', None)
                image.save(root / 'changed.png', dpi=(72, 72))
            result['output_sha256'] = hashlib.sha256((root / 'changed.png').read_bytes()).hexdigest()
            self.assertEqual(verify_collage.verify(spec, result, root, root / 'changed.png')['status'], 'REVIEW')

    def test_untagged_and_non_rgb_profiles_fail_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            spec = self.fixture(root)
            spec['color_management']['assume_srgb'] = False
            with self.assertRaises(ValueError):
                collage.compose(spec, root, root / 'out.png', root / 'report.json')
            spec['color_management']['assume_srgb'] = True
            (root / 'target.icc').write_bytes(ImageCms.ImageCmsProfile(ImageCms.createProfile('LAB')).tobytes())
            with self.assertRaises(ValueError):
                collage.compose(spec, root, root / 'out.png', root / 'report.json')
            self.assertFalse((root / 'out.png').exists())

    def test_batch_checks_target_path_and_profile(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            spec = self.fixture(root)
            (root / 'layout.json').write_text(json.dumps(spec), encoding='utf-8')
            plan = root / 'batch.json'
            plan.write_text(json.dumps({'schema_version': 1, 'jobs': [
                {'id': 'first', 'layout': 'layout.json', 'format': 'png'}]}), encoding='utf-8')
            self.assertEqual(batch_export.build(plan, root / 'v1')['status'], 'COMPLETE')
            spec['color_management']['target_icc'] = '../target.icc'
            (root / 'layout.json').write_text(json.dumps(spec), encoding='utf-8')
            self.assertEqual(batch_export.build(plan, root / 'v2')['status'], 'REVIEW')

    def test_profile_is_preserved_in_all_supported_formats(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            spec = self.fixture(root)
            Image.new('RGB', (400, 400), 'white').save(root / 'background.png')
            spec['background'] = 'background.png'
            for suffix in ('png', 'jpg', 'tiff'):
                with self.subTest(suffix=suffix):
                    output = root / ('out.' + suffix)
                    result = collage.compose(spec, root, output, root / (suffix + '.json'))
                    self.assertEqual(verify_collage.verify(spec, result, root, output)['status'], 'PASS')
                    with Image.open(output) as image:
                        self.assertEqual(image.info['icc_profile'], (root / 'target.icc').read_bytes())

    def test_malformed_embedded_profile_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            spec = self.fixture(root)
            Image.new('RGB', (300, 450), 'red').save(root / '0.png', icc_profile=b'invalid profile')
            with self.assertRaises(ValueError):
                collage.compose(spec, root, root / 'out.png', root / 'report.json')
            self.assertFalse((root / 'out.png').exists())

    def test_present_but_unreadable_profile_is_not_assumed_srgb(self):
        import struct
        import zlib
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            spec = self.fixture(root)
            path = root / '0.png'
            raw = path.read_bytes()
            payload = b'bad\x00\x00not-zlib'
            chunk = b'iCCP' + payload
            chunk = struct.pack('>I', len(payload)) + chunk + struct.pack('>I', zlib.crc32(chunk))
            path.write_bytes(raw[:33] + chunk + raw[33:])
            with self.assertRaises(ValueError):
                collage.compose(spec, root, root / 'out.png', root / 'report.json')

    def test_solid_colors_are_converted_from_srgb(self):
        import color_management
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            spec = self.fixture(root)
            spec['background_color'] = '#ff0000'
            spec['frames'][0]['matte'] = '#00ff00'

            def managed_solid(size, color, target):
                return Image.new('RGB', size, (0, 0, 255))

            with mock.patch.object(color_management, 'solid', side_effect=managed_solid, create=True) as solid:
                collage.compose(spec, root, root / 'out.png', root / 'report.json')
                self.assertEqual(solid.call_count, 3)
            with Image.open(root / 'out.png') as image:
                self.assertEqual(image.getpixel((0, 0)), (0, 0, 255))

    def test_linear_rgb_target_changes_pixels_and_solid_colors(self):
        import struct
        # Build a synthetic linear RGB profile from the generated sRGB profile.
        raw = bytearray(ImageCms.ImageCmsProfile(ImageCms.createProfile('sRGB')).tobytes())
        self.assertEqual(raw[36:40], b'acsp')
        self.assertEqual(raw[16:20], b'RGB ')
        self.assertEqual(int.from_bytes(raw[:4], 'big'), len(raw))
        count = struct.unpack_from('>I', raw, 128)[0]
        curves = {}
        for i in range(count):
            tag, offset, size = struct.unpack_from('>4sII', raw, 132 + 12 * i)
            if tag in (b'rTRC', b'gTRC', b'bTRC'):
                self.assertEqual(offset % 4, 0)
                self.assertGreaterEqual(offset, 132 + 12 * count)
                self.assertGreaterEqual(size, 16)
                self.assertLessEqual(offset + size, len(raw))
                self.assertIn(raw[offset:offset + 4], (b'para', b'curv'))
                curves[tag] = (offset, size)
        self.assertEqual(set(curves), {b'rTRC', b'gTRC', b'bTRC'})
        for offset, size in set(curves.values()):
            raw[offset:offset + size] = b'para' + bytes(4) + struct.pack('>HHI', 0, 0, 65536) + bytes(size - 16)
        raw[84:100] = bytes(16)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            spec = self.fixture(root)
            (root / 'target.icc').write_bytes(raw)
            Image.new('RGB', (300, 450), (128, 128, 128)).save(root / '0.png')
            spec['background_color'] = '#808080'
            spec['frames'][0]['matte'] = '#808080'
            collage.compose(spec, root, root / 'out.png', root / 'report.json')
            # Independent sRGB transfer-function calculation.
            expected = round((((128 / 255 + 0.055) / 1.055) ** 2.4) * 255)
            with Image.open(root / 'out.png') as image:
                for point in ((0, 0), (15, 15), (50, 100)):
                    self.assertTrue(all(abs(v - expected) <= 1 for v in image.getpixel(point)))
