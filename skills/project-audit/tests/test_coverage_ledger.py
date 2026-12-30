import copy
import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "coverage_ledger.py"
sys.path.insert(0, str(SCRIPT.parent))
import coverage_ledger as p
import inventory


def rebind(data):
    inv = data["inventory"]
    witness = p.metadata_digest(p.inventory_payload(inv))
    inv["metadata_sha256"] = data["inventory_sha256"] = witness
    return data


def fixture():
    names = ["private-name.py", "asset.png", "meta.txt", "excluded.txt", "unknown.txt"]
    inv = {"schema_version": 1, "scope": "METADATA_ONLY", "content_integrity": "NOT_VERIFIED",
           "status": "SCOPED_COMPLETE", "files": [
               {"path": name, "kind": "file", "bytes": i + 1, "mtime_ns": 1} for i, name in enumerate(names)],
           "directories": [], "gaps": [], "excluded_names": [".git"], "max_entries": 100, "max_depth": 10,
           "regular_files": 5, "regular_file_bytes": 15, "excluded_subtrees": 0,
           "unresolved_gaps": 0, "pending_directories": 0}
    kinds = list(zip(p.KINDS, [None, None, "METADATA_SCOPE", "PRIVATE", "NOT_REVIEWED"]))
    reviews = [{"path": name, "kind": kind, "reason": reason,
                "content_sha256": "a" * 64 if i < 2 else None,
                "evidence_sha256": "b" * 64 if i < 2 else None}
               for i, (name, (kind, reason)) in enumerate(zip(names, kinds))]
    return rebind({"schema_version": 1, "inventory": inv, "reviews": reviews})


