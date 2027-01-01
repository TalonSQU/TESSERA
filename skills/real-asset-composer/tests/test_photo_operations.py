import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import edit_photo as editor

try:
    from PIL import Image, ImageCms
except ImportError:
    Image = None


@unittest.skipIf(Image is None, 'Pillow is optional')
class PhotoOperationTests(unittest.TestCase):
    def fixture(self, root):
        source = root / 'source.png'
        image = Image.new('RGB', (4, 4))
        image.putdata([(x * 45, y * 45, (x + y) * 25) for y in range(4) for x in range(4)])
        image.save(source)
        policy = dict(schema_version=2, source_sha256=editor.sha(source.read_bytes()),
                      source_kind='synthetic', authorized=True, retain_icc=False,
                      coordinate_space=editor.COORDINATES, color_space='ASSUMED_SRGB',
                      allowed_operations=['crop', 'rotate', 'resize', 'exposure', 'contrast'], protected=[])
        recipe = dict(schema_version=2, crop=[0, 0, 4, 4], rotate_cw=90,
                      resize=[2, 2], exposure_quarters=2, contrast_percent=110)
        return source, policy, recipe

    def build(self, source, policy, recipe, dest):
        return editor.build(source, policy, recipe, dest, policy_sha256=editor.sha(editor.canonical(policy)))

    def test_roundtrip_and_forged_pixels(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, policy, recipe = self.fixture(root)
            dest = root / 'out'
            self.assertEqual(self.build(source, policy, recipe, dest)['status'], 'PASS')
            self.assertEqual(json.loads((dest / 'receipt.json').read_text())['renderer_version'], 1)
            with Image.open(dest / 'edited.png') as out:
                self.assertEqual(out.size, (2, 2))
                changed = out.copy()
            changed.putpixel((0, 0), (255, 0, 255))
            changed.save(dest / 'edited.png')
            receipt = json.loads((dest / 'receipt.json').read_text())
            receipt['output_sha256'] = editor.sha((dest / 'edited.png').read_bytes())
            (dest / 'receipt.json').write_text(json.dumps(receipt))
            with self.assertRaises(ValueError):
                editor.verify(source, policy, recipe, dest, policy_sha256=editor.sha(editor.canonical(policy)))

    def test_unauthorized_and_unbounded_operations_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, policy, recipe = self.fixture(root)
            for key, value in [('resize', [999999, 999999]), ('resize', [2, 3]),
                               ('exposure_quarters', 5), ('contrast_percent', 151)]:
                with self.subTest(key=key, value=value):
                    with self.assertRaises(ValueError):
                        self.build(source, policy, {**recipe, key: value}, root / 'out')
                    self.assertFalse((root / 'out').exists())
            policy['allowed_operations'].remove('exposure')
            with self.assertRaises(ValueError):
                self.build(source, policy, recipe, root / 'out')

    def test_protected_and_icc_fail_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, policy, recipe = self.fixture(root)
            policy['protected'] = [[0, 0, 1, 1]]
            with self.assertRaises(ValueError):
                self.build(source, policy, recipe, root / 'out')
            policy['protected'] = []
            icc = ImageCms.ImageCmsProfile(ImageCms.createProfile('sRGB')).tobytes()
            with Image.open(source) as image:
                image.save(root / 'icc.png', icc_profile=icc)
            source = root / 'icc.png'
            policy.update(source_sha256=editor.sha(source.read_bytes()), retain_icc=True)
            with self.assertRaises(ValueError):
                self.build(source, policy, recipe, root / 'out')

    def test_all_photometric_parameters_replay(self):
        image = Image.new('RGB', (256, 1))
        image.putdata([(i, i, i) for i in range(256)])
        for exposure in range(-4, 5):
            for contrast in range(80, 121):
                recipe = dict(rotate_cw=0, resize=None, exposure_quarters=exposure,
                              contrast_percent=contrast)
                output = editor.render_operations(image, [0, 0, 256, 1], recipe)
                with self.subTest(exposure=exposure, contrast=contrast):
                    self.assertTrue(editor.operations_check(image, output, [0, 0, 256, 1], recipe))

    def test_known_values_and_nearest_pixel_centers(self):
        self.assertEqual(editor.photo_table(4, 100)[128], 176)
        self.assertEqual(editor.photo_table(0, 100), list(range(256)))
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, policy, recipe = self.fixture(root)
            recipe.update(exposure_quarters=0, contrast_percent=100)
            self.build(source, policy, recipe, root / 'out')
            with Image.open(source) as original, Image.open(root / 'out' / 'edited.png') as output:
                # Clockwise rotation followed by center-sampled 4x4 -> 2x2.
                self.assertEqual(list(output.getdata()), [original.getpixel(p) for p in
                                 ((1, 2), (1, 0), (3, 2), (3, 0))])

    def test_conflicting_color_metadata_without_icc(self):
        import struct
        from PIL.PngImagePlugin import PngInfo
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, policy, recipe = self.fixture(root)
            image = Image.new('RGB', (4, 4), (100, 120, 140))
            fixtures = []
            for kind, payload in ((b'gAMA', struct.pack('>I', 100000)),
                                  (b'cHRM', struct.pack('>8I', 31270, 32900, 68000, 32000,
                                                       26500, 69000, 15000, 6000))):
                info = PngInfo()
                info.add(kind, payload)
                path = root / (kind.decode() + '.png')
                image.save(path, pnginfo=info)
                fixtures.append(path)
            exif = Image.Exif()
            exif[34665] = {40961: 2}
            path = root / 'exif.png'
            image.save(path, exif=exif)
            fixtures.append(path)
            path = root / 'exif.jpg'
            image.save(path, exif=exif)
            fixtures.append(path)
            for path in fixtures:
                with self.subTest(path=path.name):
                    policy['source_sha256'] = editor.sha(path.read_bytes())
                    with self.assertRaises(ValueError):
                        self.build(path, policy, recipe, root / ('out-' + path.stem))
                    old_policy = {k: v for k, v in policy.items() if k != 'color_space'}
                    old_policy.update(schema_version=1, allowed_operations=['crop', 'rotate'])
                    old_recipe = dict(schema_version=1, crop=[0, 0, 4, 4], rotate_cw=0)
                    self.assertEqual(self.build(path, old_policy, old_recipe,
                                                root / ('legacy-' + path.name))['status'], 'PASS')
                    legacy = json.loads((root / ('legacy-' + path.name) / 'receipt.json').read_text())
                    self.assertNotIn('renderer_version', legacy)
                    self.assertNotIn('render_model', legacy)

    def test_standard_srgb_declarations_are_accepted(self):
        import struct
        from PIL.PngImagePlugin import PngInfo
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, policy, recipe = self.fixture(root)
            info = PngInfo()
            info.add(b'gAMA', struct.pack('>I', 45455))
            info.add(b'cHRM', struct.pack('>8I', 31270, 32900, 64000, 33000,
                                          30000, 60000, 15000, 6000))
            info.add(b'sRGB', b'\x00')
            exif = Image.Exif()
            exif[34665] = {40961: 1}
            Image.new('RGB', (4, 4)).save(source, pnginfo=info, exif=exif)
            policy['source_sha256'] = editor.sha(source.read_bytes())
            self.assertEqual(self.build(source, policy, recipe, root / 'out')['status'], 'PASS')
