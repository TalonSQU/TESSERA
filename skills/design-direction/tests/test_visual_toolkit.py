"""Public CLI behavior for the local visual toolkit."""
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "visual_toolkit.py"


def run_tool(*args):
    return subprocess.run([sys.executable, "-B", str(SCRIPT), *map(str, args)],
                          capture_output=True, text=True, timeout=15)


class VisualStudioTests(unittest.TestCase):
    def test_audit_reports_locations_without_claiming_rendered_quality(self):
        with tempfile.TemporaryDirectory() as folder:
            page = Path(folder) / "screen.html"
            page.write_text('<main>\n<button class="bg-gradient-to-r">✨ Start</button>\n</main>', encoding="utf-8")
            result = run_tool("audit", page)
            self.assertEqual(result.returncode, 0, result.stderr)
            data = json.loads(result.stdout)
            self.assertEqual(data["rendered_quality"], "NOT_VERIFIED")
            self.assertTrue(any(f["rule"] == "decorative-gradient" and f["line"] == 2
                                for f in data["findings"]))

    def test_brief_records_rights_and_does_not_generate(self):
        result = run_tool("brief", "--product", "Inventory", "--audience", "Operators",
                          "--goal", "Find stock", "--subject", "Stock table", "--rights", "unknown")
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertEqual(data["generation"], "NOT_PERFORMED")
        self.assertEqual(data["rights"], "unknown")
        self.assertIn("Stock table", data["prompt"])

    def test_texture_rejects_untrusted_color(self):
        with tempfile.TemporaryDirectory() as folder:
            matrix = Path(folder) / "matrix.json"
            matrix.write_text('[[0,255]]', encoding="utf-8")
            self.assertNotEqual(run_tool("texture", matrix, "--mode", "dots",
                                         "--ink", 'red" onload="x', "--paper", "#ffffff").returncode, 0)

    def test_texture_is_deterministic_svg(self):
        with tempfile.TemporaryDirectory() as folder:
            matrix = Path(folder) / "matrix.json"
            matrix.write_text('[[0,255],[128,64]]', encoding="utf-8")
            args = ("texture", matrix, "--mode", "dots", "--ink", "#111111", "--paper", "#ffffff")
            a, b = run_tool(*args), run_tool(*args)
            self.assertEqual(a.returncode, 0, a.stderr)
            self.assertEqual(a.stdout, b.stdout)
            self.assertIn("<svg", a.stdout)

    def test_story_refuses_existing_output_before_encoder(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            out = root / "story.mp4"
            out.write_bytes(b"keep")
            manifest = root / "frames.json"
            manifest.write_text('{"version":1,"frames":[]}', encoding="utf-8")
            result = run_tool("story", manifest, "--output", out, "--encoder", root / "missing")
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(out.read_bytes(), b"keep")

    def test_story_rejects_path_escape(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            manifest = root / "frames.json"
            manifest.write_text(json.dumps({"version": 1, "frames": [
                {"path": "../outside.png", "sha256": "0"*64},
                {"path": "second.png", "sha256": "0"*64}]}), encoding="utf-8")
            result = run_tool("story", manifest, "--output", root / "story.mp4",
                              "--encoder", root / "missing")
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse((root / "story.mp4").exists())

class StoryEncoderTests(unittest.TestCase):
    @unittest.skipUnless(__import__("os").environ.get("TESSERA_TEST_ENCODER"), "encoder not requested")
    def test_real_encoder_creates_video_from_verified_frames(self):
        import os
        import zlib

        def chunk(kind, data):
            return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

        def png(rgb):
            pixels = b"".join(b"\0" + bytes(rgb) * 16 for _ in range(16))
            return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 16, 16, 8, 2, 0, 0, 0))
                    + chunk(b"IDAT", zlib.compress(pixels)) + chunk(b"IEND", b""))

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            frames = []
            for index, rgb in enumerate(((30, 30, 30), (220, 220, 220))):
                raw = png(rgb)
                name = f"frame-{index}.png"
                (root / name).write_bytes(raw)
                frames.append({"path": name, "sha256": hashlib.sha256(raw).hexdigest()})
            manifest = root / "frames.json"
            manifest.write_text(json.dumps({"version": 1, "frames": frames}), encoding="utf-8")
            output = root / "story.mp4"
            result = run_tool("story", manifest, "--output", output, "--encoder",
                              os.environ["TESSERA_TEST_ENCODER"], "--seconds", "1")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout)["transition"], "cuts")
            self.assertGreater(output.stat().st_size, 0)

class GlyphTextureTests(unittest.TestCase):
    def test_glyph_texture_uses_only_fixed_symbols(self):
        with tempfile.TemporaryDirectory() as folder:
            matrix = Path(folder) / "matrix.json"
            matrix.write_text('[[0,255]]', encoding="utf-8")
            result = run_tool("texture", matrix, "--mode", "glyphs", "--ink", "#111111",
                              "--paper", "#ffffff")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("<text", result.stdout)
            self.assertNotIn("<script", result.stdout)
