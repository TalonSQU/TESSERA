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

class CaptureThemeTests(unittest.TestCase):
    def run_capture(self, root, theme, declared=None, marker=False, timeout=False):
        import contextlib
        import io
        import json
        import sys
        import types
        from types import SimpleNamespace
        from unittest.mock import MagicMock, patch

        page = MagicMock()
        page.url = 'http://127.0.0.1:3000/'
        page.goto.return_value = SimpleNamespace(ok=True)
        page.screenshot.return_value = b'synthetic screenshot'
        page.locator.return_value.inner_text.return_value = declared
        if timeout:
            page.locator.return_value.wait_for.side_effect = TimeoutError()
        context = MagicMock()
        context.new_page.return_value = page
        browser = MagicMock()
        browser.new_context.return_value = context
        playwright = MagicMock()
        playwright.chromium.launch.return_value = browser
        manager = MagicMock()
        manager.__enter__.return_value = playwright
        module = types.ModuleType('playwright.sync_api')
        module.sync_playwright = lambda: manager
        module.TimeoutError = TimeoutError
        output = root / 'capture'
        argv = ['--url', page.url, '--output', str(output), '--state', 'home',
                '--width', '390', '--height', '844', '--theme', theme]
        if marker:
            argv += ['--theme-marker-id', 'theme-id']
        stdout = io.StringIO()
        with patch.dict(sys.modules, {'playwright': types.ModuleType('playwright'),
                                      'playwright.sync_api': module}), contextlib.redirect_stdout(stdout):
            code = capture.main(argv)
        return code, json.loads(stdout.getvalue()), output, page

    def test_declared_theme_mismatch_blocks_capture(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, result, output, page = self.run_capture(Path(tmp), 'dark', 'light', marker=True)
            self.assertEqual((code, result['status']), (2, 'NOT_VERIFIED'))
            page.screenshot.assert_not_called()
            self.assertFalse(output.exists())

    def test_declared_theme_matches_before_capture(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, result, output, page = self.run_capture(Path(tmp), 'dark', ' dark\n', marker=True)
            self.assertEqual((code, result['theme_status'], result['declared_theme']),
                             (0, 'DECLARED_MATCH', 'dark'))
            self.assertTrue((output / 'capture.png').is_file())
            page.locator.assert_called_once_with('#theme-id')
            page.locator.return_value.wait_for.assert_called_once_with(state='visible', timeout=5000)
            page.screenshot.assert_called_once()

    def test_system_theme_accepts_declared_light_or_dark(self):
        for declared in ('light', 'dark'):
            with self.subTest(declared=declared), tempfile.TemporaryDirectory() as tmp:
                code, result, _, _ = self.run_capture(Path(tmp), 'system', declared, marker=True)
                self.assertEqual((code, result['theme_status'], result['declared_theme']),
                                 (0, 'DECLARED_OBSERVED', declared))

    def test_unchecked_theme_is_not_verified(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, result, _, page = self.run_capture(Path(tmp), 'light')
            self.assertEqual((code, result['theme_status']), (0, 'NOT_VERIFIED'))
            self.assertNotIn('declared_theme', result)
            page.locator.assert_not_called()

    def test_invalid_or_missing_visible_theme_blocks_capture(self):
        for declared, timeout in (('system', False), ('', False), ('dark', True)):
            with self.subTest(declared=declared, timeout=timeout), tempfile.TemporaryDirectory() as tmp:
                code, result, output, page = self.run_capture(Path(tmp), 'dark', declared,
                                                              marker=True, timeout=timeout)
                self.assertEqual((code, result['status']), (2, 'NOT_VERIFIED'))
                page.screenshot.assert_not_called()
                self.assertFalse(output.exists())
