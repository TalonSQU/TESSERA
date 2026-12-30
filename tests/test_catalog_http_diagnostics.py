import unittest
from tools.catalog_http_diagnostics import classify, reported_cli_rate_reason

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

    def test_cli_reason_is_bounded_and_never_returns_raw_text(self):
        for raw, expected in [
            ("gh: You have exceeded a secondary rate limit. (HTTP 403)", "SECONDARY_LIMIT_REPORTED"),
            (b"API rate limit exceeded for private", "PRIMARY_LIMIT_REPORTED"),
            ("Resource not accessible by integration", "ACCESS_REPORTED"),
            ("HTTP 403", "UNKNOWN"),
            ("secondary rate limit and API rate limit exceeded", "UNKNOWN"),
            ("x" * 65537, "UNKNOWN"),
            (None, "UNKNOWN"),
        ]:
            with self.subTest(expected=expected):
                self.assertEqual(reported_cli_rate_reason(raw), expected)
