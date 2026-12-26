import hashlib
from pathlib import Path
import struct
import sys
import unittest
import zlib

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import edit_photo as editor


class ContractTests(unittest.TestCase):
    def policy(self):
        raw = b'authorized fixture'
        return raw, {'schema_version': 1, 'source_sha256': hashlib.sha256(raw).hexdigest(),
                     'source_kind': 'synthetic', 'authorized': True, 'retain_icc': False,
                     'coordinate_space': editor.COORDINATES, 'allowed_operations': ['crop', 'rotate'],
                     'protected': [[1, 1, 3, 3]]}

    def test_scope_binds_policy_and_protected_regions(self):
        raw, policy = self.policy()
        approved = editor.sha(editor.canonical(policy))
        recipe = {'schema_version': 1, 'crop': [1, 1, 4, 4], 'rotate_cw': 90}
        self.assertEqual(editor.scope(policy, recipe, raw, (4, 4), approved, None), (1, 1, 4, 4))
        policy['protected'] = []
        with self.assertRaises(ValueError):
            editor.scope(policy, recipe, raw, (4, 4), approved, None)

    def test_scope_rejects_unauthorized_crop(self):
        raw, policy = self.policy()
        policy['allowed_operations'] = []
        recipe = {'schema_version': 1, 'crop': [1, 1, 4, 4], 'rotate_cw': 0}
        with self.assertRaises(ValueError):
            editor.scope(policy, recipe, raw, (4, 4), editor.sha(editor.canonical(policy)), None)

    def test_json_rejects_duplicates_and_nonfinite_values(self):
        for raw in (b'{"x":1,"x":2}', b'{"x":NaN}'):
            with self.assertRaises(ValueError):
                editor.parse_json(raw)

    def test_png_framing_rejects_trailing_data(self):
        def chunk(kind, payload):
            return struct.pack('>I', len(payload)) + kind + payload + struct.pack('>I', zlib.crc32(kind + payload))
        header = chunk(b'IHDR', struct.pack('>IIBBBBB', 1, 1, 8, 2, 0, 0, 0))
        data = zlib.compress(b'\x00\x11\x22\x33')
        signature = b'\x89PNG\r\n\x1a\n'
        raw = signature + header + chunk(b'IDAT', data) + chunk(b'IEND', b'')
        editor.source_png(raw)
        for invalid in (raw + b'trailer', signature + header + chunk(b'IDAT', data + b'trailer') + chunk(b'IEND', b'')):
            with self.assertRaises(ValueError):
                editor.source_png(invalid)
