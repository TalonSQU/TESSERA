import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import citation_map as c


def source(key, origin="one", access="FULL"):
    return {"id": key, "origin": origin, "locator": "fixture:" + key,
            "access": access, "observed_on": "2026-12-16"}


class CitationMapTests(unittest.TestCase):
    def setUp(self):
        self.data = {"schema_version": 1, "as_of": "2026-12-16",
                     "sources": [source("a"), source("b"), source("c", "two", "PARTIAL")],
                     "claims": [{"id": "x", "support": ["a", "b"], "counter": ["c"]}]}

    def test_duplicates_do_not_inflate_origin_count(self):
        result = c.evaluate(self.data)
        row = result["claims"][0]
        self.assertEqual(row["declared_support_origins"], 1)
        self.assertEqual(row["unresolved"], ["c"])
        self.assertEqual(row["state"], "SUPPORT_RECORDED")
        self.assertEqual(result["source_independence"], "NOT_VERIFIED")

    def test_conflict_retained(self):
        self.data["sources"][2]["access"] = "FULL"
        self.assertEqual(c.evaluate(self.data)["claims"][0]["state"], "CONFLICT_RECORDED")

    def test_counter_only(self):
        self.data["claims"][0] = {"id": "x", "support": [], "counter": ["a"]}
        self.assertEqual(c.evaluate(self.data)["claims"][0]["state"], "COUNTER_RECORDED")

    def test_unavailable_or_missing(self):
        self.data["sources"][2]["access"] = "UNAVAILABLE"
        self.data["claims"][0]["support"] = []
        row = c.evaluate(self.data)["claims"][0]
        self.assertEqual(row["state"], "NO_FULL_SOURCE_RECORDED")
        self.assertEqual(row["unresolved"], ["c"])
        self.data["sources"] = []
        self.data["claims"][0]["counter"] = []
        self.assertEqual(c.evaluate(self.data)["claims"][0]["state"], "NO_FULL_SOURCE_RECORDED")

    def test_missing_reference(self):
        self.data["claims"][0]["support"] = ["missing"]
        with self.assertRaisesRegex(c.MapError, "MAP_REFS"):
            c.evaluate(self.data)

    def test_duplicate_and_ambiguous(self):
        self.data["claims"][0]["support"] = ["a", "a"]
        with self.assertRaisesRegex(c.MapError, "MAP_REFS"):
            c.evaluate(self.data)
        self.data["claims"][0]["support"] = ["c"]
        with self.assertRaisesRegex(c.MapError, "MAP_AMBIGUOUS_RELATION"):
            c.evaluate(self.data)

    def test_duplicate_source_claim(self):
        self.data["sources"].append(source("a"))
        with self.assertRaisesRegex(c.MapError, "MAP_DUPLICATE_SOURCE"):
            c.evaluate(self.data)
        self.data["sources"].pop()
        self.data["claims"].append(self.data["claims"][0])
        with self.assertRaisesRegex(c.MapError, "MAP_DUPLICATE_CLAIM"):
            c.evaluate(self.data)

    def test_future_and_invalid_dates(self):
        self.data["sources"][0]["observed_on"] = "2026-12-17"
        with self.assertRaisesRegex(c.MapError, "MAP_FUTURE_OBSERVATION"):
            c.evaluate(self.data)
        self.data["as_of"] = "2026-02-31"
        with self.assertRaisesRegex(c.MapError, "MAP_DATE"):
            c.evaluate(self.data)

    def test_no_semantic_pass_or_locator_leak(self):
        result = c.evaluate(self.data)
        for key in ("source_authenticity", "claim_support", "source_independence",
                    "search_completeness"):
            self.assertEqual(result[key], "NOT_VERIFIED")
        self.assertFalse(result["execution_authorized"])
        self.assertNotIn("fixture:", json.dumps(result))
        self.assertEqual(result, c.evaluate(json.loads(json.dumps(self.data, sort_keys=True))))

    def test_duplicate_locator(self):
        self.data["sources"][1]["locator"] = self.data["sources"][0]["locator"]
        with self.assertRaisesRegex(c.MapError, "MAP_DUPLICATE_LOCATOR"):
            c.evaluate(self.data)

    def test_explicit_age_policy(self):
        self.data["as_of"] = "2026-12-18"
        row = c.evaluate(self.data, max_age_days=1)["claims"][0]
        self.assertEqual(row["state"], "NO_FULL_SOURCE_RECORDED")
        self.assertEqual(row["stale"], ["a", "b", "c"])
        self.assertEqual(c.evaluate(self.data, max_age_days=2)["claims"][0]["state"],
                         "SUPPORT_RECORDED")
        self.assertEqual(c.evaluate(self.data)["claims"][0]["stale"], [])
        for invalid in (-1, 36501, True, "2"):
            with self.assertRaisesRegex(c.MapError, "MAP_AGE_POLICY"):
                c.evaluate(self.data, max_age_days=invalid)

    def test_cli_age_policy_and_stale_counter(self):
        def run(*args):
            return subprocess.run([sys.executable, "-B", str(ROOT / "scripts/citation_map.py"), *args],
                                  input=json.dumps(self.data).encode("utf-8"),
                                  capture_output=True, timeout=10, check=False)

        self.data["as_of"] = "2026-12-18"
        self.data["sources"][0]["observed_on"] = "2026-12-18"
        self.data["sources"][2]["access"] = "FULL"
        for limit in ("0", "1"):
            with self.subTest(limit=limit):
                result = run("--max-age-days", limit)
                self.assertEqual(result.returncode, 0)
                data = json.loads(result.stdout)
                self.assertEqual(data["max_age_days"], int(limit))
                row = data["claims"][0]
                self.assertEqual(row["state"], "SUPPORT_RECORDED")
                self.assertEqual(row["full_support"], ["a"])
                self.assertEqual(row["full_counter"], [])
                self.assertEqual(row["stale"], ["b", "c"])
                self.assertEqual(row["unresolved"], ["b", "c"])
        invalid = run("--max-age-days", "-1")
        self.assertEqual(invalid.returncode, 2)
        self.assertEqual(invalid.stderr.strip(), b"MAP_AGE_POLICY")
        self.assertNotEqual(run("--max-age-days", "1.5").returncode, 0)

    def test_cli_valid_and_refusal(self):
        def run(raw):
            return subprocess.run([sys.executable, "-B", str(ROOT / "scripts/citation_map.py")],
                                  input=raw, capture_output=True, timeout=10, check=False)
        good = run(json.dumps(self.data).encode("utf-8"))
        self.assertEqual(good.returncode, 0)
        self.assertEqual(json.loads(good.stdout)["status"], "MAP_VALIDATED")
        bad = run(b'{"schema_version":1,"schema_version":1}')
        self.assertEqual(bad.returncode, 2)
        self.assertEqual(bad.stderr.strip(), b"MAP_DUPLICATE_KEY")
        huge = run(b"x" * (c.MAX_BYTES + 1))
        self.assertEqual(huge.returncode, 2)
        self.assertEqual(huge.stderr.strip(), b"MAP_SIZE")


if __name__ == "__main__":
    unittest.main()
