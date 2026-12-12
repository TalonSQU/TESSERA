"""Pure response evidence cases; no network, sleep or credentials."""
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "tools"))
from github_rate_failure import classify_failure, MAX_EPOCH


class RateFailureTests(unittest.TestCase):
    def classify(self, **overrides):
        return classify_failure(**{"status": 403, "evidence": "HTTP_RESPONSE",
            "observed_at": 1000, "now": 1000, "read_only": True, **overrides})

    def test_primary_uses_later_of_reset_and_retry_after(self):
        for status in (403, 429):
            for delay, expected in ((30, 1100), (200, 1200)):
                result = self.classify(status=status, remaining=0, reset=1100,
                                       retry_after=delay)
                self.assertEqual(result["classification"], "PRIMARY_EXHAUSTED")
                self.assertEqual(result["not_before_epoch"], expected)
                self.assertEqual(result["decision"], "WAIT_COOLDOWN")

    def test_primary_without_reset_never_invents_availability(self):
        result = self.classify(remaining=0)
        self.assertEqual(result["classification"], "PRIMARY_EXHAUSTED")
        self.assertIsNone(result["not_before_epoch"])
        self.assertFalse(result["retry_authorized"])

    def test_positive_remaining_403_is_ambiguous(self):
        result = self.classify(remaining=4392, reset=1100)
        self.assertEqual(result["classification"], "RATE_OR_ACCESS_UNKNOWN")
        self.assertIsNone(result["not_before_epoch"])

    def test_explicit_secondary_and_unspecified_are_distinct(self):
        for status in (403, 429):
            result = self.classify(status=status, remaining=100, secondary_reported=True)
            self.assertEqual(result["classification"], "SECONDARY_REPORTED")
            self.assertEqual(result["not_before_epoch"], 1060)
        result = self.classify(status=429, remaining=100)
        self.assertEqual(result["classification"], "RATE_UNSPECIFIED")
        self.assertEqual(result["not_before_epoch"], 1060)
        result = self.classify(retry_after=120)
        self.assertEqual(result["classification"], "RATE_OR_ACCESS_UNKNOWN")
        self.assertEqual(result["not_before_epoch"], 1120)

    def test_combined_primary_and_explicit_secondary_evidence(self):
        for reset, expected in ((None, 1060), (1020, 1060), (1100, 1100)):
            result = self.classify(remaining=0, reset=reset, secondary_reported=True)
            self.assertEqual(result["classification"], "PRIMARY_EXHAUSTED")
            self.assertTrue(result["secondary_reported"])
            self.assertEqual(result["not_before_epoch"], expected)

    def test_reported_status_cannot_be_promoted_to_response(self):
        for status in (403, 429):
            result = self.classify(status=status, evidence="CLI_REPORTED")
            self.assertEqual(result["classification"], "REPORTED_STATUS_ONLY")
            self.assertIsNone(result["not_before_epoch"])
        for fields in ({"remaining": 0}, {"reset": 1100}, {"retry_after": 1},
                       {"secondary_reported": True}):
            with self.assertRaisesRegex(ValueError, "RATE_RESPONSE_REQUIRED"):
                self.classify(evidence="CLI_REPORTED", **fields)

    def test_elapsed_cooldown_does_not_authorize_retry(self):
        for now in (1060, 1100):
            result = self.classify(status=429, now=now)
            self.assertEqual(result["decision"], "REOBSERVE_OR_DIAGNOSE")
            self.assertFalse(result["retry_authorized"])

    def test_write_needs_reconciliation_even_after_cooldown(self):
        for now, expected in ((1000, "WAIT_COOLDOWN"), (1060, "RECONCILE_WRITE_OUTCOME")):
            result = self.classify(status=429, now=now, read_only=False)
            self.assertEqual(result["decision"], expected)
            self.assertTrue(result["requires_write_reconciliation"])
            self.assertFalse(result["automatic_retry"])

    def test_503_retry_after_is_not_github_rate_evidence(self):
        result = self.classify(status=503, retry_after=12, remaining=0)
        self.assertEqual(result["classification"], "SERVICE_UNAVAILABLE")
        self.assertEqual(result["not_before_epoch"], 1012)

    def test_other_statuses_not_rate_even_with_zero_remaining(self):
        for status in (401, 404, 422, 500):
            result = self.classify(status=status, remaining=0)
            self.assertEqual(result["classification"], "OTHER_HTTP_FAILURE")
            self.assertIsNone(result["not_before_epoch"])

    def test_invalid_inputs_fail_closed_with_fixed_errors(self):
        for fields in ({"status": True}, {"remaining": False}, {"reset": -1},
                       {"retry_after": "60"}, {"now": 999}, {"read_only": 1},
                       {"secondary_reported": 1}, {"evidence": "opaque"},
                       {"status": 500, "secondary_reported": True},
                       {"observed_at": MAX_EPOCH, "now": MAX_EPOCH, "retry_after": 1},
                       {"status": 429, "observed_at": MAX_EPOCH, "now": MAX_EPOCH}):
            with self.assertRaisesRegex(ValueError, "^RATE_[A-Z_]+$"):
                self.classify(**fields)

    def test_no_scope_inference_or_execution_for_any_classification(self):
        for fields in ({}, {"remaining": 0}, {"secondary_reported": True},
                       {"status": 429}, {"status": 503, "retry_after": 2},
                       {"evidence": "CLI_REPORTED"}, {"status": 401}):
            result = self.classify(**fields)
            self.assertEqual(result["scope"], "UNKNOWN")
            self.assertFalse(result["execution_authorized"])
            self.assertFalse(result["retry_authorized"])
            self.assertFalse(result["automatic_retry"])
            self.assertTrue(result["requires_fresh_observation"])


if __name__ == "__main__":
    unittest.main()
