import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import edit_photo as editor

try:
    from PIL import Image, PngImagePlugin
except ImportError:
    Image = None


@unittest.skipIf(Image is None, 'Pillow is optional')
class EditorTests(unittest.TestCase):
    def build(self, source, policy, recipe, destination):
        return editor.build(source, policy, recipe, destination, policy_sha256=editor.sha(editor.canonical(policy)))

    def verify(self, source, policy, recipe, destination):
        return editor.verify(source, policy, recipe, destination, policy_sha256=editor.sha(editor.canonical(policy)))

    def fixture(self, root):
        source = root / 'source.png'
        image = Image.new('RGB', (4, 3))
        image.putdata([(x * 40, y * 60, x + y) for y in range(3) for x in range(4)])
        image.save(source)
        policy = {'schema_version': 1, 'source_sha256': hashlib.sha256(source.read_bytes()).hexdigest(),
                  'source_kind': 'synthetic', 'authorized': True, 'retain_icc': False,
                  'coordinate_space': editor.COORDINATES,
                  'allowed_operations': ['crop', 'rotate'], 'protected': [[1, 1, 3, 2]]}
        recipe = {'schema_version': 1, 'crop': [1, 0, 4, 3], 'rotate_cw': 90}
        return source, policy, recipe

    def test_quarter_turns_match_independent_mapping(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, policy, recipe = self.fixture(root)
            original = source.read_bytes()
            for angle in (0, 90, 180, 270):
                with self.subTest(angle=angle):
                    recipe['rotate_cw'] = angle
                    dest = root / str(angle)
                    self.assertEqual(self.build(source, policy, recipe, dest)['status'], 'PASS')
                    self.assertEqual(self.verify(source, policy, recipe, dest)['status'], 'PASS')
                    with Image.open(dest / 'edited.png') as out, Image.open(source) as src:
                        corners = {0: (1, 0), 90: (1, 2), 180: (3, 2), 270: (3, 0)}
                        self.assertEqual(out.getpixel((0, 0)), src.getpixel(corners[angle]))
            self.assertEqual(source.read_bytes(), original)

    def test_scope_and_overwrite_are_enforced(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, policy, recipe = self.fixture(root)
            recipe['crop'] = [2, 0, 4, 3]
            with self.assertRaises(ValueError):
                self.build(source, policy, recipe, root / 'bad')
            self.assertFalse((root / 'bad').exists())
            recipe['crop'] = [1, 0, 4, 3]
            policy['allowed_operations'] = ['crop']
            with self.assertRaises(ValueError):
                self.build(source, policy, recipe, root / 'bad')
            policy['allowed_operations'].append('rotate')
            self.build(source, policy, recipe, root / 'good')
            with self.assertRaises(FileExistsError):
                self.build(source, policy, recipe, root / 'good')

    def test_forged_receipt_cannot_hide_pixel_changes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, policy, recipe = self.fixture(root)
            dest = root / 'out'
            self.build(source, policy, recipe, dest)
            with Image.open(dest / 'edited.png') as image:
                image.putpixel((0, 0), (255, 255, 255))
                image.save(root / 'changed.png')
            (dest / 'edited.png').write_bytes((root / 'changed.png').read_bytes())
            receipt = json.loads((dest / 'receipt.json').read_text())
            receipt['output_sha256'] = hashlib.sha256((dest / 'edited.png').read_bytes()).hexdigest()
            (dest / 'receipt.json').write_text(json.dumps(receipt))
            with self.assertRaises(ValueError):
                self.verify(source, policy, recipe, dest)

    def test_unexpected_output_metadata_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, policy, recipe = self.fixture(root)
            dest = root / 'out'
            self.build(source, policy, recipe, dest)
            with Image.open(dest / 'edited.png') as image:
                metadata = PngImagePlugin.PngInfo()
                metadata.add_text('private', 'unexpected')
                image.save(root / 'changed.png', pnginfo=metadata)
            (dest / 'edited.png').write_bytes((root / 'changed.png').read_bytes())
            receipt = json.loads((dest / 'receipt.json').read_text())
            receipt['output_sha256'] = hashlib.sha256((dest / 'edited.png').read_bytes()).hexdigest()
            (dest / 'receipt.json').write_text(json.dumps(receipt))
            with self.assertRaises(ValueError):
                self.verify(source, policy, recipe, dest)

    def test_extra_output_files_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, policy, recipe = self.fixture(root)
            dest = root / 'out'
            self.build(source, policy, recipe, dest)
            (dest / 'unexpected.txt').write_text('private', encoding='utf-8')
            with self.assertRaises(ValueError):
                self.verify(source, policy, recipe, dest)

    def test_rgb_transparency_is_not_silently_discarded(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, policy, recipe = self.fixture(root)
            with Image.open(source) as image:
                image.load()
                image.save(root / 'transparent.png', transparency=(0, 0, 0))
            source.write_bytes((root / 'transparent.png').read_bytes())
            policy['source_sha256'] = hashlib.sha256(source.read_bytes()).hexdigest()
            with self.assertRaises(ValueError):
                self.build(source, policy, recipe, root / 'out')

    def test_unknown_critical_png_chunk_is_rejected_without_writing(self):
        import struct
        import zlib
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, policy, recipe = self.fixture(root)
            raw = source.read_bytes()
            kind, payload = b'ABCD', b'unknown critical data'
            chunk = struct.pack('>I', len(payload)) + kind + payload + struct.pack('>I', zlib.crc32(kind + payload))
            raw = raw[:33] + chunk + raw[33:]
            source.write_bytes(raw)
            policy['source_sha256'] = editor.sha(raw)
            with self.assertRaises(ValueError):
                self.build(source, policy, recipe, root / 'out')
            self.assertFalse((root / 'out').exists())
            self.assertEqual(source.read_bytes(), raw)

    def test_forged_policy_cannot_replace_approved_scope(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, policy, recipe = self.fixture(root)
            approved = editor.sha(editor.canonical(policy))
            policy['protected'] = []
            recipe['crop'] = [2, 0, 4, 3]
            with self.assertRaises(ValueError):
                editor.build(source, policy, recipe, root / 'out', policy_sha256=approved)
            self.assertFalse((root / 'out').exists())

    def test_corrupt_png_and_exif_are_rejected(self):
        import struct
        import zlib
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, policy, recipe = self.fixture(root)
            raw = bytearray(source.read_bytes())
            offset = 8
            while raw[offset + 4:offset + 8] != b'IDAT':
                offset += 12 + struct.unpack_from('>I', raw, offset)[0]
            raw[offset + 8 + struct.unpack_from('>I', raw, offset)[0]] ^= 1
            source.write_bytes(raw)
            policy['source_sha256'] = editor.sha(raw)
            with self.assertRaises(ValueError):
                self.build(source, policy, recipe, root / 'out')
            jpeg = root / 'bad.jpg'
            Image.new('RGB', (4, 3)).save(jpeg, exif=b'Exif\x00\x00II*\x00\xff\xff\xff\x7f')
            policy['source_sha256'] = editor.sha(jpeg.read_bytes())
            with self.assertRaises(ValueError):
                self.build(jpeg, policy, recipe, root / 'out')

    def test_sixteen_bit_png_is_rejected(self):
        import struct
        import zlib
        def chunk(kind, payload):
            return struct.pack('>I', len(payload)) + kind + payload + struct.pack('>I', zlib.crc32(kind + payload))
        raw = (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', 1, 1, 16, 2, 0, 0, 0)) +
               chunk(b'IDAT', zlib.compress(b'\x00\x12\x34\x56\x78\x9a\xbc')) + chunk(b'IEND', b''))
        with self.assertRaises(ValueError):
            editor.decode(raw)

    def test_icc_requires_explicit_retention_and_records_source_kind(self):
        from PIL import ImageCms
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, policy, recipe = self.fixture(root)
            icc = ImageCms.ImageCmsProfile(ImageCms.createProfile('sRGB')).tobytes()
            with Image.open(source) as image:
                image.save(root / 'tagged.png', icc_profile=icc)
            source = root / 'tagged.png'
            policy['source_sha256'] = editor.sha(source.read_bytes())
            with self.assertRaises(ValueError):
                self.build(source, policy, recipe, root / 'out')
            policy['retain_icc'] = True
            self.build(source, policy, recipe, root / 'out')
            receipt = json.loads((root / 'out' / 'receipt.json').read_text())
            self.assertEqual(receipt['source_kind_declared'], 'synthetic')
            self.assertEqual(receipt['icc_metadata_review'], 'NOT_VERIFIED')

    def test_hidden_trailing_idat_data_is_rejected(self):
        import struct
        import zlib
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, policy, recipe = self.fixture(root)
            dest = root / 'out'
            self.build(source, policy, recipe, dest)
            path = dest / 'edited.png'
            raw, rebuilt, offset = path.read_bytes(), bytearray(b'\x89PNG\r\n\x1a\n'), 8
            while offset < len(raw):
                length = struct.unpack_from('>I', raw, offset)[0]
                kind = raw[offset + 4:offset + 8]
                data = raw[offset + 8:offset + 8 + length]
                if kind == b'IDAT':
                    data += b'private trailing bytes'
                rebuilt.extend(struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data)))
                offset += 12 + length
            path.write_bytes(rebuilt)
            receipt_path = dest / 'receipt.json'
            receipt = json.loads(receipt_path.read_text())
            receipt['output_sha256'] = editor.sha(rebuilt)
            receipt_path.write_text(json.dumps(receipt))
            with self.assertRaises(ValueError):
                self.verify(source, policy, recipe, dest)

    def test_hardlinked_source_is_rejected(self):
        import os
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, policy, recipe = self.fixture(root)
            try:
                os.link(source, root / 'alias.png')
            except OSError as exc:
                self.skipTest(f'hard links unavailable: {exc}')
            with self.assertRaises(ValueError):
                self.build(source, policy, recipe, root / 'out')

    def test_exif_orientation_defines_policy_coordinates(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, policy, recipe = self.fixture(root)
            with Image.open(source) as image:
                image.load()
                exif = Image.Exif()
                exif[274] = 6
                image.save(root / 'oriented.png', exif=exif)
            source = root / 'oriented.png'
            policy['source_sha256'] = editor.sha(source.read_bytes())
            policy['protected'] = [[0, 0, 3, 4]]
            policy['allowed_operations'] = []
            recipe = {'schema_version': 1, 'crop': [0, 0, 3, 4], 'rotate_cw': 0}
            self.build(source, policy, recipe, root / 'out')
            with Image.open(source) as original, Image.open(root / 'out' / 'edited.png') as output:
                self.assertEqual(output.size, (3, 4))
                self.assertEqual(output.getpixel((0, 0)), original.getpixel((0, 2)))
                self.assertFalse(output.getexif())

    def test_symlink_ancestor_is_rejected(self):
        import os
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, policy, recipe = self.fixture(root)
            link = root / 'redirect'
            try:
                os.symlink(root, link, target_is_directory=True)
            except OSError as exc:
                self.skipTest(f'symlinks unavailable: {exc}')
            with self.assertRaises(ValueError):
                self.build(source, policy, recipe, link / 'out')
            self.assertFalse((root / 'out').exists())

    def test_conflicting_exif_orientation_is_rejected(self):
        import struct
        exif = (b'Exif\x00\x00II*\x00' + struct.pack('<IH', 8, 2) +
                struct.pack('<HHIHH', 274, 3, 1, 1, 0) +
                struct.pack('<HHIHH', 274, 3, 1, 6, 0) + bytes(4))
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'conflict.jpg'
            Image.new('RGB', (4, 3)).save(path, exif=exif)
            with self.assertRaises(ValueError):
                editor.decode(path.read_bytes())

    def test_png_trailing_data_is_rejected(self):
        import struct
        import zlib
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, _, _ = self.fixture(root)
            raw = source.read_bytes()
            with self.assertRaises(ValueError):
                editor.decode(raw + b'private trailer')
            rebuilt, offset = bytearray(raw[:8]), 8
            while offset < len(raw):
                length = struct.unpack_from('>I', raw, offset)[0]
                kind, data = raw[offset + 4:offset + 8], raw[offset + 8:offset + 8 + length]
                if kind == b'IDAT':
                    data += b'private trailer'
                rebuilt.extend(struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data)))
                offset += length + 12
            with self.assertRaises(ValueError):
                editor.decode(rebuilt)
