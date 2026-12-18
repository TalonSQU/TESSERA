import unittest
from tools.catalog_http_frame import split_response

class HttpFrameTests(unittest.TestCase):
    def test_success(self):
        for nl in (b"\r\n", b"\n"):
            self.assertEqual(split_response(nl.join([b"HTTP/2 200", b"", b"{}"]), 100), (200, [], b"{}"))
            raw = nl.join([b"HTTP/2.0 200 OK", b"Content-Type: application/json", b"", b'{"ok":true}'])
            self.assertEqual(split_response(raw, 100), (200, [], b'{"ok":true}'))
    def test_pinned_gh_output(self):
        for raw in (b"HTTP/2.0 200 OK\nContent-Type: application/json\r\n\r\n{}",
                    b"HTTP/2.0 200 OK\n\r\n{}"):
            self.assertEqual(split_response(raw, 100), (200, [], b"{}"))

    def test_redaction(self):
        raw = b"HTTP/2 403\nAuthorization: private\nRetry-After: 30\n\n{}"
        self.assertEqual(split_response(raw, 100), (403, [("Retry-After", "30")], b"{}"))
    def test_ambiguous_frames_and_control_bytes(self):
        for raw in (b"HTTP/2 200\r\nX-Test: ok\n\n{}",
                    b"HTTP/2 200\n\nHTTP/2 403\n\n{}",
                    b"HTTP/2 403\nX-Private: x\x00z\n\n{}",
                    b"HTTP/2 100 Continue\n\n{}"):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                split_response(raw, 100)

    def test_invalid(self):
        for raw in (b"{}", b"HTTP/2 200\n bad: x\n\n{}", b"HTTP/2 200\n\n12345"):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                split_response(raw, 4)
