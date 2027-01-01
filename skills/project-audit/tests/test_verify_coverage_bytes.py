import base64
import hashlib
import json
import pathlib
import subprocess
import tempfile
import sys
import unittest

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "verify_coverage_bytes.py"
sys.path.insert(0, str(SCRIPT.parent))
import coverage_ledger as ledger
from inventory import inventory
import verify_coverage_bytes as verifier


def fixture():
    raw = [b"abc", b"\x00z"]
    names = ["private.py", "image.bin"]
    inv = {"schema_version": 1, "scope": "METADATA_ONLY", "content_integrity": "NOT_VERIFIED",
           "status": "SCOPED_COMPLETE", "files": [
               {"path": name, "kind": "file", "bytes": len(data), "mtime_ns": 1}
               for name, data in zip(names, raw)], "directories": [], "gaps": [],
           "excluded_names": [".git"], "max_entries": 100, "max_depth": 10,
           "regular_files": 2, "regular_file_bytes": sum(map(len, raw)),
           "excluded_subtrees": 0, "unresolved_gaps": 0, "pending_directories": 0}
    witness = ledger.metadata_digest({key: inv[key] for key in ledger.PAYLOAD})
    inv["metadata_sha256"] = witness
    reviews = [{"path": name, "kind": kind, "reason": None,
                "content_sha256": hashlib.sha256(data).hexdigest(), "evidence_sha256": "a" * 64}
               for name, data, kind in zip(names, raw, ("CONTENT_REVIEW", "BINARY_REVIEW"))]
    return {"ledger": {"schema_version": 1, "inventory": inv, "inventory_sha256": witness,
                       "reviews": reviews},
            "contents": [{"path": name, "base64": base64.b64encode(data).decode("ascii")}
                         for name, data in zip(names, raw)]}


class ByteVerificationTests(unittest.TestCase):
    def test_supplied_review_evidence_must_match_each_declared_digest(self):
        data = fixture()
        data['review_evidence'] = []
        for row in data['ledger']['reviews']:
            raw = ('review for ' + row['path']).encode()
            row['evidence_sha256'] = hashlib.sha256(raw).hexdigest()
            data['review_evidence'].append({'path': row['path'], 'base64': base64.b64encode(raw).decode()})
        result = verifier.verify(data)
        self.assertEqual(result['status'], 'BYTES_AND_EVIDENCE_MATCH')
        self.assertEqual(result['matched_evidence_files'], 2)
        self.assertEqual(result['review_execution'], 'NOT_VERIFIED')
        self.assertNotIn('private.py', json.dumps(result))
        data['review_evidence'].pop()
        self.assertEqual(verifier.verify(data)['status'], 'MISSING_EVIDENCE_BYTES')
        data['review_evidence'][0]['base64'] = base64.b64encode(b'tampered').decode()
        with self.assertRaisesRegex(ledger.LedgerError, 'EVIDENCE_MISMATCH'):
            verifier.verify(data)

    def test_evidence_rejects_duplicate_foreign_and_oversized_records(self):
        for mutation in ('duplicate', 'foreign', 'encoding', 'limit'):
            data = fixture()
            raw = b'review'
            data['ledger']['reviews'][0]['evidence_sha256'] = hashlib.sha256(raw).hexdigest()
            row = {'path': 'private.py', 'base64': base64.b64encode(raw).decode()}
            data['review_evidence'] = [row]
            if mutation == 'duplicate': data['review_evidence'].append(row)
            elif mutation == 'foreign': row['path'] = '../other'
            elif mutation == 'encoding': row['base64'] = '%%%'
            else: row['base64'] = 'A' * (4 * ((verifier.MAX_FILE_BYTES + 2) // 3) + 1)
            with self.subTest(mutation=mutation), self.assertRaises(ledger.LedgerError):
                verifier.verify(data)


    def test_match_is_limited_and_redacted(self):
        data = fixture()
        result = verifier.verify(data)
        self.assertEqual(result["status"], "BYTES_MATCH")
        self.assertEqual(result["matched_files"], 2)
        self.assertEqual(result["matched_bytes"], 5)
        self.assertEqual(result["source_authenticity"], "NOT_VERIFIED")
        self.assertEqual(result["review_execution"], "NOT_VERIFIED")
        self.assertNotIn("private.py", json.dumps(result))

    def test_real_inventory_composition(self):
        with tempfile.TemporaryDirectory() as folder:
            raw = b"print(42)\n"
            (pathlib.Path(folder) / "example.py").write_bytes(raw)
            inv = inventory(pathlib.Path(folder))
            witness = inv["metadata_sha256"]
            ledger_input = {"schema_version": 1, "inventory": inv, "inventory_sha256": witness,
                            "reviews": [{"path": "example.py", "kind": "CONTENT_REVIEW",
                                         "reason": None, "content_sha256": hashlib.sha256(raw).hexdigest(),
                                         "evidence_sha256": hashlib.sha256(b"fixture review").hexdigest()}]}
            result = verifier.verify({"ledger": ledger_input, "contents": [
                {"path": "example.py", "base64": base64.b64encode(raw).decode("ascii")}]})
            self.assertEqual(result["status"], "BYTES_MATCH")
            self.assertEqual(result["matched_bytes"], len(raw))

    def test_missing_bytes_and_ledger(self):
        data = fixture()
        data["contents"].pop()
        self.assertEqual(verifier.verify(data)["status"], "MISSING_BYTES")
        data["ledger"]["reviews"].pop()
        self.assertEqual(verifier.verify(data)["status"], "INCOMPLETE_LEDGER")

    def test_invalid_inputs(self):
        for mutation in ("duplicate", "foreign", "traversal", "encoding", "digest", "size"):
            data = fixture()
            row = data["contents"][0]
            if mutation == "duplicate":
                data["contents"].append(row)
            elif mutation == "foreign":
                row["path"] = "other"
            elif mutation == "traversal":
                row["path"] = "../private.py"
            elif mutation == "encoding":
                row["base64"] = "%%%!"
            elif mutation == "digest":
                row["base64"] = base64.b64encode(b"xyz").decode()
            else:
                row["base64"] = base64.b64encode(b"abcd").decode()
            with self.subTest(mutation=mutation), self.assertRaises(ledger.LedgerError):
                verifier.verify(data)

    def test_limits_and_encoding(self):
        data = fixture()
        data["contents"][0]["base64"] = "A" * (4 * ((verifier.MAX_FILE_BYTES + 2) // 3) + 1)
        with self.assertRaisesRegex(ledger.LedgerError, "CONTENT_LIMIT"):
            verifier.verify(data)
        data = fixture()
        data["contents"][0]["base64"] = "YWJj="
        with self.assertRaisesRegex(ledger.LedgerError, "CONTENT_ENCODING"):
            verifier.verify(data)

    def test_cli_exit_and_no_raw_data(self):
        def run(raw):
            return subprocess.run([sys.executable, "-B", str(SCRIPT)], input=raw,
                                  capture_output=True, check=False)
        good = run(json.dumps(fixture()).encode())
        self.assertEqual(good.returncode, 0)
        self.assertNotIn(b"private.py", good.stdout)
        data = fixture()
        data["contents"] = []
        self.assertEqual(run(json.dumps(data).encode()).returncode, 1)
        bad = run(b'{"ledger":1,"ledger":2}')
        self.assertEqual(bad.returncode, 2)
        self.assertEqual(bad.stderr, b"")
        self.assertEqual(json.loads(bad.stdout)["status"], "BLOCKED")


if __name__ == "__main__":
    unittest.main()
