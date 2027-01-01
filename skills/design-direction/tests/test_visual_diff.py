import io
from pathlib import Path
import random
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from visual_diff import measure

try:
    from PIL import Image
except ImportError:
    Image = None


@unittest.skipIf(Image is None, 'optional Pillow unavailable')
class VisualDiffTests(unittest.TestCase):
    def png(self, size, pixels, mode='RGB'):
        image = Image.new(mode, size)
        image.putdata(pixels)
        data = io.BytesIO()
        image.save(data, format='PNG')
        return data.getvalue()

    def test_counts_only_pixels_above_threshold_and_bounds(self):
        a = self.png((2, 2), [(0, 0, 0)] * 4)
        b = self.png((2, 2), [(0, 0, 0), (3, 0, 0), (0, 0, 0), (0, 0, 9)])
        result = measure(a, b, 3)
        self.assertEqual(result['changed_pixels'], 1)
        self.assertEqual(result['bounds'], [1, 1, 2, 2])
        self.assertEqual(result['visual_quality'], 'NOT_VERIFIED')

    def test_identical_and_alpha_channels(self):
        a = self.png((1, 1), [(10, 20, 30)])
        b = self.png((1, 1), [(10, 20, 30, 255)], 'RGBA')
        c = self.png((1, 1), [(10, 20, 30, 250)], 'RGBA')
        self.assertIsNone(measure(a, b)['bounds'])
        self.assertEqual(measure(b, c)['changed_pixels'], 1)

    def test_invalid_inputs_are_rejected(self):
        a = self.png((1, 1), [(0, 0, 0)])
        b = self.png((2, 1), [(0, 0, 0)] * 2)
        for before, after, threshold in ((a, b, 0), (a, b'bad', 0), (a, a, True), (a, a, 256)):
            with self.assertRaises(ValueError):
                measure(before, after, threshold)

    def test_matches_independent_pixel_comparison(self):
        rng = random.Random(164)
        for threshold in (0, 1, 64, 128, 254, 255):
            first = [tuple(rng.randrange(256) for _ in range(4)) for _ in range(12)]
            second = [tuple(rng.randrange(256) for _ in range(4)) for _ in range(12)]
            changed = [(i % 4, i // 4) for i, (a, b) in enumerate(zip(first, second))
                       if max(abs(x - y) for x, y in zip(a, b)) > threshold]
            bounds = ([min(x for x, _ in changed), min(y for _, y in changed),
                       max(x for x, _ in changed) + 1, max(y for _, y in changed) + 1]
                      if changed else None)
            result = measure(self.png((4, 3), first, 'RGBA'), self.png((4, 3), second, 'RGBA'), threshold)
            self.assertEqual(result['changed_pixels'], len(changed))
            self.assertEqual(result['bounds'], bounds)
