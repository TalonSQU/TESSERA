import json
import unittest
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "tools"))
from github_rate_response import classify_response

SECONDARY = json.dumps({"message": "You have exceeded a secondary rate limit. private-fixture"}).encode()
NOW = 1_767_225_600  # 2026-01-01 00:00:00 UTC

class ResponseTests(unittest.TestCase):
    def run_case(self, status=403, pairs=(), body=None, now=NOW, read_only=True):
        result = classify_response(status=status, header_pairs=pairs, body=body,
                                   observed_at=NOW, now=now, read_only=read_only)
        self.assertFalse(result['retry_authorized']); self.assertFalse(result['execution_authorized'])
        self.assertEqual(result['scope'], 'UNKNOWN')
        self.assertNotIn('private-fixture', json.dumps(result))
        return result

    def test_primary(self):
        r=self.run_case(pairs=[('X-RateLimit-Remaining','0'),('x-ratelimit-reset',str(NOW+180))])
        self.assertEqual((r['classification'],r['not_before_epoch']),('PRIMARY_EXHAUSTED',NOW+180))
    def test_combined_max(self):
        for reset,retry in ((10,90),(90,10)):
            r=self.run_case(pairs=[('x-ratelimit-remaining','0'),('x-ratelimit-reset',str(NOW+reset)),('Retry-After',str(retry))],body=SECONDARY)
            self.assertEqual(r['not_before_epoch'],NOW+90); self.assertTrue(r['secondary_reported'])
    def test_secondary_minimum(self):
        r=self.run_case(body=SECONDARY); self.assertEqual((r['classification'],r['not_before_epoch']),('SECONDARY_REPORTED',NOW+60))
    def test_secondary_requires_explicit_same_message(self):
        for body in (b'{"message":"not a secondary rate limit"}', b'{"message":"Forbidden","note":"You have exceeded a secondary rate limit"}', b'<html>You have exceeded a secondary rate limit</html>', b'{"message":"You have exceeded a secondary rate limit.","message":"Forbidden"}'):
            r=self.run_case(body=body); self.assertFalse(r['secondary_reported']); self.assertEqual(r['classification'],'RATE_OR_ACCESS_UNKNOWN')
    def test_429_without_specific_evidence(self):
        r=self.run_case(429); self.assertEqual((r['classification'],r['not_before_epoch']),('RATE_UNSPECIFIED',NOW+60))
    def test_unknown_403_wait_not_cause(self):
        r=self.run_case(pairs=[('retry-after','20')]); self.assertEqual((r['classification'],r['decision']),('RATE_OR_ACCESS_UNKNOWN','WAIT_COOLDOWN'))
    def test_service_wait(self):
        r=self.run_case(503,[('retry-after','15')],SECONDARY); self.assertEqual(r['classification'],'SERVICE_UNAVAILABLE'); self.assertFalse(r['secondary_reported'])
    def test_http_date(self):
        r=self.run_case(503,[('Retry-After','Thu, 01 Jan 2026 00:02:00 GMT')]); self.assertEqual(r['not_before_epoch'],NOW+120)
    def test_clock_discrepancy_conservative(self):
        r=self.run_case(503,[('Retry-After','Thu, 01 Jan 2026 00:02:00 GMT'),('Date','Wed, 31 Dec 2025 23:59:00 GMT')]); self.assertEqual(r['not_before_epoch'],NOW+180)
        r=self.run_case(503,[('Retry-After','Thu, 01 Jan 2026 00:02:00 GMT'),('Date','Thu, 01 Jan 2026 00:01:00 GMT')]); self.assertEqual(r['not_before_epoch'],NOW+120)
    def test_expired_date_not_authority(self):
        r=self.run_case(503,[('Retry-After','Wed, 31 Dec 2025 23:59:00 GMT')],read_only=False); self.assertEqual(r['decision'],'RECONCILE_WRITE_OUTCOME')
    def test_duplicate_headers_refused(self):
        with self.assertRaisesRegex(ValueError,'RATE_HEADER_FIELDS'):
            self.run_case(pairs=[('retry-after','1'),('Retry-After','2')])
    def test_bad_values_and_unknown_headers(self):
        for pairs in ([('retry-after','1, 2')],[('retry-after','-1')],[('x-ratelimit-remaining','1.0')],[('x-ratelimit-reset','9'*17)],[('retry-after','1\r\n')],[('authorization','private-fixture')],[('retry-after','Fri, 01 Jan 2026 00:02:00 GMT')],[('retry-after','Thu, 01 Jan 2026 00:02:00 GMT'),('date','wrong')]):
            with self.subTest(pairs=pairs), self.assertRaises(ValueError): self.run_case(pairs=pairs)
    def test_missing_reset_not_invented(self):
        r=self.run_case(pairs=[('x-ratelimit-remaining','0')]); self.assertIsNone(r['not_before_epoch']); self.assertFalse(r['primary_reset_observed'])
    def test_invalid_body_size(self):
        with self.assertRaisesRegex(ValueError,'RATE_BODY_SIZE'): self.run_case(body=b'x'*65537)
    def test_body_parse_failure_retains_primary_evidence(self):
        r=self.run_case(pairs=[('x-ratelimit-remaining','0'),('x-ratelimit-reset',str(NOW+180))],body=b'bad'); self.assertEqual(r['classification'],'PRIMARY_EXHAUSTED'); self.assertEqual(r['body_observation'],'UNPARSED')
    def test_retry_expiry_does_not_repeat_write(self):
        r=self.run_case(pairs=[('retry-after','5')],now=NOW+10,read_only=False); self.assertEqual(r['decision'],'RECONCILE_WRITE_OUTCOME'); self.assertTrue(r['requires_write_reconciliation'])

if __name__ == '__main__': unittest.main(verbosity=2)
