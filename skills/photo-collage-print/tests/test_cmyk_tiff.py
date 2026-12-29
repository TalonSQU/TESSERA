import hashlib
import io
import os
from contextlib import closing
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
try:
    from PIL import Image, ImageCms
except ImportError:
    Image = None

import export_cmyk_tiff


@unittest.skipIf(Image is None, 'Pillow is optional')
class CmykTiffTests(unittest.TestCase):
    def test_bad_profile_density_and_existing_destination_are_blocked(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, target, output = root / 'art.png', root / 'target.icc', root / 'out.tiff'
            rgb = ImageCms.ImageCmsProfile(ImageCms.createProfile('sRGB')).tobytes()
            target.write_bytes(b'not an ICC profile')
            with Image.new('RGB', (40, 60)) as image:
                image.save(source, dpi=(300, 300), icc_profile=rgb)
            with self.assertRaisesRegex(ValueError, 'CMYK_TARGET_PROFILE'):
                export_cmyk_tiff.export(source, target, output)
            with self.assertRaisesRegex(ValueError, 'CMYK_SOURCE_DPI'):
                export_cmyk_tiff.export(source, target, output, dpi=600)
            self.assertFalse(output.exists())
            output.write_bytes(b'existing')
            with self.assertRaises(FileExistsError):
                export_cmyk_tiff.export(source, target, output)
            self.assertEqual(output.read_bytes(), b'existing')

    def test_rejects_rgb_target_and_untagged_source_without_writing(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, target, output = root / 'art.png', root / 'target.icc', root / 'out.tiff'
            rgb = ImageCms.ImageCmsProfile(ImageCms.createProfile('sRGB')).tobytes()
            target.write_bytes(rgb)
            with Image.new('RGB', (40, 60), (30, 80, 120)) as image:
                image.save(source, dpi=(300, 300), icc_profile=rgb)
            with self.assertRaisesRegex(ValueError, 'CMYK_TARGET_PROFILE'):
                export_cmyk_tiff.export(source, target, output, dpi=300)
            self.assertFalse(output.exists())
            with Image.new('RGB', (40, 60)) as image:
                image.save(source, dpi=(300, 300))
            with self.assertRaisesRegex(ValueError, 'CMYK_SOURCE_PROFILE'):
                export_cmyk_tiff.export(source, target, output, dpi=300)
            self.assertFalse(output.exists())

    @unittest.skipUnless(os.environ.get('TESSERA_TEST_CMYK_ICC'), 'real CMYK printer ICC not supplied')
    def test_real_printer_profile_converts_and_embeds_without_touching_inputs(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, output = root / 'art.png', root / 'out.tiff'
            target = Path(os.environ['TESSERA_TEST_CMYK_ICC'])
            rgb = ImageCms.ImageCmsProfile(ImageCms.createProfile('sRGB')).tobytes()
            with Image.new('RGB', (40, 60), (30, 80, 120)) as image:
                image.save(source, dpi=(300, 300), icc_profile=rgb)
            source_hash = hashlib.sha256(source.read_bytes()).hexdigest()
            target_hash = hashlib.sha256(target.read_bytes()).hexdigest()
            result = export_cmyk_tiff.export(source, target, output, dpi=300)
            self.assertEqual(result['target_icc_sha256'], target_hash)
            self.assertEqual(result['print_qa'], 'NOT_VERIFIED')
            self.assertEqual(hashlib.sha256(source.read_bytes()).hexdigest(), source_hash)
            self.assertEqual(hashlib.sha256(target.read_bytes()).hexdigest(), target_hash)
            with closing(Image.open(output)) as image:
                self.assertEqual((image.format, image.mode, image.size), ('TIFF', 'CMYK', (40, 60)))
                self.assertEqual(hashlib.sha256(image.info['icc_profile']).hexdigest(), target_hash)
                with Image.open(source) as original:
                    reference = ImageCms.profileToProfile(original,
                        ImageCms.ImageCmsProfile(io.BytesIO(rgb)),
                        ImageCms.getOpenProfile(str(target)), outputMode='CMYK',
                        renderingIntent=ImageCms.Intent.RELATIVE_COLORIMETRIC)
                    try:
                        self.assertEqual(image.tobytes(), reference.tobytes())
                    finally:
                        reference.close()

