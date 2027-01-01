import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / 'skills/design-direction/scripts/narrow_browser_smoke.py'


class NarrowBrowserSmokeTest(unittest.TestCase):
    def run_smoke(self, site, browser, element='hero'):
        run = subprocess.run([sys.executable, '-B', str(SCRIPT), '--site', str(site),
                              '--browser', str(browser), '--element-id', element],
                             capture_output=True, text=True, timeout=60)
        return run.returncode, json.loads(run.stdout)

    def test_missing_browser_is_blocked(self):
        with tempfile.TemporaryDirectory() as tmp:
            site = Path(tmp) / 'site'
            site.mkdir()
            (site / 'index.html').write_text('<p>fixture</p>', encoding='utf-8')
            code, result = self.run_smoke(site, Path(tmp) / 'missing')
            self.assertEqual((code, result['status']), (2, 'NOT_VERIFIED'))

    def test_invalid_element_id_is_blocked(self):
        with tempfile.TemporaryDirectory() as tmp:
            browser = Path(tmp) / 'browser'
            browser.touch()
            code, result = self.run_smoke(Path(tmp), browser, "x');alert(1)")
            self.assertEqual((code, result['status']), (2, 'NOT_VERIFIED'))

    def test_private_site_entries_are_not_copied(self):
        with tempfile.TemporaryDirectory() as tmp:
            site = Path(tmp) / 'site'
            site.mkdir()
            (site / 'index.html').write_text('<p>fixture</p>', encoding='utf-8')
            (site / '.env').write_text('synthetic', encoding='utf-8')
            code, result = self.run_smoke(site, Path(sys.executable))
            self.assertEqual((code, result['status']), (2, 'NOT_VERIFIED'))
            self.assertEqual((site / '.env').read_text(encoding='utf-8'), 'synthetic')

    def test_browser_profile_is_rejected_before_launch(self):
        with tempfile.TemporaryDirectory() as tmp:
            site = Path(tmp) / 'site'
            site.mkdir()
            (site / 'index.html').write_text('<p>fixture</p>', encoding='utf-8')
            (site / 'Local State').write_text('synthetic', encoding='utf-8')
            code, result = self.run_smoke(site, Path(sys.executable))
            self.assertEqual((code, result['reason']), (2, 'browser profile detected'))

    def test_temporary_directory_inside_site_is_blocked(self):
        with tempfile.TemporaryDirectory() as tmp:
            site = Path(tmp) / 'site'
            site.mkdir()
            (site / 'index.html').write_text('<p>fixture</p>', encoding='utf-8')
            env = dict(os.environ, TMP=str(site), TEMP=str(site), TMPDIR=str(site))
            run = subprocess.run([sys.executable, '-B', str(SCRIPT), '--site', str(site),
                                  '--browser', sys.executable, '--element-id', 'hero'],
                                 env=env, capture_output=True, text=True, timeout=60)
            self.assertEqual((run.returncode, json.loads(run.stdout)['reason']),
                             (2, 'temporary directory inside site'))
            self.assertEqual([p.name for p in site.iterdir()], ['index.html'])

    @unittest.skipUnless(os.environ.get('TESSERA_SMOKE_BROWSER'), 'native Chromium not requested')
    def test_fully_clipped_element_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            site = Path(tmp) / 'site'
            site.mkdir()
            (site / 'index.html').write_text(
                '<div style="width:1px;height:1px;overflow:hidden">'
                '<div style="position:relative;left:20px"><img id="hero" '
                'style="width:120px;height:80px"></div></div>', encoding='utf-8')
            code, result = self.run_smoke(site, os.environ['TESSERA_SMOKE_BROWSER'])
            self.assertEqual((code, result['status']), (1, 'FAIL'), result)

    @unittest.skipUnless(os.environ.get('TESSERA_SMOKE_BROWSER'), 'native Chromium not requested')
    def test_native_collapsed_and_visible_image(self):
        with tempfile.TemporaryDirectory() as tmp:
            site = Path(tmp) / 'site'
            site.mkdir()
            for width, expected in ((0, 'FAIL'), (120, 'PASS')):
                (site / 'index.html').write_text(
                    f'<img id="hero" src="data:image/svg+xml,%3Csvg xmlns=%27http://www.w3.org/2000/svg%27 width=%27120%27 height=%2780%27/%3E" style="width:{width}px;height:80px">',
                    encoding='utf-8')
                code, result = self.run_smoke(site, os.environ['TESSERA_SMOKE_BROWSER'])
                self.assertEqual(result['status'], expected, result)
                self.assertEqual(code, 0 if expected == 'PASS' else 1)
                self.assertEqual(result['viewport']['width'], 390)
