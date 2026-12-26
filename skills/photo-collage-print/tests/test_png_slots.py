import io
import json
import pathlib
import struct
import sys
import unittest
import zlib

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'scripts'))
import extract_png_slots as png_slots

try:
    from PIL import Image, ImageDraw
except ImportError:
    Image = None


@unittest.skipIf(Image is None, 'Pillow is optional')
class PngSlotTests(unittest.TestCase):
    def png(self, points, size=(20, 20), mode='RGBA'):
        image = Image.new(mode, size)
        draw = ImageDraw.Draw(image)
        for box in points:
            draw.rectangle(box, fill=(255, 0, 255, 255) if mode == 'RGBA' else (255, 0, 255))
        stream = io.BytesIO()
        image.save(stream, format='PNG')
        return stream.getvalue()

    def test_exact_markers_and_scale(self):
        raw = self.png([(1, 2, 4, 7), (10, 10, 14, 14)])
        result = png_slots.extract(raw, [200, 400])
        self.assertEqual(result['status'], 'REVIEW_REQUIRED')
        self.assertEqual(result['slots'][0]['rect_mm'], [10, 40, 40, 120])
        self.assertEqual(result['slots'][1]['rect_mm'], [100, 200, 50, 100])
        self.assertTrue(all(x['manual_review_required'] for x in result['slots']))

    def test_irregular_component_requires_correction(self):
        raw = self.png([(1, 1, 3, 1), (1, 2, 1, 3)])
        row = png_slots.extract(raw, [200, 200])['slots'][0]
        self.assertEqual(row['reason'], 'IRREGULAR_MARKER')
        self.assertNotIn('rect_mm', row)

    def test_rgb_and_empty_marker(self):
        self.assertEqual(len(png_slots.extract(self.png([(0, 0, 1, 1)], mode='RGB'), [20, 20])['slots']), 1)
        self.assertEqual(png_slots.extract(self.png([]), [20, 20])['slots'], [])

    def test_invalid_input_and_scale(self):
        for raw, size in [(b'not png', [20, 20]), (self.png([]), [0, 20]),
                          (self.png([]), [float('nan'), 20]), (self.png([]), [20])]:
            with self.subTest(size=size), self.assertRaises(ValueError):
                png_slots.extract(raw, size)

    def test_pixel_limit(self):
        with self.assertRaises(ValueError):
            png_slots.extract(self.png([], size=(1001, 1000)), [200, 200])

    def test_transparent_magenta_is_not_a_marker(self):
        image = Image.new('RGBA', (20, 20), (255, 0, 255, 0))
        stream = io.BytesIO()
        image.save(stream, format='PNG')
        self.assertEqual(png_slots.extract(stream.getvalue(), [20, 20])['slots'], [])

    def test_excess_components_rejected(self):
        boxes = [(2 * x, 2 * y, 2 * x, 2 * y) for y in range(5) for x in range(5)]
        with self.assertRaises(ValueError):
            png_slots.extract(self.png(boxes), [20, 20])

    def test_sixteen_bit_near_marker_is_rejected(self):
        def chunk(kind, data):
            return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))
        for color_type, pixel in [(2, (65535, 0, 65534)), (6, (65535, 0, 65535, 65534))]:
            header = struct.pack('>IIBBBBB', 1, 1, 16, color_type, 0, 0, 0)
            data = zlib.compress(b'\0' + struct.pack('>' + 'H' * len(pixel), *pixel))
            raw = b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', header) + chunk(b'IDAT', data) + chunk(b'IEND', b'')
            with self.subTest(color_type=color_type), self.assertRaises(ValueError):
                png_slots.extract(raw, [20, 20])

    def test_tessera_template_marker_self_test(self):
        template = pathlib.Path(__file__).resolve().parents[1] / 'templates' / 'two-portraits.json'
        value = json.loads(template.read_text(encoding='utf-8'))
        image = Image.new('RGB', tuple(value['trim_mm']))
        draw = ImageDraw.Draw(image)
        expected = []
        for layer in value['layers']:
            if layer['kind'] == 'photo':
                x, y, w, h = layer['rect_mm']
                expected.append([x, y, w, h])
                draw.rectangle((x, y, x + w - 1, y + h - 1), fill=(255, 0, 255))
        stream = io.BytesIO()
        image.save(stream, format='PNG')
        result = png_slots.extract(stream.getvalue(), value['trim_mm'])
        self.assertEqual([row['rect_mm'] for row in result['slots']], expected)
        self.assertEqual(result['status'], 'REVIEW_REQUIRED')