class LedgerTests(unittest.TestCase):
    def test_exact_counts_no_review_claim_or_mutation(self):
        data = fixture()
        original = copy.deepcopy(data)
        result = p.reconcile(data)
        self.assertEqual(data, original)
        self.assertEqual(result["status"], "LEDGER_RECONCILED")
        self.assertEqual(result["counts"], dict.fromkeys(p.KINDS, 1))
        self.assertEqual(result["scoped_denominator"], 5)
        self.assertEqual(result["declared_reviewed_files"], 2)
        for field in ("source_authenticity", "content_integrity", "review_execution", "audit_status"):
            self.assertEqual(result[field], "NOT_VERIFIED")
        self.assertNotIn("private-name.py", json.dumps(result))

    def test_missing_is_counted_not_invented(self):
        data = fixture()
        data["reviews"].pop(0)
        result = p.reconcile(data)
        self.assertEqual(result["status"], "MISSING_DECLARATIONS")
        self.assertEqual(result["missing_declarations"], 1)
        self.assertEqual(result["missing_ordinals"], [1])
        self.assertEqual(result["counts"]["NOT_VERIFIED"], 2)
        self.assertEqual(result["declared_reviewed_files"], 1)

    def test_incomplete_denominator_and_excluded_subtree(self):
        data = fixture()
        inv = data["inventory"]
        inv["gaps"] = [{"path": ".git", "reason": "DEFAULT_EXCLUSION"}]
        inv["excluded_subtrees"] = 1
        self.assertEqual(p.reconcile(rebind(data))["scoped_denominator"], 5)
        inv["gaps"].append({"path": ".", "reason": "ENTRY_LIMIT"})
        inv.update(status="PARTIAL", unresolved_gaps=1, pending_directories=1)
        result = p.reconcile(rebind(data))
        self.assertIsNone(result["scoped_denominator"])
        self.assertEqual(result["observed_files"], 5)

    def test_nested_git_inventory_reconciles(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = pathlib.Path(temporary)
            (root / "main.py").write_text("pass", encoding="utf-8")
            nested = root / "nested"
            nested.mkdir()
            (nested / ".git").write_text("gitdir: elsewhere", encoding="utf-8")
            (nested / "private.py").write_text("secret", encoding="utf-8")
            snapshot = inventory.inventory(root, exclude_nested_git=True)
            data = {"schema_version": 1, "inventory": snapshot,
                    "inventory_sha256": snapshot["metadata_sha256"], "reviews": []}
            result = p.reconcile(data)
            self.assertEqual(result["excluded_subtrees"], 1)
            self.assertEqual(result["scoped_denominator"], 1)
            self.assertEqual(result["missing_declarations"], 1)
            self.assertNotIn("private.py", json.dumps(result))
            snapshot["excluded_subtrees"] = 0
            with self.assertRaisesRegex(p.LedgerError, "INVENTORY_COUNTER_MISMATCH"):
                p.reconcile(data)

    def test_nested_exclusion_flag_is_bound_to_snapshot(self):
        with tempfile.TemporaryDirectory() as temporary:
            snapshot = inventory.inventory(pathlib.Path(temporary), exclude_nested_git=True)
            data = {"schema_version": 1, "inventory": snapshot,
                    "inventory_sha256": snapshot["metadata_sha256"], "reviews": []}
            self.assertEqual(p.reconcile(data)["scoped_denominator"], 0)
            for value in (False, None, 1, "true"):
                changed = copy.deepcopy(data)
                changed["inventory"]["exclude_nested_git"] = value
                with self.subTest(value=value), self.assertRaisesRegex(p.LedgerError, "INVENTORY_INVALID"):
                    p.reconcile(changed)
            del data["inventory"]["exclude_nested_git"]
            with self.assertRaisesRegex(p.LedgerError, "SNAPSHOT_MISMATCH"):
                p.reconcile(data)

    def test_snapshot_and_counters(self):
        for mutation in ("witness", "bytes", "count", "status", "zero"):
            data = fixture()
            if mutation == "witness":
                data["inventory_sha256"] = "c" * 64
            elif mutation == "bytes":
                data["inventory"]["files"][0]["bytes"] += 1
            elif mutation == "count":
                data["inventory"]["regular_files"] = 4
            elif mutation == "status":
                data["inventory"]["status"] = "PARTIAL"
            else:
                data["inventory_sha256"] = data["inventory"]["metadata_sha256"] = "0" * 64
            with self.subTest(mutation=mutation), self.assertRaises(p.LedgerError):
                p.reconcile(data)

    def test_duplicate_and_foreign_paths(self):
        for mutation in ("duplicate", "foreign", "traversal", "drive", "duplicate_inventory"):
            data = fixture()
            if mutation == "duplicate":
                data["reviews"][1] = data["reviews"][0]
            elif mutation == "foreign":
                data["reviews"][0]["path"] = "unobserved.py"
            elif mutation == "traversal":
                data["reviews"][0]["path"] = "../foreign"
            elif mutation == "drive":
                data["reviews"][0]["path"] = "C:/foreign"
            else:
                data["inventory"]["files"][1] = data["inventory"]["files"][0]
                rebind(data)
            with self.subTest(mutation=mutation), self.assertRaises(p.LedgerError):
                p.reconcile(data)

    def test_review_digest_and_reason(self):
        for mutation in ("missing", "zero", "evidence", "excluded_digest", "excluded_reason", "unknown_kind", "bad_reason_type"):
            data = fixture()
            if mutation == "missing":
                data["reviews"][0]["content_sha256"] = None
            elif mutation == "zero":
                data["reviews"][0]["content_sha256"] = "0" * 64
            elif mutation == "evidence":
                data["reviews"][0]["evidence_sha256"] = None
            elif mutation == "excluded_digest":
                data["reviews"][3]["content_sha256"] = "a" * 64
            elif mutation == "excluded_reason":
                data["reviews"][3]["reason"] = None
            elif mutation == "unknown_kind":
                data["reviews"][0]["kind"] = "PASS"
            else:
                data["reviews"][0]["reason"] = []
            with self.subTest(mutation=mutation), self.assertRaises(p.LedgerError):
                p.reconcile(data)

    def test_empty_snapshot(self):
        data = fixture()
        data["inventory"].update(files=[], regular_files=0, regular_file_bytes=0)
        data["reviews"] = []
        result = p.reconcile(rebind(data))
        self.assertEqual(result["scoped_denominator"], 0)
        self.assertEqual(result["declared_reviewed_files"], 0)

    def test_cli_codes_and_redaction(self):
        def run(raw):
            return subprocess.run([sys.executable, "-B", str(SCRIPT)], input=raw, capture_output=True, check=False)
        good = run(json.dumps(fixture()).encode())
        self.assertEqual(good.returncode, 0)
        data = fixture()
        data["reviews"] = []
        self.assertEqual(run(json.dumps(data).encode()).returncode, 1)
        for raw in (b'{"schema_version":1,"schema_version":1}', b"PRIVATE_INPUT", b"\xff", b" " * (p.MAX_BYTES + 1)):
            result = run(raw)
            self.assertEqual(result.returncode, 2)
            self.assertEqual(result.stderr, b"")
            self.assertEqual(json.loads(result.stdout)["status"], "BLOCKED")
            self.assertNotIn(b"PRIVATE_INPUT", result.stdout)


if __name__ == "__main__":
    unittest.main()
