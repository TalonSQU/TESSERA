"""Test declared artifact bindings without executing audited files."""
import hashlib
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from trace_artifact_bindings import bind
from test_verify_coverage_bytes import fixture as ledger_fixture


def example():
    supplied = ledger_fixture()
    fingerprint = supplied["ledger"]["inventory_sha256"]
    baseline = {"r": "a" * 64}
    digest = hashlib.sha256(json.dumps(baseline, sort_keys=True, separators=(",", ":"),
                                      ensure_ascii=True).encode("ascii")).hexdigest()
    return {"register": {"schema_version": 1, "snapshot": {"id": "s", "fingerprint": fingerprint,
                           "as_of": "2026-12-18T00:00:00Z"}, "evidence": [],
                         "criteria": [{"id": "c", "scope": "s", "evidence_ids": []}]},
            "links": [{"requirement": "r", "implementation": ["impl"], "tests": ["test"], "criteria": ["c"]}],
            "baseline": baseline, "observed": dict(baseline), "links_baseline_sha256": digest,
            **supplied, "artifacts": {"impl": "private.py", "test": "image.bin"}}


class ArtifactBindingTests(unittest.TestCase):
    def test_matches_are_scoped_and_redacted(self):
        data = example()
        result = bind(data)
        self.assertEqual(result["requirements"][0]["implementation"][0]["state"], "BYTES_MATCH")
        self.assertEqual(result["requirements"][0]["tests"][0]["state"], "BYTES_MATCH")
        self.assertFalse(result["audit_complete"])
        self.assertEqual(result["test_execution"], "NOT_VERIFIED")
        self.assertNotIn("private.py", json.dumps(result))

    def test_missing_bytes_mapping_and_stale_revision(self):
        data = example()
        data["contents"].pop()
        data["artifacts"].pop("impl")
        data["observed"]["r"] = "b" * 64
        result = bind(data)["requirements"][0]
        self.assertEqual(result["link_state"], "STALE")
        self.assertEqual(result["implementation"][0]["state"], "UNMAPPED")
        self.assertEqual(result["tests"][0]["state"], "BYTES_MISSING")

    def test_mismatched_snapshot_and_bytes_block(self):
        data = example()
        data["register"]["snapshot"]["fingerprint"] = "f" * 64
        with self.assertRaises(ValueError):
            bind(data)
        data = example()
        data["contents"][0]["base64"] = "eHl6"
        with self.assertRaises(ValueError):
            bind(data)

    def test_unknown_mapping_and_traversal_block(self):
        for mapping in ({"unknown": "private.py"}, {"impl": "../private.py"}):
            data = example()
            data["artifacts"] = mapping
            with self.assertRaises(ValueError):
                bind(data)


if __name__ == "__main__":
    unittest.main()
