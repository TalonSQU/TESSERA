import hashlib
from datetime import date
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "tools/publication_image_export.py"


def chunk(kind, data):
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xffffffff)


def png(width, height, rows, color=2):
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, color, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(b"".join(rows))) + chunk(b"IEND", b""))


def pixels(blob):
    width, height, _, color, _, _, _ = struct.unpack_from(">IIBBBBB", blob, 16)
    pos, parts = 8, []
    while pos < len(blob):
        size, kind = struct.unpack_from(">I4s", blob, pos)
        if kind == b"IDAT":
            parts.append(blob[pos + 8:pos + 8 + size])
        pos += size + 12
    raw = zlib.decompress(b"".join(parts))
    channels = 3 if color == 2 else 4
    stride = width * channels + 1
    assert all(raw[y * stride] == 0 for y in range(height))
    return width, height, channels, raw, stride


class ExportTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = self.root / "source.png"
        self.output = self.root / "output.png"
        self.blob = png(4, 2, [b"\0" + bytes([255, 0, 0, 0, 255, 0, 0, 0, 255, 255, 255, 0])] * 2)
        self.source.write_bytes(self.blob)

    def cli(self, *extra, platform="vk", surface="feed", digest=None):
        digest = digest or hashlib.sha256(self.blob).hexdigest()
        return subprocess.run([sys.executable, "-B", str(SCRIPT), "--source", str(self.source),
            "--output", str(self.output), "--sha256", digest, "--platform", platform,
            "--surface", surface, *extra], capture_output=True, text=True, timeout=30)

    def test_feed_crop_exports_actual_pixels(self):
        run = self.cli()
        self.assertEqual(run.returncode, 0, run.stderr)
        report = json.loads(run.stdout)
        self.assertEqual(report["crop"], [1, 0, 3, 2])
        self.assertEqual(report["publication"], "NOT_RUN")
        w, h, channels, raw, stride = pixels(self.output.read_bytes())
        self.assertEqual((w, h, channels), (1080, 1080, 3))
        self.assertEqual(raw[1:4], bytes([0, 255, 0]))
        self.assertEqual(raw[1 + 1079 * 3:1 + 1080 * 3], bytes([0, 0, 255]))
        self.assertEqual(report["output_sha256"], hashlib.sha256(self.output.read_bytes()).hexdigest())

    def test_story_and_fail_closed(self):
        run = self.cli(platform="vk", surface="story")
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(pixels(self.output.read_bytes())[:2], (1080, 1920))
        before = self.output.read_bytes()
        self.assertNotEqual(self.cli().returncode, 0)
        self.assertEqual(self.output.read_bytes(), before)

    def test_png_filters_and_alpha_preserved(self):
        sys.path.insert(0, str(ROOT))
        from tools.publication_image_export import export_png
        for channels in (3, 4):
            rows = [bytes((y * 41 + x * 17 + 13) % 256 for x in range(5 * channels))
                    for y in range(5)]
            encoded = []
            for mode, row in enumerate(rows):
                previous = rows[mode - 1] if mode else bytes(len(row))
                filtered = bytearray()
                for i, value in enumerate(row):
                    a = row[i - channels] if i >= channels else 0
                    b = previous[i]
                    c = previous[i - channels] if i >= channels else 0
                    p = a + b - c
                    paeth = min((a, b, c), key=lambda v: abs(p - v))
                    predictor = (0, a, b, (a + b) // 2, paeth)[mode]
                    filtered.append((value - predictor) % 256)
                encoded.append(bytes([mode]) + filtered)
            source = png(5, 5, encoded, 2 if channels == 3 else 6)
            output, report = export_png(source, hashlib.sha256(source).hexdigest(),
                                       "telegram", "feed", [], date(2026, 12, 18))
            w, h, count, raw, stride = pixels(output)
            self.assertEqual((w, h, count), (1080, 1080, channels))
            for y in range(5):
                for x in range(5):
                    index = (y * 216 + 108) * stride + 1 + (x * 216 + 108) * channels
                    self.assertEqual(raw[index:index + channels], rows[y][x * channels:(x + 1) * channels])
            self.assertEqual(report["native_preview"], "NOT_VERIFIED")

    def test_telegram_story_requires_current_rules(self):
        sys.path.insert(0, str(ROOT))
        from tools.publication_image_export import export_png
        digest = hashlib.sha256(self.blob).hexdigest()
        _, report = export_png(self.blob, digest, "telegram", "story", [], date(2026, 12, 18))
        self.assertEqual(report["story_rules"], "DECLARED_LIMITS_PASS")
        with self.assertRaisesRegex(ValueError, "story rules"):
            export_png(self.blob, digest, "telegram", "story", [], date(2027, 1, 18))

    def test_wrong_digest_and_clipped_region_leave_no_output(self):
        for args in (("--sha256", "0" * 64), ("--region", "0,0,1,1")):
            with self.subTest(args=args):
                run = self.cli(*args)
                self.assertNotEqual(run.returncode, 0)
                self.assertFalse(self.output.exists())

    def test_downsampling_cannot_erase_protected_region(self):
        row = b"\0" + bytes(1081 * 3)
        self.blob = png(1081, 1081, [row] * 1081)
        self.source.write_bytes(self.blob)
        run = self.cli("--region", "1080,1080,1081,1081")
        self.assertNotEqual(run.returncode, 0)
        self.assertFalse(self.output.exists())

    def test_downsampling_keeps_sampled_protected_region(self):
        row = b"\0" + bytes(1081 * 3)
        self.blob = png(1081, 1081, [row] * 1081)
        self.source.write_bytes(self.blob)
        run = self.cli("--region", "0,0,1,1")
        self.assertEqual(run.returncode, 0, run.stderr)


if __name__ == "__main__":
    unittest.main()
