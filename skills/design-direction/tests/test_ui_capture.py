"""Offline argument validation; no Playwright or browser needed."""
import importlib.util
from pathlib import Path
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / 'scripts/ui_capture.py'
spec = importlib.util.spec_from_file_location('ui_capture', SCRIPT)
capture = importlib.util.module_from_spec(spec)
spec.loader.exec_module(capture)


class CaptureArguments(unittest.TestCase):
    def test_local_and_new_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / 'new'
            self.assertEqual(capture.validate('http://127.0.0.1:3000/', target,
                                             'home-mobile', 390, 844, 'dark'),
                             ('http', '127.0.0.1', 3000))
            self.assertFalse(target.exists())
            self.assertEqual(capture.origin('http://[::1]:3000/'), ('http', '::1', 3000))

    def test_reject_remote_credentials_query(self):
        for url in ('https://example.com/', 'http://127.0.0.1.evil.test/',
                    'http://user@127.0.0.1/', 'http://127.0.0.1/?token=x'):
            with self.subTest(url=url), self.assertRaises(ValueError):
                capture.origin(url)

    def test_reject_existing_relative_and_invalid_state(self):
        with tempfile.TemporaryDirectory() as tmp:
            for output, state in ((Path(tmp), 'home'), (Path('relative'), 'home'),
                                  (Path(tmp) / 'new', '../escape')):
                with self.subTest(output=output), self.assertRaises(ValueError):
                    capture.validate('http://127.0.0.1/', output, state, 390, 844, 'light')
