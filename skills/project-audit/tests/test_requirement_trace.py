import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from requirement_trace import trace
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
