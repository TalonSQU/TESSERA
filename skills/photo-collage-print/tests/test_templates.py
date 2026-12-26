import copy
import importlib.util
import pathlib
import subprocess
import sys
import tempfile
import unittest

try:
    from PIL import Image
except ImportError:
    Image = None

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / 'scripts' / 'validate_template.py'
spec = importlib.util.spec_from_file_location('validate_template', SCRIPT)
templates = importlib.util.module_from_spec(spec)
spec.loader.exec_module(templates)


def example():
    return {'schema_version': 1, 'id': 'two-portraits', 'version': '1.0.0',
            'trim_mm': [300, 400], 'bleed_mm': 3, 'safe_mm': 5,
            'layers': [
                {'id': 'background', 'kind': 'background', 'z': 0, 'asset': 'assets/bg.png'},
                {'id': 'shape', 'kind': 'mask', 'z': 1, 'polygon': [[0, 0], [1, 0], [1, 1], [0, 1]]},
                {'id': 'first', 'kind': 'photo', 'z': 2, 'rect_mm': [10, 10, 100, 150], 'mask': 'shape'},
                {'id': 'second', 'kind': 'photo', 'z': 3, 'rect_mm': [150, 10, 100, 150]},
                {'id': 'frame', 'kind': 'overlay', 'z': 4, 'asset': 'assets/frame.png'}]}


class TemplateTests(unittest.TestCase):
    def test_valid_template(self):
        self.assertEqual(templates.validate(example())['photo_slots'], 2)

    def test_examples_and_strict_json(self):
        folder = SCRIPT.parents[1] / 'templates'
        examples = sorted(folder.glob('*.json'))
        self.assertGreaterEqual(len(examples), 2)
        for path in examples:
            self.assertEqual(templates.validate(templates.load(path.read_bytes()))['status'], 'PASS')
        for raw in (b'{"a":1,"a":2}', b'{"a":NaN}', b' ' * (templates.MAX_BYTES + 1)):
            with self.assertRaises(ValueError):
                templates.load(raw)
        self.assertFalse(templates.number(10 ** 1000))

    def test_cli_reports_bounded_error(self):
        with tempfile.TemporaryDirectory() as folder:
            path = pathlib.Path(folder) / 'invalid.json'
            path.write_text('{"schema_version":2}', encoding='utf-8')
            result = subprocess.run([sys.executable, '-B', str(SCRIPT), str(path)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 1)
            self.assertEqual(result.stderr.strip(), 'TEMPLATE_INVALID:TEMPLATE_FIELDS')

    @unittest.skipIf(Image is None, 'Pillow is optional')
    def test_transparent_mask_and_rotation(self):
        folder = SCRIPT.parents[1] / 'templates'
        value = templates.load((folder / 'two-portraits.json').read_bytes())
        self.assertEqual(value['layers'][2]['rotation_deg'], 4)
        with tempfile.TemporaryDirectory() as tmp:
            target = pathlib.Path(tmp) / 'assets'
            target.mkdir()
            value['layers'][1].pop('polygon')
            value['layers'][1]['asset'] = 'assets/missing.png'
            with self.assertRaisesRegex(ValueError, 'MASK_ASSET_MISSING'):
                templates.verify_mask_assets(value, tmp)
            image = Image.new('RGBA', (8, 8), (255, 255, 255, 255))
            image.putpixel((0, 0), (255, 255, 255, 0))
            image.save(target / 'missing.png')
            results = templates.verify_mask_assets(value, tmp)
            self.assertEqual([x['id'] for x in results], ['oval'])
            Image.new('RGBA', (8, 8), (255, 255, 255, 255)).save(target / 'missing.png')
            with self.assertRaisesRegex(ValueError, 'MASK_ASSET_ALPHA'):
                templates.verify_mask_assets(value, tmp)

    def test_invalid_inputs_fail_closed(self):
        changes = [
            lambda t: t.update(schema_version=2),
            lambda t: t.update(safe_mm=150),
            lambda t: t['layers'][0].update(asset='../private.png'),
            lambda t: t['layers'][0].update(asset='C:/private.png'),
            lambda t: t['layers'][1].update(polygon=[[0, 0], [1, 1], [0, 1], [1, 0]]),
            lambda t: t['layers'][2].update(mask='missing'),
            lambda t: t['layers'][2].update(z=3),
            lambda t: t['layers'][2].update(rect_mm=[-10, 10, 100, 150]),
            lambda t: t['layers'][2].update(rotation_deg=90),
            lambda t: t['layers'][3].update(rect_mm=[0, 0, float('nan'), 2]),
            lambda t: t['layers'].pop(3),
        ]
        for change in changes:
            with self.subTest(change=change):
                value = copy.deepcopy(example())
                change(value)
                with self.assertRaises(ValueError):
                    templates.validate(value)
