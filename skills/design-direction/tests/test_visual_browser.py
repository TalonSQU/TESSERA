"""Opt-in native browser check against a disposable loopback fixture."""
import hashlib
import http.server
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


class Fixture(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        build = "a" * 40 if self.path == "/before" else "b" * 40
        body = ("<!doctype html><meta charset=utf-8><title>TESSERA catalog fixture</title>"
                "<main><span id=theme-marker>light</span><h1 id=screen-ready>Skill catalog</h1>" +
                "<span id=build-marker>" + build + "</span>" +
                ("<button>Search</button>" if self.path == "/before" else
                 "<label>Search skills<input></label>") +
                "<div style=\"height:1800px\">Lower section</div></main>"
                "<script>fetch('/write',{method:'POST'}).catch(()=>{})</script>").encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_):
        pass

    def do_POST(self):
        self.server.writes += 1
        self.send_response(204)
        self.end_headers()


@unittest.skipUnless(os.environ.get("TESSERA_UI_BROWSER"), "native browser not requested")
class BrowserCaptureTests(unittest.TestCase):
    def test_theme_marker_on_real_page(self):
        with http.server.ThreadingHTTPServer(("127.0.0.1", 0), Fixture) as server:
            server.writes = 0
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                with tempfile.TemporaryDirectory() as tmp:
                    for theme, expected_code, expected_status in (
                            ("light", 0, "CAPTURED"), ("dark", 2, "NOT_VERIFIED")):
                        output = Path(tmp) / theme
                        run = subprocess.run(
                            [sys.executable, "-B", str(SCRIPTS / "ui_capture.py"),
                             "--url", f"http://127.0.0.1:{server.server_port}/before",
                             "--output", str(output), "--state", "home",
                             "--width", "390", "--height", "844", "--theme", theme,
                             "--theme-marker-id", "theme-marker",
                             "--browser-executable", os.environ["TESSERA_UI_BROWSER"]],
                            capture_output=True, text=True, timeout=60, check=False)
                        self.assertEqual(run.returncode, expected_code, run.stdout)
                        result = json.loads(run.stdout)
                        self.assertEqual(result["status"], expected_status)
                        self.assertEqual(output.exists(), expected_code == 0)
                        if expected_code == 0:
                            self.assertEqual(result["theme_status"], "DECLARED_MATCH")
                            self.assertEqual(result["declared_theme"], "light")
                        else:
                            self.assertEqual(result["reason"], "theme marker mismatch")
            finally:
                server.shutdown()
                thread.join(timeout=5)

    def test_capture_pair_and_verify(self):
        with http.server.ThreadingHTTPServer(("127.0.0.1", 0), Fixture) as server:
            server.writes = 0
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                with tempfile.TemporaryDirectory() as tmp:
                    root = Path(tmp)
                    viewport = {"width": 390, "height": 844}
                    capture = {"state_id": "home-light", "viewport": viewport, "theme": "light"}
                    builds = {"before": "a" * 40, "after": "b" * 40}
                    for phase in ("before", "after"):
                        output = root / phase
                        run = subprocess.run(
                            [sys.executable, "-B", str(SCRIPTS / "ui_capture.py"),
                             "--url", f"http://127.0.0.1:{server.server_port}/{phase}",
                             "--output", str(output), "--state", "home-light",
                             "--width", "390", "--height", "844", "--theme", "light",
                             "--ready-id", "screen-ready", "--build-id", builds[phase],
                             "--build-marker-id", "build-marker",
                             "--browser-executable", os.environ["TESSERA_UI_BROWSER"]],
                            capture_output=True, text=True, timeout=60, check=False)
                        self.assertEqual(run.returncode, 0, run.stdout)
                        png = (output / "capture.png").read_bytes()
                        self.assertTrue(png.startswith(b"\x89PNG\r\n\x1a\n"))
                        metadata = json.loads((output / "capture.json").read_text(encoding="utf-8"))
                        digest = hashlib.sha256(png).hexdigest()
                        self.assertEqual(metadata["artifact"]["sha256"], digest)
                        self.assertEqual(metadata["ready_id"], "screen-ready")
                        self.assertEqual(metadata["artifact"]["build_id"], builds[phase])
                        self.assertEqual(metadata["build_marker_status"], "DECLARED_MATCH")
                        self.assertGreaterEqual(metadata["activity"]["blocked_requests"], 1)
                        capture[phase] = {"path": phase + "/capture.png", "sha256": digest, "build_id": metadata["artifact"]["build_id"]}
                    missing = root / "missing"
                    run = subprocess.run(
                        [sys.executable, "-B", str(SCRIPTS / "ui_capture.py"),
                         "--url", f"http://127.0.0.1:{server.server_port}/before",
                         "--output", str(missing), "--state", "home-missing",
                         "--width", "390", "--height", "844", "--theme", "light",
                         "--ready-id", "absent", "--ready-timeout-ms", "200",
                         "--browser-executable", os.environ["TESSERA_UI_BROWSER"]],
                        capture_output=True, text=True, timeout=60, check=False)
                    self.assertEqual(run.returncode, 2, run.stdout)
                    self.assertEqual(json.loads(run.stdout)["status"], "NOT_VERIFIED")
                    self.assertFalse(missing.exists())
                    for marker, build, reason in (("build-marker", "b" * 40, "build marker mismatch"),
                                                  ("absent", "a" * 40, "build marker timed out")):
                        output = root / ("reject-" + marker)
                        run = subprocess.run(
                            [sys.executable, "-B", str(SCRIPTS / "ui_capture.py"),
                             "--url", f"http://127.0.0.1:{server.server_port}/before",
                             "--output", str(output), "--state", "home-reject",
                             "--width", "390", "--height", "844", "--theme", "light",
                             "--build-id", build, "--build-marker-id", marker,
                             "--ready-timeout-ms", "500",
                             "--browser-executable", os.environ["TESSERA_UI_BROWSER"]],
                            capture_output=True, text=True, timeout=60, check=False)
                        self.assertEqual(run.returncode, 2, run.stdout)
                        self.assertEqual(json.loads(run.stdout)["reason"], reason)
                        self.assertFalse(output.exists())
                    full = root / "full"
                    run = subprocess.run(
                        [sys.executable, "-B", str(SCRIPTS / "ui_capture.py"),
                         "--url", f"http://127.0.0.1:{server.server_port}/before",
                         "--output", str(full), "--state", "home-full",
                         "--width", "390", "--height", "844", "--theme", "light",
                         "--full-page", "--scroll-lazy",
                         "--browser-executable", os.environ["TESSERA_UI_BROWSER"]],
                        capture_output=True, text=True, timeout=60, check=False)
                    self.assertEqual(run.returncode, 0, run.stdout)
                    metadata = json.loads((full / "capture.json").read_text(encoding="utf-8"))
                    self.assertGreater(metadata["full_page"]["steps"], 0)
                    self.assertTrue(metadata["full_page"]["reached_end"])
                    self.assertGreater(metadata["full_page"]["height"], 844)
                    self.assertEqual(server.writes, 0)
                    self.assertNotEqual(capture["before"]["sha256"], capture["after"]["sha256"])
                    scope = {"version": 1, "builds": builds, "states": [{"id": "home-light",
                             "viewport": viewport, "theme": "light"}]}
                    evidence = {"version": 1, "captures": [capture], "findings": []}
                    (root / "scope.json").write_text(json.dumps(scope), encoding="utf-8")
                    (root / "evidence.json").write_text(json.dumps(evidence), encoding="utf-8")
                    result = subprocess.run(
                        [sys.executable, "-B", str(SCRIPTS / "visual_review.py"),
                         "--scope", str(root / "scope.json"), "--evidence", str(root / "evidence.json"),
                         "--require-build"],
                        capture_output=True, text=True, timeout=30, check=False)
                    self.assertEqual(result.returncode, 0, result.stdout)
                    self.assertEqual(json.loads(result.stdout)["visual_quality"], "NOT_VERIFIED")
                    self.assertEqual(json.loads(result.stdout)["build_identity"], "DECLARED_MATCH")
            finally:
                server.shutdown()
                thread.join(timeout=5)


if __name__ == "__main__":
    unittest.main()
