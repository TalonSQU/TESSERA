"""Synthetic negative controls for version-independent coverage records."""
import copy
import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import coverage_profile as c

HASH = "a" * 64


def packet(old="0.2.22", new="0.2.23"):
    target = {"scope": "fixture", "version": new, "commit": "b" * 40,
              "run": "run-2", "attempt": 1}
    return {"schema_version": 1,
            "baseline": {"scope": "fixture", "version": old, "commit": "a" * 40,
                         "stages": [{"id": "runtime", "contract_sha256": HASH,
                                     "cases": ["build", "rollback"]}]},
            "target": target,
            "observed": dict(target, stages=[{"id": "runtime", "status": "PASS",
                                             "contract_sha256": HASH,
                                             "cases": [{"id": k, "status": "PASS",
                                                        "evidence_sha256": "c" * 64}
                                                       for k in ("build", "rollback")]}])}


class CoverageTests(unittest.TestCase):
    def assert_blocked(self, value, reason):
        result = c.evaluate(value)
        self.assertEqual(result["status"], "BLOCKED")
        self.assertIn(reason, result["problems"])

    def test_patch_minor_major_and_unbounded_future(self):
        for old, new in (("0.2.22", "0.2.23"), ("0.2.99", "0.3.0"),
                         ("0.99.99", "1.0.0"), ("0.1.99", "0.1.100"),
                         ("8.99.99", "9.0.0")):
            with self.subTest(old=old, new=new):
                result = c.evaluate(packet(old, new))
                self.assertEqual(result["status"], "COVERAGE_RECORDS_MATCH")
                self.assertEqual(result["required_cases"], 2)

    def test_missing_stage_even_if_outer_command_succeeded(self):
        data = packet()
        data["observed"]["stages"] = []
        self.assert_blocked(data, "COVERAGE_STAGE_MISSING")

    def test_skipped_and_zero_cases(self):
        data = packet()
        data["observed"]["stages"][0]["cases"] = []
        self.assert_blocked(data, "COVERAGE_CASE_MISSING")
        data = packet()
        data["observed"]["stages"][0]["status"] = "SKIPPED"
        self.assert_blocked(data, "COVERAGE_OBSERVED_STAGE_NOT_PASS")

    def test_equal_counts_wrong_case(self):
        data = packet()
        data["observed"]["stages"][0]["cases"][1]["id"] = "unrelated"
        self.assert_blocked(data, "COVERAGE_CASE_MISSING")

    def test_case_outcomes(self):
        for status in ("SKIPPED", "NOT_RUN", "FAIL", "UNKNOWN", "BLOCKED"):
            data = packet()
            data["observed"]["stages"][0]["cases"][0].update(status=status, evidence_sha256=None)
            self.assert_blocked(data, "COVERAGE_CASE_NOT_PASS")

    def test_changed_contract_requires_review(self):
        data = packet()
        data["observed"]["stages"][0]["contract_sha256"] = "d" * 64
        self.assert_blocked(data, "COVERAGE_CONTRACT_CHANGED")

    def test_stale_commit_run_attempt_scope_version(self):
        for key, value in (("commit", "e" * 40), ("run", "other"), ("attempt", 2),
                           ("scope", "other"), ("version", "0.2.22")):
            data = packet()
            data["observed"][key] = value
            with self.subTest(key=key), self.assertRaisesRegex(c.CoverageError, "TARGET_MISMATCH"):
                c.evaluate(data)

    def test_backward_or_same_commit_refused(self):
        for old, new in (("1.0.0", "0.99.99"), ("1.0.0", "1.0.0")):
            with self.assertRaisesRegex(c.CoverageError, "TRANSITION_INVALID"):
                c.evaluate(packet(old, new))
        data = packet()
        data["baseline"]["commit"] = data["target"]["commit"]
        with self.assertRaisesRegex(c.CoverageError, "TRANSITION_INVALID"):
            c.evaluate(data)

    def test_duplicate_stage_and_case_refused(self):
        data = packet()
        data["baseline"]["stages"] *= 2
        with self.assertRaisesRegex(c.CoverageError, "DUPLICATE_STAGE"):
            c.evaluate(data)
        data = packet()
        data["observed"]["stages"][0]["cases"] *= 2
        with self.assertRaisesRegex(c.CoverageError, "DUPLICATE_CASE"):
            c.evaluate(data)

    def test_invalid_digest_or_empty_baseline_refused(self):
        data = packet()
        data["observed"]["stages"][0]["cases"][0]["evidence_sha256"] = None
        with self.assertRaisesRegex(c.CoverageError, "TOKEN"):
            c.evaluate(data)
        data = packet()
        data["baseline"]["stages"][0]["cases"] = []
        with self.assertRaisesRegex(c.CoverageError, "LIMIT"):
            c.evaluate(data)

    def test_additional_checks_allowed_but_not_failed(self):
        data = packet()
        extra = copy.deepcopy(data["observed"]["stages"][0])
        extra["id"] = "new-suite"
        data["observed"]["stages"].append(extra)
        self.assertEqual(c.evaluate(data)["status"], "COVERAGE_RECORDS_MATCH")
        extra["status"] = "FAIL"
        self.assert_blocked(data, "COVERAGE_OBSERVED_STAGE_NOT_PASS")

    def test_no_authority_or_false_execution_proof(self):
        result = c.evaluate(packet())
        for key in ("source_authority", "actual_execution", "semantic_equivalence",
                    "release_readiness"):
            self.assertEqual(result[key], "NOT_VERIFIED")
        self.assertFalse(result["write_authorized"])
        self.assertEqual(result, c.evaluate(json.loads(json.dumps(packet(), sort_keys=True))))

    def test_cli_match_blocked_and_invalid(self):
        def run(raw):
            return subprocess.run([sys.executable, "-B", str(ROOT / "scripts/coverage_profile.py")],
                                  input=raw, capture_output=True, timeout=10, check=False)
        good = run(json.dumps(packet()).encode())
        self.assertEqual(good.returncode, 0)
        data = packet()
        data["observed"]["stages"] = []
        bad = run(json.dumps(data).encode())
        self.assertEqual(bad.returncode, 1)
        self.assertEqual(json.loads(bad.stdout)["status"], "BLOCKED")
        duplicate = run(b'{"schema_version":1,"schema_version":1}')
        self.assertEqual(duplicate.returncode, 2)
        self.assertIn("COVERAGE_DUPLICATE_KEY", json.loads(duplicate.stdout)["problems"])
        large = run(b"x" * (c.MAX_BYTES + 1))
        self.assertEqual(large.returncode, 2)


if __name__ == "__main__":
    unittest.main()
