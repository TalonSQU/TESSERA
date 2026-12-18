import unittest
from tools.catalog_http_diagnostics import classify

class HttpDiagnosticsTests(unittest.TestCase):
    def test_classes(self):
        for status, headers, expected in [
            (403, [("X-RateLimit-Remaining", "0")], "PRIMARY_LIMIT_REPORTED"),
            (429, [], "RATE_LIMIT_REPORTED"),
            (403, [("Retry-After", "60")], "COOLDOWN_REPORTED"),
            (403, [("X-RateLimit-Remaining", "4581")], "RATE_OR_ACCESS_UNKNOWN"),
            (404, [], "UNKNOWN"),
            (403, [("Retry-After", "1"), ("retry-after", "2")], "UNKNOWN"),
            (403, [("Retry-After", "private")], "UNKNOWN"),
        ]:
            with self.subTest(expected=expected):
                result = classify(status, headers)
                self.assertEqual(result["classification"], expected)
                self.assertFalse(result["retry_authorized"])
    def test_redaction(self):
        result = classify(403, [("Authorization", "private"), ("Retry-After", "30")])
        self.assertEqual(result, {"classification": "COOLDOWN_REPORTED", "retry_authorized": False, "retry_after": 30})
