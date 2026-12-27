import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import access_log_summary as logs
import toolchain
import web_quality_report as web


class ToolchainTests(unittest.TestCase):
    def test_registry_and_selection(self):
        self.assertEqual(set(toolchain.TOOLS), {'playwright-mcp', 'playwright-test', 'chrome-devtools',
            'lighthouse-ci', 'axe-core', 'comfyui', 'blender', 'gimp', 'inkscape', 'pillow', 'opencv',
            'sharp', 'fabric-js', 'three-js', 'sqlite', 'goaccess', 'owasp-zap', 'k6', 'tessera'})
        result = toolchain.plan(['accessibility'])
        self.assertEqual({r['tool'] for r in result['tools']}, {'axe-core', 'lighthouse-ci'})
        self.assertFalse(result['execution_verified'])
        self.assertEqual(len(toolchain.plan(names=['sqlite'])['tools']), 1)
        with self.assertRaises(ValueError):
            toolchain.plan(names=['unknown'])
        with self.assertRaises(ValueError):
            toolchain.plan(['unknown'])

    def test_observation_never_executes(self):
        from unittest.mock import patch
        with patch.object(subprocess, 'Popen', side_effect=AssertionError('execution')):
            self.assertEqual(toolchain.plan(names=['tessera'])['tools'][0]['availability'], 'OBSERVED')


class WebReportTests(unittest.TestCase):
    def axe(self, **overrides):
        return dict(violations=[], incomplete=[], passes=[{'id': 'label', 'nodes': [{}]}],
                    inapplicable=[], **overrides)

    def test_axe_gate_and_redaction(self):
        data = self.axe()
        data['violations'] = [{'id': 'image-alt', 'impact': 'serious', 'nodes': [{'html': 'private'}]}]
        result = web.evaluate('axe', data, b'input', fail_on_violations=True)
        self.assertEqual(result['gate'], 'FAIL')
        self.assertNotIn('private', json.dumps(result))
        self.assertEqual(result['result']['groups']['violations'][0]['nodes'], 1)

    def test_incomplete_and_empty_do_not_pass(self):
        data = self.axe()
        data['passes'] = []
        self.assertEqual(web.evaluate('axe', data, b'', fail_on_violations=True)['gate'], 'NOT_VERIFIED')
        data['incomplete'] = [{'id': 'contrast', 'nodes': []}]
        self.assertEqual(web.evaluate('axe', data, b'', fail_on_violations=True)['gate'], 'NOT_VERIFIED')

    def test_lighthouse_thresholds(self):
        data = {'categories': {'performance': {'score': 0.8}, 'seo': {'score': None}}}
        self.assertEqual(web.evaluate('lighthouse', data, b'', {'performance': 0.9})['gate'], 'FAIL')
        self.assertEqual(web.evaluate('lighthouse', data, b'', {'performance': 0.7})['gate'], 'PASS')
        self.assertEqual(web.evaluate('lighthouse', data, b'', {'seo': 0.5})['gate'], 'NOT_VERIFIED')
        data['runtimeError'] = {}
        self.assertEqual(web.evaluate('lighthouse', data, b'', {'performance': 0.7})['gate'], 'NOT_VERIFIED')

    def test_invalid_inputs(self):
        for value in (True, -1, 2, float('nan'), '1'):
            with self.subTest(value=value), self.assertRaises(ValueError):
                web.normalize_lighthouse({'categories': {'seo': {'score': value}}})
        for values in (['seo=nan'], ['bad=0.5'], ['seo=1', 'seo=0']):
            with self.subTest(values=values), self.assertRaises(ValueError):
                web.minimums(values)
        with self.assertRaises(ValueError):
            web.normalize_axe({'violations': []})

    def test_duplicate_json_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'report.json'
            path.write_text('{"a":1,"a":2}', encoding='utf-8')
            with self.assertRaises(ValueError):
                web.read_report(path)


class LogTests(unittest.TestCase):
    def test_summary_does_not_expose_requests(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'access.log'
            path.write_bytes(b'127.0.0.1 - user [01/Jan/2026:00:00:00 +0000] "GET /secret?q=token HTTP/1.1" 200 42 "-" "agent"\n'
                             b'127.0.0.1 - - [01/Jan/2026:00:00:00 +0000] "POST /orders HTTP/1.1" 500 -\ninvalid\n')
            result = logs.summarize(path)
            self.assertEqual(result['status'], {'200': 1, '500': 1})
            self.assertEqual(result['response_bytes'], 42)
            self.assertEqual(result['responses_without_byte_count'], 1)
            self.assertEqual(result['coverage'], 'PARTIAL')
            self.assertNotIn('secret', json.dumps(result))
            self.assertNotIn('127.0.0.1', json.dumps(result))

    def test_long_line_blocked(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'access.log'
            path.write_bytes(b'x' * (logs.MAX_LINE + 1))
            with self.assertRaises(ValueError):
                logs.summarize(path)


if __name__ == '__main__':
    unittest.main()
