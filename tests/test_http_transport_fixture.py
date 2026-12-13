"""Loopback-only real HTTP parser experiment. No GitHub requests or credentials."""
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from threading import Thread
import unittest
from urllib.error import HTTPError
from urllib.request import build_opener, ProxyHandler
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "tools"))
from github_rate_response import classify_response, selected_header_pairs, MAX_BODY

NOW = 1_767_225_600

class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass
    def do_GET(self):
        self.send_response_only(429 if self.path == '/duplicate' else 403)
        self.send_header('X-RateLimit-Remaining', '0')
        self.send_header('X-RateLimit-Reset', str(NOW + 90))
        self.send_header('Retry-After', '15')
        if self.path == '/duplicate':
            self.send_header('retry-after', '45')
        self.send_header('X-Unrelated-Private-Fixture', 'not-for-report')
        body = b'{"message":"You have exceeded a secondary rate limit. not-for-report"}'
        self.send_header('Content-Length', str(len(body)))
        self.end_headers(); self.wfile.write(body)

class TransportTests(unittest.TestCase):
    def setUp(self):
        self.server = HTTPServer(('127.0.0.1',0), Handler)
        self.worker = Thread(target=self.server.serve_forever, kwargs={'poll_interval':0.05}, daemon=True)
        self.worker.start(); self.addCleanup(self.close_server)
        self.opener=build_opener(ProxyHandler({}))
    def close_server(self):
        self.server.shutdown(); self.server.server_close(); self.worker.join(2)
        self.assertFalse(self.worker.is_alive())
    def fetch(self, path):
        url=f'http://127.0.0.1:{self.server.server_port}{path}'
        try:
            self.opener.open(url,timeout=2)
        except HTTPError as exc:
            with exc:
                pairs=selected_header_pairs(exc.headers)
                raw=exc.read(MAX_BODY+1)
                return classify_response(status=exc.code,header_pairs=pairs,body=raw,
                                         observed_at=NOW,now=NOW,read_only=True)
        self.fail('expected HTTP failure')
    def test_actual_http_error_headers_and_body(self):
        r=self.fetch('/primary'); self.assertEqual(r['classification'],'PRIMARY_EXHAUSTED')
        self.assertEqual(r['not_before_epoch'],NOW+90); self.assertTrue(r['secondary_reported'])
        self.assertNotIn('not-for-report',json.dumps(r)); self.assertFalse(r['retry_authorized'])
    def test_actual_duplicate_headers_not_flattened(self):
        with self.assertRaisesRegex(ValueError,'RATE_HEADER_FIELDS'):
            self.fetch('/duplicate')

if __name__ == '__main__': unittest.main(verbosity=2)
