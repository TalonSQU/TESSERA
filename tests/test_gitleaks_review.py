"""Offline checks for Gitleaks' bounded, redacted report contract."""
import collections
import json
import pathlib
import re
import sys
import unittest
from unittest.mock import patch

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import check_gitleaks_review as g


class GitleaksReviewTests(unittest.TestCase):
    log = b"INF scanned ~15 bytes (15) in 1ms\nINF no leaks found\n"

    def parse(self, rows, rc=0, log=None, size=15):
        return g.parse_scan(json.dumps(rows).encode(), self.log if log is None else log, rc, size)

    def test_deadline_boundary(self):
        for elapsed in (g.MAX_SECONDS, g.MAX_SECONDS + 1):
            with self.subTest(elapsed=elapsed), patch.object(g.time, "monotonic", return_value=elapsed):
                with self.assertRaisesRegex(g.InstallCheckError, "GITLEAKS_TOTAL_TIMEOUT"):
                    g.check_deadline(0)
        with patch.object(g.time, "monotonic", return_value=g.MAX_SECONDS - 0.01):
            g.check_deadline(0)

    def test_inventory_preserves_coverage_and_scopes(self):
        def fake_scan(cli, temp, env, data):
            return collections.Counter({"example": 1}), b"", b""

        with patch.object(g, "scan", side_effect=fake_scan):
            counts, scanned, empty, size = g.scan_inventory(
                None, None, None, {"tests/a": b"abc", "src/b": b"xy", "empty": b""},
                g.time.monotonic())
        self.assertEqual(counts, {("tests", "example"): 1, ("other", "example"): 1})
        self.assertEqual((scanned, empty, size), (2, 1, 5))

    def test_inventory_failure_stops_later_windows(self):
        with patch.object(g, "scan", side_effect=g.InstallCheckError("SCAN_FAILED")) as scan:
            with self.assertRaisesRegex(g.InstallCheckError, "SCAN_FAILED"):
                g.scan_inventory(None, None, None,
                                 {str(i): b"x" for i in range(g.WORKERS * 2)},
                                 g.time.monotonic())
            self.assertLessEqual(scan.call_count, g.WORKERS)

    def test_fixed_scan_arguments(self):
        cli = pathlib.Path("gitleaks")
        for args in (g.scan_arguments(cli),
                     g.scan_arguments(cli, path=ROOT / "input.yml", rule="kubernetes-secret-yaml")):
            self.assertEqual(args.count("--report-path"), 1)
            self.assertEqual(args[args.index("--report-path") + 1], "-")
            self.assertEqual(args.count("--redact=100"), 1)
            self.assertEqual(args[args.index("--max-archive-depth") + 1], "0")
            self.assertNotIn("--config", args)
        self.assertEqual(g.scan_arguments(cli)[1], "stdin")

    def test_reject_incomplete_or_option_like_scope(self):
        cli = pathlib.Path("gitleaks")
        for kwargs in ({"rule": "aws-access-token"}, {"path": ROOT / "input.yml"},
                       {"path": pathlib.Path("--report-path"), "rule": "aws-access-token"},
                       {"path": ROOT / "input.yml", "rule": "--report-path"}):
            with self.subTest(kwargs=kwargs), self.assertRaisesRegex(g.InstallCheckError, "SCOPE"):
                g.scan_arguments(cli, **kwargs)

    def test_marker_matches_pinned_upstream_pattern(self):
        self.assertIsNotNone(re.fullmatch(rb'(?:A3T[A-Z0-9]|AKIA|ASIA|ABIA|ACCA)[A-Z2-7]{16}',
                                         g.synthetic_marker()))

    def test_clean(self):
        self.assertEqual(self.parse([]), {})

    def test_null_clean(self):
        self.assertEqual(self.parse(None), {})

    def test_findings_aggregate_only(self):
        result = self.parse([{"RuleID": "aws-access-token", "Secret": "REDACTED",
                              "Match": "synthetic sensitive raw data"}], g.FINDINGS_EXIT)
        self.assertEqual(result, {"aws-access-token": 1})
        self.assertNotIn("sensitive", str(result))

    def test_missing_coverage(self):
        with self.assertRaisesRegex(g.InstallCheckError, "COVERAGE"):
            self.parse([], log=b"INF no leaks found\n")

    def test_zero_coverage(self):
        with self.assertRaisesRegex(g.InstallCheckError, "COVERAGE"):
            self.parse([], log=b"INF scanned ~0 bytes (0)\n")

    def test_partial_scan(self):
        with self.assertRaisesRegex(g.InstallCheckError, "INCOMPLETE"):
            self.parse([], log=self.log + b"WARN partial scan completed\n")

    def test_exit_mismatch(self):
        with self.assertRaisesRegex(g.InstallCheckError, "EXIT"):
            self.parse([], rc=g.FINDINGS_EXIT)

    def test_runtime_failure(self):
        with self.assertRaisesRegex(g.InstallCheckError, "EXECUTION"):
            self.parse([], rc=1)

    def test_unredacted_report(self):
        with self.assertRaisesRegex(g.InstallCheckError, "FINDING"):
            self.parse([{"RuleID": "aws-access-token", "Secret": "raw"}], g.FINDINGS_EXIT)

    def test_invalid_rule(self):
        with self.assertRaisesRegex(g.InstallCheckError, "FINDING"):
            self.parse([{"RuleID": "unexpected/raw", "Secret": "REDACTED"}], g.FINDINGS_EXIT)

    def test_malformed_report(self):
        with self.assertRaisesRegex(g.InstallCheckError, "REPORT"):
            self.parse({"unexpected": []})


if __name__ == "__main__":
    unittest.main()
