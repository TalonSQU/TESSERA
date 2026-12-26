import pathlib
import json
import struct
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'scripts'))
import extract_psd_slots as psd


def fixture(layers, size=(20, 20), pixel_channels=3, channel_payload=None):
    def pack(fmt, *values):
        return struct.pack('>' + fmt, *values)
    def section(data):
        return pack('I', len(data)) + data
    records, pixels = b'', b''
    for name, rect, flags, mask in layers:
        top, left, bottom, right = rect
        channel = b'\0\0' + bytes((bottom - top) * (right - left))
        if channel_payload is not None:
            channel = channel_payload
        pascal = bytes([len(name)]) + name.encode('ascii')
        pascal += bytes((-len(pascal)) % 4)
        extra = section(mask) + section(b'') + pascal
        records += pack('iiiiH', *rect, pixel_channels) + b''.join(pack('hI', i, len(channel)) for i in range(pixel_channels))
        records += b'8BIMnorm' + bytes([255, 0, flags, 0]) + section(extra)
        pixels += channel * pixel_channels
    info = pack('h', len(layers)) + records + pixels
    info += bytes(len(info) % 2)
    width, height = size
    header = b'8BPS' + pack('H', 1) + bytes(6) + pack('HIIHH', 3, height, width, 8, 3)
    return header + section(b'') + section(b'') + section(section(info) + section(b'')) + b'\0\0' + bytes(width * height * 3)


class PsdSlotTests(unittest.TestCase):
    def test_explicit_bounds_and_scale(self):
        raw = fixture([('photo-slot:left', (2, 1, 8, 5), 0, b''),
                       ('photo-slot:right', (10, 11, 18, 19), 0, b'')])
        result = psd.extract(raw, [200, 400])
        self.assertEqual(result['status'], 'REVIEW_REQUIRED')
        self.assertEqual(result['slots'][0]['rect_mm'], [10, 40, 40, 120])
        self.assertEqual(result['slots'][1]['rect_mm'], [110, 200, 80, 160])

    def test_hidden_and_masked_layers_are_ambiguous(self):
        raw = fixture([('photo-slot:hidden', (1, 1, 5, 5), 2, b''),
                       ('photo-slot:masked', (6, 6, 9, 9), 0, bytes(20))])
        rows = psd.extract(raw, [20, 20])['slots']
        self.assertTrue(all('rect_mm' not in row for row in rows))
        self.assertTrue(all(row['manual_review_required'] for row in rows))

    def test_truncation_duplicate_and_wrong_version(self):
        raw = fixture([('photo-slot:a', (1, 1, 3, 3), 0, b'')])
        duplicate = fixture([('photo-slot:a', (1, 1, 3, 3), 0, b''),
                             ('photo-slot:a', (4, 4, 6, 6), 0, b'')])
        for data in (raw[:40], duplicate, raw[:4] + b'\0\2' + raw[6:]):
            with self.subTest(length=len(data)), self.assertRaises(ValueError):
                psd.extract(data, [20, 20])

    def test_tessera_template_metadata_self_test(self):
        template = pathlib.Path(__file__).resolve().parents[1] / 'templates' / 'two-portraits.json'
        value = json.loads(template.read_text(encoding='utf-8'))
        layers, expected = [], []
        for layer in value['layers']:
            if layer['kind'] == 'photo':
                x, y, w, h = layer['rect_mm']
                layers.append(('photo-slot:' + layer['id'], (y, x, y + h, x + w), 0, b''))
                expected.append(layer['rect_mm'])
        result = psd.extract(fixture(layers, value['trim_mm']), value['trim_mm'])
        self.assertEqual([row['rect_mm'] for row in result['slots']], expected)

    def test_composite_truncation_and_invalid_rgb_header(self):
        raw = fixture([('photo-slot:a', (1, 1, 3, 3), 0, b'')])
        for data in (raw[:-1], raw[:-2], raw[:-1200], raw[:12] + b'\0\1' + raw[14:]):
            with self.subTest(length=len(data)), self.assertRaises(ValueError):
                psd.extract(data, [20, 20])

    def test_non_pixel_layer_is_ambiguous(self):
        raw = fixture([('photo-slot:a', (1, 1, 3, 3), 0, b'')], pixel_channels=0)
        row = psd.extract(raw, [20, 20])['slots'][0]
        self.assertNotIn('rect_mm', row)

    def test_rle_composite_framing(self):
        raw = fixture([('photo-slot:a', (1, 1, 3, 3), 0, b'')])
        rows = 20 * 3
        encoded = bytes([19]) + bytes(20)
        rle = b'\0\1' + struct.pack('>H', len(encoded)) * rows + encoded * rows
        data = raw[:-(2 + 20 * 20 * 3)] + rle
        self.assertEqual(len(psd.extract(data, [20, 20])['slots']), 1)
        with self.assertRaises(ValueError):
            psd.extract(data[:-1], [20, 20])
        invalid = b'\0\1' + struct.pack('>H', 1) * rows + b'\x80' * rows
        with self.assertRaises(ValueError):
            psd.extract(raw[:-(2 + 20 * 20 * 3)] + invalid, [20, 20])

    def test_short_layer_channel_is_rejected(self):
        raw = fixture([('photo-slot:a', (1, 1, 3, 3), 0, b'')], channel_payload=b'\0\0')
        with self.assertRaises(ValueError):
            psd.extract(raw, [20, 20])

    def test_layer_rle_and_unverified_zip(self):
        layers = [('photo-slot:a', (1, 1, 3, 3), 0, b'')]
        rle = b'\0\1' + struct.pack('>HH', 3, 3) + b'\1\0\0' * 2
        self.assertIn('rect_mm', psd.extract(fixture(layers, channel_payload=rle), [20, 20])['slots'][0])
        zipped = fixture(layers, channel_payload=b'\0\2placeholder')
        self.assertNotIn('rect_mm', psd.extract(zipped, [20, 20])['slots'][0])
