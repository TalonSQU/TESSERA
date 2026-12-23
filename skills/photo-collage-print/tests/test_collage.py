"""Synthetic tests for offline photo collage."""
import importlib.util
import os
import tempfile
import unittest
from pathlib import Path

try:
    from PIL import Image
except ImportError:
    Image = None

file = Path(__file__).resolve().parents[1] / "scripts" / "collage.py"
spec = importlib.util.spec_from_file_location("photo_collage", file)
collage = importlib.util.module_from_spec(spec)
spec.loader.exec_module(collage)


class LayoutValidationTests(unittest.TestCase):
    def test_physical_dimensions(self):
        self.assertEqual(collage.pixels(300, 300), 3543)
        self.assertEqual(collage.pixels(400, 300), 4724)

    def test_invalid_layout_rejected_before_rendering(self):
        p = Path(".")
        for config in (
            {"size_mm": [30, 40], "dpi": 1, "frames": []},
            {"size_mm": [1, 40], "frames": []},
            {"size_mm": [30, 40], "frames": []},
        ):
            with self.subTest(config=config), self.assertRaises(ValueError):
                collage.compose(config, p, p / "out.png", p / "report.json")


@unittest.skipUnless(Image, "Pillow not installed")
class PrintCollageTests(unittest.TestCase):
    def test_sizes_sources_and_count(self):
        with tempfile.TemporaryDirectory() as directory:
            p = Path(directory)
            Image.new("RGB", (140, 70), "red").save(p / "a.png")
            Image.new("RGB", (70, 140), "blue").save(p / "b.png")
            hashes = [collage.digest(p / n) for n in ("a.png", "b.png")]
            frames = [
                {"image": "a.png", "rect_mm": [0, 0, 15, 20]},
                {"image": "b.png", "rect_mm": [15, 20, 15, 20]},
            ]
            data = collage.compose({"size_mm": [30, 40], "dpi": 300, "frames": frames},
                                   p, p / "out.png", p / "report.json")
            self.assertEqual(data["pixel_size"], [354, 472])
            self.assertEqual(data["photos"], 2)
            self.assertEqual(hashes, [collage.digest(p / n) for n in ("a.png", "b.png")])
            with Image.open(p / "out.png") as rendered:
                self.assertEqual(rendered.size, (354, 472))
                self.assertAlmostEqual(rendered.info["dpi"][0], 300, places=2)

    def test_reject_duplicates_and_overflow(self):
        with tempfile.TemporaryDirectory() as directory:
            p = Path(directory)
            Image.new("RGB", (8, 8)).save(p / "a.png")
            frame = {"image": "a.png", "rect_mm": [0, 0, 20, 20]}
            with self.assertRaises(ValueError):
                collage.compose({"size_mm": [30, 40], "frames": [frame, frame]},
                                p, p / "out.png", p / "report.json")
            with self.assertRaises(ValueError):
                collage.compose({"size_mm": [30, 40], "frames": [
                    {"image": "a.png", "rect_mm": [20, 0, 20, 20]}]},
                    p, p / "out.png", p / "report.json")

    def test_hardlinked_destinations_cannot_modify_inputs(self):
        with tempfile.TemporaryDirectory() as directory:
            p = Path(directory)
            Image.new("RGB", (20, 20), "red").save(p / "source.png")
            before = collage.digest(p / "source.png")
            try:
                os.link(p / "source.png", p / "alias.png")
            except OSError as exc:
                self.skipTest(f"hard links unavailable: {exc}")
            cfg = {"size_mm": [20, 20], "dpi": 72, "overwrite": True,
                   "frames": [{"image": "source.png", "rect_mm": [0, 0, 20, 20]}]}
            for output, report in ((p / "alias.png", p / "report.json"),
                                   (p / "out.png", p / "alias.png")):
                with self.subTest(output=output), self.assertRaises(ValueError):
                    collage.compose(cfg, p, output, report)
                self.assertEqual(collage.digest(p / "source.png"), before)

    def test_publish_does_not_clobber_without_permission(self):
        with tempfile.TemporaryDirectory() as directory:
            p = Path(directory) / "existing.png"
            p.write_bytes(b"original")
            with self.assertRaises(FileExistsError):
                collage.publish_file(p, lambda temp: temp.write_bytes(b"new"), False)
            self.assertEqual(p.read_bytes(), b"original")
            self.assertEqual(list(p.parent.iterdir()), [p])

    def test_contain_uncropped_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as directory:
            p = Path(directory)
            Image.new("RGB", (100, 20), "green").save(p / "a.png")
            cfg = {"size_mm": [30, 40], "frames": [
                {"image": "a.png", "rect_mm": [0, 0, 20, 20]}]}
            data = collage.compose(cfg, p, p / "out.png", p / "report.json")
            self.assertFalse(data["sources"][0]["cropped"])
            with Image.open(p / "out.png") as im:
                self.assertEqual(im.getpixel((10, 10)), (255, 255, 255))
            with self.assertRaises(FileExistsError):
                collage.compose(cfg, p, p / "out.png", p / "report.json")
            with self.assertRaises(ValueError):
                collage.compose(cfg, p, p / "a.png", p / "report2.json")


if __name__ == "__main__":
    unittest.main()
