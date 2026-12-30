"""CLI contracts for visual evidence integrity and coverage."""
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/visual_review.py"


class VisualReviewTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.state = {"id": "home-dark", "viewport": {"width": 390, "height": 844}, "theme": "dark"}
        self.scope = {"version": 1, "states": [self.state]}
        self.capture = {"state_id": "home-dark", "viewport": self.state["viewport"], "theme": "dark"}
        for phase in ("before", "after"):
            data = phase.encode()
            name = phase + ".png"
            (self.root / name).write_bytes(data)
            self.capture[phase] = {"path": name, "sha256": hashlib.sha256(data).hexdigest()}
        self.evidence = {"version": 1, "captures": [self.capture], "findings": []}

    def run_cli(self, *options):
        (self.root / "scope.json").write_text(json.dumps(self.scope), encoding="utf-8")
        (self.root / "evidence.json").write_text(json.dumps(self.evidence), encoding="utf-8")
        run = subprocess.run([sys.executable, "-B", str(SCRIPT), "--scope", str(self.root / "scope.json"),
                              "--evidence", str(self.root / "evidence.json"), *options],
                             capture_output=True, text=True, check=False)
        return run.returncode, json.loads(run.stdout)

    def test_complete_evidence_does_not_claim_visual_quality(self):
        code, result = self.run_cli()
        self.assertEqual(code, 0)
        self.assertEqual(result["visual_quality"], "NOT_VERIFIED")

    def test_declared_builds_match_each_phase(self):
        self.scope["builds"] = {"before": "a" * 40, "after": "b" * 64}
        for phase, value in self.scope["builds"].items():
            self.capture[phase]["build_id"] = value
        code, result = self.run_cli("--require-build")
        self.assertEqual((code, result["build_identity"]), (0, "DECLARED_MATCH"))
        self.capture["after"]["build_id"] = "a" * 40
        self.assertEqual(self.run_cli("--require-build")[0], 1)

    def test_missing_and_invalid_builds_do_not_pass(self):
        self.assertEqual(self.run_cli("--require-build")[0], 2)
        self.scope["builds"] = {"before": "A" * 40, "after": "b" * 40}
        self.assertEqual(self.run_cli()[0], 1)
        self.scope["builds"]["before"] = "a" * 40
        self.assertEqual(self.run_cli()[0], 2)
        del self.scope["builds"]
        self.capture["before"]["build_id"] = "a" * 40
        self.assertEqual(self.run_cli()[0], 2)

    def test_strict_png_uses_bounded_profile(self):
        def chunk(kind, payload):
            return (struct.pack(">I", len(payload)) + kind + payload
                    + struct.pack(">I", zlib.crc32(kind + payload) & 0xffffffff))
        png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0))
               + chunk(b"IDAT", zlib.compress(b"\0abc")) + chunk(b"IEND", b""))
        for phase in ("before", "after"):
            (self.root / (phase + ".png")).write_bytes(png)
            self.capture[phase]["sha256"] = hashlib.sha256(png).hexdigest()
        code, result = self.run_cli("--strict-png")
        self.assertEqual(code, 0)
        self.assertEqual(result["png_profile"], "BOUNDED_RGB_RGBA_VERIFIED")
        self.assertEqual(result["visual_quality"], "NOT_VERIFIED")
        for data in (b"not PNG", png[:-1], png + b"trailing",
                     png[:-1] + bytes((png[-1] ^ 1,))):
            with self.subTest(data=data):
                (self.root / "before.png").write_bytes(data)
                self.capture["before"]["sha256"] = hashlib.sha256(data).hexdigest()
                self.assertEqual(self.run_cli("--strict-png")[0], 1)

    def test_missing_coverage_and_artifact(self):
        self.evidence["captures"] = []
        self.assertEqual(self.run_cli()[0], 2)
        self.evidence["captures"] = [self.capture]
        (self.root / "before.png").unlink()
        self.assertEqual(self.run_cli()[0], 2)

    def test_mismatch_and_duplicate_rejected(self):
        self.capture["theme"] = "light"
        self.assertEqual(self.run_cli()[0], 1)
        self.capture["theme"] = "dark"
        self.evidence["captures"].append(self.capture)
        self.assertEqual(self.run_cli()[0], 1)

    def test_hash_and_traversal_rejected(self):
        self.capture["before"]["sha256"] = "0" * 64
        self.assertEqual(self.run_cli()[0], 1)
        for name in ("../outside", "/absolute", "C:/file", "dir\\file", "file:stream"):
            with self.subTest(name=name):
                self.capture["before"]["path"] = name
                self.assertEqual(self.run_cli()[0], 1)

    def test_findings_require_known_state_severity_and_location(self):
        self.evidence["findings"] = [{"state_id": "home-dark", "severity": "major",
                                      "location": "header", "summary": "Focus obscured"}]
        self.assertEqual(self.run_cli()[0], 0)
        self.evidence["findings"][0]["location"] = ""
        self.assertEqual(self.run_cli()[0], 1)

    def test_same_file_cannot_prove_two_phases(self):
        self.capture["after"] = self.capture["before"]
        self.assertEqual(self.run_cli()[0], 1)

    def test_strict_version_and_viewport_types(self):
        self.scope["version"] = True
        self.assertEqual(self.run_cli()[0], 1)
        self.scope["version"] = 1
        self.capture["viewport"] = {"width": 390.0, "height": 844}
        self.assertEqual(self.run_cli()[0], 1)

    def test_invalid_json_and_duplicate_keys(self):
        self.run_cli()
        for content in ('{"version":1,"version":1}', '{"version":NaN}', '{broken'):
            with self.subTest(content=content):
                (self.root / "evidence.json").write_text(content, encoding="utf-8")
                run = subprocess.run([sys.executable, "-B", str(SCRIPT), "--scope", str(self.root / "scope.json"),
                                      "--evidence", str(self.root / "evidence.json")],
                                     capture_output=True, text=True, check=False)
                self.assertEqual(run.returncode, 1)
                self.assertEqual(json.loads(run.stdout)["status"], "INVALID")

    def test_oversized_artifact(self):
        with (self.root / "before.png").open("wb") as stream:
            stream.truncate(16 * 1024 * 1024 + 1)
        self.assertEqual(self.run_cli()[0], 1)

    def test_symlink_rejected_when_supported(self):
        link = self.root / "link.png"
        try:
            link.symlink_to(self.root / "before.png")
        except OSError:
            self.skipTest("symlink unavailable")
        self.capture["before"]["path"] = "link.png"
        self.assertEqual(self.run_cli()[0], 1)


if __name__ == "__main__":
    unittest.main()
