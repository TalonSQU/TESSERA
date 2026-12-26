import json
import pathlib
import sys
import unittest

SCRIPTS = pathlib.Path(__file__).resolve().parents[1] / 'scripts'
sys.path.insert(0, str(SCRIPTS))
import extract_slots as slots

SVG = b'''<svg xmlns="http://www.w3.org/2000/svg" width="300mm" height="400mm" viewBox="0 0 300 400">
<g><rect data-photo-slot="left" x="10" y="20" width="100" height="150"/></g>
<rect data-photo-slot="right" x="150" y="20" width="100" height="150"/>
</svg>'''


class SlotExtractionTests(unittest.TestCase):
    def test_svg_rect_defaults_missing_coordinates_to_zero(self):
        raw = SVG.replace(b'x="10" y="20" ', b'')
        result = slots.extract(raw, 'svg')
        self.assertEqual(result['slots'][0]['rect_mm'], [0, 0, 100, 150])
        invalid = SVG.replace(b'x="10"', b'x="invalid"')
        self.assertEqual(slots.extract(invalid, 'svg')['slots'][0]['reason'], 'INVALID_GEOMETRY')

    def test_explicit_svg_slots_require_review(self):
        result = slots.extract(SVG, 'svg')
        self.assertEqual(result['status'], 'REVIEW_REQUIRED')
        self.assertEqual(result['slots'][0]['rect_mm'], [10, 20, 100, 150])
        self.assertEqual(result['slots'][0]['confidence'], 1.0)
        self.assertTrue(all(x['manual_review_required'] for x in result['slots']))

    def test_transformed_and_rounded_slots_are_ambiguous(self):
        raw = SVG.replace(b'<g>', b'<g transform="translate(10 0)">').replace(b'right" x=', b'right" rx="4" x=')
        result = slots.extract(raw, 'svg')
        self.assertTrue(all(x['confidence'] == 0 for x in result['slots']))
        self.assertTrue(all('rect_mm' not in x for x in result['slots']))

    def test_overlap_is_reported_for_manual_review(self):
        raw = SVG.replace(b'x="150"', b'x="50"')
        result = slots.extract(raw, 'svg')
        self.assertEqual(result['overlapping_bounds'], [['left', 'right']])
        self.assertTrue(result['manual_review_required'])

    def test_rotated_json_bounds_are_reviewed(self):
        value = json.loads((SCRIPTS.parent / 'templates' / 'four-grid.json').read_text(encoding='utf-8'))
        value['layers'][0].update(rect_mm=[20, 20, 100, 100], rotation_deg=10)
        value['layers'][1].update(rect_mm=[90, 30, 100, 100])
        result = slots.extract(json.dumps(value).encode(), 'json')
        self.assertIn(['top-left', 'top-right'], result['overlapping_bounds'])
        self.assertTrue(result['manual_review_required'])

    def test_unsafe_duplicate_and_unscaled_svg_rejected(self):
        for raw in (b'<!DOCTYPE svg [<!ENTITY x "a">]>' + SVG,
                    SVG.replace(b'right', b'left'), SVG.replace(b'0 0 300 400', b'0 0 600 800'),
                    SVG.replace(b'<g>', b'<style>rect {transform:scale(2)}</style><g>')):
            with self.subTest(raw=raw[:30]), self.assertRaises(ValueError):
                slots.extract(raw, 'svg')

    def test_json_template_and_no_markers(self):
        example = SCRIPTS.parent / 'templates' / 'four-grid.json'
        result = slots.extract(example.read_bytes(), 'json')
        self.assertEqual(len(result['slots']), 4)
        raw = b'<svg xmlns="http://www.w3.org/2000/svg" width="300mm" height="400mm" viewBox="0 0 300 400"/>'
        self.assertEqual(slots.extract(raw, 'svg')['slots'], [])
