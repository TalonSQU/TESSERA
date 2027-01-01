import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

TOOLS = Path(__file__).resolve().parents[1] / "tools"
sys.path.insert(0, str(TOOLS))
import check_codex_https_marketplace as pilot


class HttpsMarketplaceTests(unittest.TestCase):
    def test_command_measurement_counts_only_observed_loopback_requests(self):
        requests = ['GET']
        ticks = iter((1_000_000, 4_500_000))
        def run(command):
            self.assertEqual(command, ['fixture'])
            requests.extend(['GET', 'POST'])
            return subprocess.CompletedProcess(command, 0, b'', b'')
        result, record = pilot.measure_command('install', ['fixture'], run, requests, lambda: next(ticks))
        self.assertEqual(result.returncode, 0)
        self.assertEqual(record, {'phase': 'install', 'elapsed_ms': 3.5, 'loopback_requests': 2, 'exit_code': 0})

    def test_only_specific_client_refusal_confirms_pin_conflict(self):
        diagnostic = b"Error: marketplace 'tessera-pilot' is already added from a different source; remove it before adding this source\n"
        for code, stderr, expected in ((1, diagnostic, True), (0, diagnostic, False),
                                       (1, b'TLS failure', False), (1, b'', False)):
            with self.subTest(code=code, stderr=stderr):
                result = subprocess.CompletedProcess([], code, b'', stderr)
                self.assertEqual(pilot.confirmed_pin_conflict(result), expected)

    def test_workspace_must_be_existing_absolute_ordinary_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertEqual(pilot.ordinary_directory(root), root)
            for path in (Path("relative"), root / "missing", Path.home(), Path(root.anchor)):
                with self.subTest(path=path), self.assertRaises(ValueError):
                    pilot.ordinary_directory(path)

    def test_redirected_workspace_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target, link = root / "target", root / "link"
            target.mkdir()
            try:
                link.symlink_to(target, target_is_directory=True)
            except OSError:
                self.skipTest("directory symlinks unavailable")
            with self.assertRaisesRegex(ValueError, "WORKSPACE_REDIRECTED"):
                pilot.ordinary_directory(link)

    def test_missing_executable_blocks_before_creating_fixture(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            result = subprocess.run([sys.executable, "-B", str(TOOLS / "check_codex_https_marketplace.py"),
                "--codex", str(root / "missing"), "--openssl", str(root / "missing"),
                "--workspace", str(root)], capture_output=True, text=True, timeout=15)
            self.assertEqual((result.returncode, json.loads(result.stdout)["reason"]), (1, "EXECUTABLE_INVALID"))
            self.assertEqual(list(root.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
