"""Independent pixel oracle for seven uncropped synthetic photographs."""
import hashlib
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import collage

try:
    from PIL import Image, ImageChops, ImageDraw
except ImportError:
    Image = None


def difference_bounds(actual, positions, colors, altered=False):
    """Compare every pixel in strips to keep the independent oracle bounded."""
    for top in range(0, 4724, 128):
        bottom = min(top + 128, 4724)
        expected = Image.new('RGB', (3543, bottom - top), '#ffffff')
        oracle = ImageDraw.Draw(expected)
        for i, ((x, y), color) in enumerate(zip(positions, colors)):
            y -= top
            oracle.rectangle((x, y, x + 599, y + 599), fill=color)
            oracle.rectangle((x, y, x + 599, y + 59), fill=(255, 0, i))
            oracle.rectangle((x, y + 570, x + 29, y + 599), fill=(0, 255, i))
        if altered and top <= 301 < bottom:
            expected.putpixel((301, 301 - top), (1, 2, 3))
        with actual.crop((0, top, 3543, bottom)) as strip:
            with ImageChops.difference(strip, expected) as difference:
                bounds = difference.getbbox()
        expected.close()
        if bounds:
            return (bounds[0], bounds[1] + top, bounds[2], bounds[3] + top)
    return None


@unittest.skipIf(Image is None, 'Pillow is optional')
class PixelOracleTests(unittest.TestCase):
    def test_seven_photos_at_print_size_match_independent_pixels(self):
        # Coordinates below are independently specified in output pixels.
        positions = [(300, 300), (1350, 300), (2400, 300),
                     (300, 1800), (1350, 1800), (2400, 1800), (300, 3300)]
        colors = [(20 + i * 27, 40 + i * 17, 200 - i * 23) for i in range(7)]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            hashes, frames = {}, []
            for i, ((x, y), color) in enumerate(zip(positions, colors)):
                name = f'photo-{i}.png'
                source = Image.new('RGB', (600, 600), color)
                draw = ImageDraw.Draw(source)
                draw.rectangle((0, 0, 599, 59), fill=(255, 0, i))
                draw.rectangle((0, 570, 29, 599), fill=(0, 255, i))
                source.save(root / name)
                hashes[name] = hashlib.sha256((root / name).read_bytes()).hexdigest()
                frames.append({'image': name, 'rect_mm': [round(x * 25.4 / 300, 1),
                               round(y * 25.4 / 300, 1), 50.8, 50.8]})
            output = root / 'collage.png'
            report = collage.compose({'size_mm': [300, 400], 'dpi': 300, 'frames': frames},
                                     root, output, root / 'report.json')
            self.assertEqual(report['photos'], 7)
            for name, digest in hashes.items():
                self.assertEqual(hashlib.sha256((root / name).read_bytes()).hexdigest(), digest)
            with Image.open(output) as actual:
                self.assertEqual(actual.size, (3543, 4724))
                self.assertIsNone(difference_bounds(actual, positions, colors))
                # A single altered pixel must be detected by the independent oracle.
                self.assertEqual(difference_bounds(actual, positions, colors, altered=True),
                                 (301, 301, 302, 302))
