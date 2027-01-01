import itertools
import json
import os
import pathlib
import random
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import plan_layout as planner

try:
    from PIL import Image
except ImportError:
    Image = None


class LayoutPlanTests(unittest.TestCase):
    def test_explicit_composition_preferences_and_protected_crop_fallback(self):
        sources = self.sources()
        composition = {"schema_version": 1,
                       "sources": {s["sha256"]: {"tags": ["subject-" + str(i)],
                                    "protected_px": [[0, 0, 10, 10]]}
                                   for i, s in enumerate(sources)},
                       "slots": {layer["id"]: {"preferred_tags": ["subject-" + str(3 - i)]}
                                 for i, layer in enumerate(self.template()["layers"])}}
        result = planner.plan(self.template(), sources, ["a", "b", "c", "d"],
                              fit="cover", allow_crop=True, composition=composition)
        self.assertEqual([a["source_index"] for a in result["assignments"]], [4, 3, 2, 1])
        self.assertTrue(all(f["fit"] == "contain" for f in result["layout"]["frames"]))
        self.assertIn("PROTECTED_CROP_FALLBACK", result["warnings"])
        self.assertTrue(all(a["composition"]["preference_match"] for a in result["assignments"]))

    def test_invalid_composition_is_rejected(self):
        sources = self.sources()
        composition = {"schema_version": 1,
                       "sources": {s["sha256"]: {"tags": [], "protected_px": []} for s in sources},
                       "slots": {layer["id"]: {"preferred_tags": []} for layer in self.template()["layers"]}}
        composition["sources"][sources[0]["sha256"]]["protected_px"] = [[0, 0, 5000, 1]]
        with self.assertRaisesRegex(ValueError, "COMPOSITION_REGION"):
            planner.plan(self.template(), sources, ["a", "b", "c", "d"], composition=composition)

    def template(self):
        return json.loads((ROOT / 'templates' / 'four-grid.json').read_text(encoding='utf-8'))

    def sources(self):
        return [{'oriented_px': size, 'sha256': str(i) * 64}
                for i, size in enumerate(([4000, 1000], [1000, 4000], [4000, 1000], [1000, 4000]), 1)]

    def test_assignment_matches_exhaustive_minimum(self):
        costs = [[8, 3, 5], [2, 9, 4], [6, 1, 7]]
        result = planner.minimum_assignment(costs)
        expected = min(sum(costs[i][p[i]] for i in range(3)) for p in itertools.permutations(range(3)))
        self.assertEqual(sum(costs[i][result[i]] for i in range(3)), expected)
        self.assertEqual(planner.minimum_assignment([[0, 0], [0, 0]]), [0, 1])
        rng = random.Random(17)
        for n in range(2, 7):
            costs = [[rng.randrange(20) for _ in range(n)] for _ in range(n)]
            actual = planner.minimum_assignment(costs)
            expected = min(sum(costs[i][p[i]] for i in range(n)) for p in itertools.permutations(range(n)))
            self.assertEqual(sum(costs[i][actual[i]] for i in range(n)), expected)

    def test_layout_preserves_every_source_and_defaults_to_contain(self):
        result = planner.plan(self.template(), self.sources(), ['a', 'b', 'c', 'd'])
        frames = result['layout']['frames']
        self.assertEqual({f['image'] for f in frames}, {'a', 'b', 'c', 'd'})
        self.assertTrue(all(f['fit'] == 'contain' for f in frames))
        self.assertEqual(result['status'], 'REVIEW_REQUIRED')
        self.assertEqual(result, planner.plan(self.template(), self.sources(), ['a', 'b', 'c', 'd']))

    def test_crop_requires_explicit_consent(self):
        args = (self.template(), self.sources(), ['a', 'b', 'c', 'd'])
        with self.assertRaises(ValueError):
            planner.plan(*args, fit='cover')
        result = planner.plan(*args, fit='cover', allow_crop=True)
        self.assertTrue(all(f['fit'] == 'cover' for f in result['layout']['frames']))
        self.assertIn('CROP_VISUAL_REVIEW', result['warnings'])

    def test_duplicate_count_complex_geometry_and_low_dpi(self):
        template, sources = self.template(), self.sources()
        with self.assertRaises(ValueError):
            planner.plan(template, sources[:3], ['a', 'b', 'c'])
        sources[1]['sha256'] = sources[0]['sha256']
        with self.assertRaises(ValueError):
            planner.plan(template, sources, ['a', 'b', 'c', 'd'])
        sources = self.sources()
        template['layers'][0]['rotation_deg'] = 5
        with self.assertRaises(ValueError):
            planner.plan(template, sources, ['a', 'b', 'c', 'd'])
        template = self.template()
        for source in sources:
            source['oriented_px'] = [10, 10]
        self.assertIn('LOW_DPI', planner.plan(template, sources, ['a', 'b', 'c', 'd'])['warnings'])

    def test_aspect_ratio_assignment_and_overlap(self):
        template = self.template()
        template['layers'][0]['rect_mm'] = [10, 10, 180, 90]
        template['layers'][1]['rect_mm'] = [205, 10, 80, 185]
        template['layers'][2]['rect_mm'] = [10, 205, 80, 185]
        template['layers'][3]['rect_mm'] = [105, 205, 180, 90]
        result = planner.plan(template, self.sources(), ['a', 'b', 'c', 'd'])
        self.assertIn(result['layout']['frames'][0]['image'], ('a', 'c'))
        self.assertIn(result['layout']['frames'][1]['image'], ('b', 'd'))
        template['layers'][1]['rect_mm'] = [100, 10, 80, 185]
        with self.assertRaisesRegex(ValueError, 'SLOT_OVERLAP'):
            planner.plan(template, self.sources(), ['a', 'b', 'c', 'd'])

    def test_contain_models_renderer_without_upscaling(self):
        sources = self.sources()
        for source in sources:
            source['oriented_px'] = [10, 10]
        result = planner.plan(self.template(), sources, ['a', 'b', 'c', 'd'])
        self.assertIn('LOW_DPI', result['warnings'])
        self.assertTrue(all(row['area_fraction'] < 0.001 for row in result['assignments']))

    @unittest.skipIf(Image is None, 'Pillow is optional')
    def test_tessera_template_cli_to_renderer(self):
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            photos = []
            for i, size in enumerate(((100, 200), (200, 100), (100, 200), (200, 100))):
                path = root / f'photo-😀-{i}.png'
                Image.new('RGB', size, (i * 50, 20, 40)).save(path)
                photos.append(path)
            before = [p.read_bytes() for p in photos]
            command = [sys.executable, '-B', str(ROOT / 'scripts' / 'plan_layout.py'),
                       '--template', str(ROOT / 'templates' / 'four-grid.json'), '--dpi', '72', *map(str, photos)]
            response = subprocess.run(command, capture_output=True, text=True, check=True,
                                      env={**os.environ, 'PYTHONIOENCODING': 'ascii'})
            result = json.loads(response.stdout)
            import hashlib
            metadata = {"schema_version": 1,
                        "sources": {hashlib.sha256(p.read_bytes()).hexdigest():
                                    {"tags": [], "protected_px": []} for p in photos},
                        "slots": {layer["id"]: {"preferred_tags": []}
                                  for layer in self.template()["layers"]}}
            composition = root / "composition.json"
            composition.write_text(json.dumps(metadata), encoding="utf-8")
            with_metadata = subprocess.run(command[:7] + ["--composition", str(composition)] + command[7:],
                                           capture_output=True, text=True, check=True)
            self.assertTrue(all(a["composition"]["preference_match"] is None
                                for a in json.loads(with_metadata.stdout)["assignments"]))
            spec = root / 'layout.json'
            spec.write_text(json.dumps(result['layout']), encoding='utf-8')
            subprocess.run([sys.executable, '-B', str(ROOT / 'scripts' / 'collage.py'), '--spec', str(spec),
                            '--output', str(root / 'out.png'), '--report', str(root / 'report.json')],
                           capture_output=True, check=True)
            self.assertEqual(json.loads((root / 'report.json').read_text(encoding='utf-8'))['photos'], 4)
            with Image.open(root / 'out.png') as rendered:
                # The renderer keeps this small source at its original 100×200 pixels.
                self.assertEqual(rendered.convert('RGB').tobytes().count(bytes((0, 20, 40))), 20000)
            self.assertEqual([p.read_bytes() for p in photos], before)
