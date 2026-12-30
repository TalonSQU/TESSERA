"""Offline argument validation; no Playwright or browser needed."""
import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock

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

    def test_build_marker_requires_exact_declared_identity(self):
        for build, marker in ((None, 'build'), ('a' * 40, None), ('A' * 40, 'build'),
                              ('a' * 40, '#build'), ('bad', 'build')):
            with self.subTest(build=build, marker=marker), self.assertRaises(ValueError):
                capture.validate_build_marker(build, marker)
        capture.validate_build_marker(None, None)
        capture.validate_build_marker('a' * 40, 'build-id')
        page = Mock()
        marker = page.locator.return_value
        marker.inner_text.return_value = 'a' * 40 + '\n'
        capture.check_build_marker(page, 'a' * 40, 'build-id', 1000)
        page.locator.assert_called_once_with('#build-id')
        marker.wait_for.assert_called_once_with(state='visible', timeout=1000)
        marker.inner_text.return_value = 'b' * 40
        with self.assertRaises(capture.BuildMismatch):
            capture.check_build_marker(page, 'a' * 40, 'build-id', 1000)

    def test_ready_id_validation_and_wait(self):
        for value in (None, 'screen-ready', 'Ready_1'):
            capture.validate_ready_id(value)
        for value in ('', '#ready', 'a b', 'x' * 65, '1ready'):
            with self.subTest(value=value), self.assertRaises(ValueError):
                capture.validate_ready_id(value)
        page = Mock()
        capture.wait_for_ready(page, None, 1000)
        page.locator.assert_not_called()
        capture.wait_for_ready(page, 'screen-ready', 1000)
        page.locator.assert_called_once_with('#screen-ready')
        page.locator.return_value.wait_for.assert_called_once_with(state='visible', timeout=1000)
