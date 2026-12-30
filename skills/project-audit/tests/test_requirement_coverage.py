import json
from pathlib import Path
import subprocess
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from requirement_trace import reconcile_requirements
from evidence_core import EvidenceError
import requirement_trace


def register():
    return {"schema_version": 1, "snapshot": {"id": "s", "fingerprint": None,
            "as_of": "2026-12-18T00:00:00Z"}, "evidence": [],
            "criteria": [{"id": "c", "scope": "s", "evidence_ids": []}]}


def link(name, tests=None):
    return {"requirement": name, "implementation": ["impl"], "tests": ["test"] if tests is None else tests,
            "criteria": ["c"]}


class RequirementCoverageTests(unittest.TestCase):
    def test_baseline_separates_missing_incomplete_and_unexpected(self):
        result = reconcile_requirements(register(), [link("a"), link("b", []), link("extra")], ["c", "b", "a"])
        self.assertEqual(result["expected_count"], 3)
        self.assertEqual(result["declared"], ["a"])
        self.assertEqual(result["missing"], ["c"])
        self.assertEqual(result["incomplete"], ["b"])
        self.assertEqual(result["unexpected"], ["extra"])
        self.assertEqual(result["semantic_trace"], "NOT_VERIFIED")
        self.assertFalse(result["audit_complete"])

    def test_empty_links_and_order_independent_baseline(self):
        first = reconcile_requirements(register(), [], ["b", "a"])
        second = reconcile_requirements(register(), [], ["a", "b"])
        self.assertEqual(first["missing"], ["a", "b"])
        self.assertEqual(first["declared_count"], 0)
        self.assertEqual(first["baseline_sha256"], second["baseline_sha256"])

    def test_invalid_baseline_and_links_refused(self):
        for baseline in ([], ["a", "a"], ["bad id"], None):
            with self.subTest(baseline=baseline), self.assertRaises(EvidenceError):
                reconcile_requirements(register(), [], baseline)
        with self.assertRaises(EvidenceError):
            reconcile_requirements(register(), [link("a"), link("a")], ["a"])
        bad = link("a")
        bad["criteria"] = ["unknown"]
        with self.assertRaises(EvidenceError):
            reconcile_requirements(register(), [bad], ["a"])

    def test_cli_and_duplicate_keys(self):
        script = Path(requirement_trace.__file__).resolve()
        data = json.dumps({"register": register(), "links": [link("a")], "expected": ["a"]})
        for raw, code in ((data, 0), ('{"x":1,"x":2}', 2)):
            run = subprocess.run([sys.executable, "-B", str(script)], input=raw,
                                 capture_output=True, text=True, timeout=15)
            self.assertEqual(run.returncode, code)
            self.assertFalse(json.loads(run.stdout)["audit_complete"])


if __name__ == "__main__":
    unittest.main()
