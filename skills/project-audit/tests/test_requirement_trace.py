import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from requirement_trace import trace, reconcile_bound_requirements
from evidence_core import EvidenceError

class TraceTests(unittest.TestCase):
    def test_missing_and_declared(self):
        register = {"schema_version":1,"snapshot":{"id":"s","fingerprint":None,"as_of":"2026-12-18T00:00:00Z"},"evidence":[],"criteria":[{"id":"c","scope":"s","evidence_ids":[]}]}
        row = {"requirement":"r","implementation":["i"],"tests":["t"],"criteria":["c"]}
        result = trace(register,[row])
        self.assertEqual(result["requirements"][0]["criterion_states"],["NOT_VERIFIED"])
        self.assertFalse(result["audit_complete"])
        self.assertEqual(result["requirements"][0]["criteria"], ["c"])
        self.assertNotEqual(result["links_sha256"], trace(register,[dict(row,tests=["other"])])["links_sha256"])
        self.assertEqual(trace(register,[dict(row,tests=[])])["requirements"][0]["links"],"MISSING")
        with self.assertRaises(EvidenceError):
            trace(register,[dict(row,criteria=["unknown"])])
        with self.assertRaises(EvidenceError):
            trace(register,[row,row])

    def test_conflict_and_stale(self):
        digest = "a" * 64
        register = {"schema_version":1,"snapshot":{"id":"s","fingerprint":digest,"as_of":"2026-12-18T00:00:00Z"},"evidence":[],"criteria":[{"id":"c","scope":"s","evidence_ids":["p","f"]}]}
        for name, result in (("p","PASS"),("f","FAIL")):
            register["evidence"].append({"id":name,"snapshot_id":"s","fingerprint":digest,"scope":"s","kind":"CHECK","result":result,"source":"fixture","observed_at":"2026-12-17T00:00:00Z","limitations":[]})
        row = {"requirement":"r","implementation":["i"],"tests":["t"],"criteria":["c"]}
        self.assertEqual(trace(register,[row])["requirements"][0]["criterion_states"],["CONFLICTING"])
        register["snapshot"]["fingerprint"] = "b" * 64
        self.assertEqual(trace(register,[row])["requirements"][0]["criterion_states"],["STALE"])


class BoundTraceTests(unittest.TestCase):
    def test_changed_removed_and_added_requirements_do_not_inherit_links(self):
        import hashlib
        import json
        baseline = {"r": "a" * 64, "removed": "b" * 64, "stable": "c" * 64}
        digest = hashlib.sha256(json.dumps(baseline, sort_keys=True, separators=(",", ":"),
                                           ensure_ascii=True).encode("ascii")).hexdigest()
        observed = {"r": "d" * 64, "stable": "c" * 64, "added": "e" * 64}
        register = {"schema_version": 1, "snapshot": {"id": "s", "fingerprint": None,
                    "as_of": "2026-12-18T00:00:00Z"}, "evidence": [],
                    "criteria": [{"id": "c", "scope": "s", "evidence_ids": []}]}
        links = [{"requirement": name, "implementation": ["i"], "tests": ["t"],
                  "criteria": ["c"]} for name in baseline]
        result = reconcile_bound_requirements(register, links, baseline, observed, digest)
        self.assertEqual(result["stale_links"], ["r", "removed"])
        self.assertEqual(result["current_declared"], ["stable"])
        self.assertEqual(result["added_requirements"], ["added"])
        self.assertFalse(result["audit_complete"])
        with self.assertRaises(EvidenceError):
            reconcile_bound_requirements(register, links, baseline, observed, "0" * 64)

    def test_unknown_digests_are_rejected(self):
        with self.assertRaises(EvidenceError):
            reconcile_bound_requirements({}, [], {"r": None}, {}, "a" * 64)
