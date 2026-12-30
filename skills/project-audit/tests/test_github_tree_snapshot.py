import copy
import hashlib
import json
import pathlib
import subprocess
import sys
import unittest

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "github_tree_snapshot.py"
sys.path.insert(0, str(SCRIPT.parent))
import github_tree_snapshot as snapshot


def tree_id(body):
    return hashlib.sha1(("tree " + str(len(body))).encode("ascii") + b"\0" + body,
                        usedforsecurity=False).hexdigest()


def fixture():
    commit = "a" * 40
    subtree = tree_id(b"100644 main.py\0" + bytes.fromhex("d" * 40))
    root = tree_id(b"120000 link\0" + bytes.fromhex("f" * 40)
                   + b"100755 run\0" + bytes.fromhex("e" * 40)
                   + b"40000 src\0" + bytes.fromhex(subtree)
                   + b"160000 vendor\0" + bytes.fromhex("1" * 40))
    return {"schema_version": 1, "commit_sha": commit,
            "commit": {"sha": commit, "tree": {"sha": root}},
            "tree": {"sha": root, "truncated": False, "tree": [
                {"path": "src", "mode": "040000", "type": "tree", "sha": subtree},
                {"path": "src/main.py", "mode": "100644", "type": "blob", "sha": "d" * 40, "size": 7},
                {"path": "run", "mode": "100755", "type": "blob", "sha": "e" * 40, "size": 3},
                {"path": "link", "mode": "120000", "type": "blob", "sha": "f" * 40, "size": 4},
                {"path": "vendor", "mode": "160000", "type": "commit", "sha": "1" * 40}]}}



class TreeSnapshotTests(unittest.TestCase):
    def test_counts_order_and_redaction(self):
        data = fixture()
        original = copy.deepcopy(data)
        result = snapshot.inspect(data)
        self.assertEqual(data, original)
        self.assertEqual((result["regular_files"], result["regular_file_bytes"],
                          result["directories"], result["symlinks"], result["gitlinks"]), (2, 10, 1, 1, 1))
        self.assertNotIn("src/main.py", json.dumps(result))
        self.assertEqual(result["tree_objects"], "HASH_MATCHED")
        self.assertEqual(result["blob_sizes"], "NOT_VERIFIED")
        self.assertEqual(result["source_authenticity"], "NOT_VERIFIED")
        self.assertEqual(result["content_integrity"], "NOT_VERIFIED")
        data["tree"]["tree"].reverse()
        self.assertEqual(snapshot.inspect(data), result)
        self.assertEqual(len(snapshot.inspect(data, include_paths=True)["entries"]), 5)

    def test_reject_incomplete_or_conflicting_metadata(self):
        for mutation in ("truncated", "unknown_truncation", "commit", "tree", "duplicate",
                         "parent", "traversal", "mode", "size", "sha", "boolean_size"):
            data = fixture()
            entries = data["tree"]["tree"]
            if mutation == "truncated":
                data["tree"]["truncated"] = True
            elif mutation == "unknown_truncation":
                del data["tree"]["truncated"]
            elif mutation == "commit":
                data["commit_sha"] = "0" * 40
            elif mutation == "tree":
                data["tree"]["sha"] = "2" * 40
            elif mutation == "duplicate":
                entries.append(entries[0])
            elif mutation == "parent":
                entries.pop(0)
            elif mutation == "traversal":
                entries[1]["path"] = "../secret"
            elif mutation == "mode":
                entries[1]["mode"] = "160000"
            elif mutation == "size":
                del entries[1]["size"]
            elif mutation == "sha":
                entries[1]["sha"] = "bad"
            else:
                entries[1]["size"] = True
            with self.subTest(mutation=mutation), self.assertRaises(snapshot.LedgerError):
                snapshot.inspect(data)

    def test_reject_omitted_or_changed_objects(self):
        for mutation in ("omit_leaf", "omit_root_file", "changed_blob", "changed_subtree"):
            data = fixture()
            entries = data["tree"]["tree"]
            if mutation == "omit_leaf":
                entries.pop(1)
            elif mutation == "omit_root_file":
                entries.pop(2)
            elif mutation == "changed_blob":
                entries[1]["sha"] = "2" * 40
            else:
                entries[0]["sha"] = "2" * 40
            with self.subTest(mutation=mutation), self.assertRaisesRegex(snapshot.LedgerError, "TREE_OBJECT_MISMATCH"):
                snapshot.inspect(data)

    def test_cli_and_duplicate_keys(self):
        def run(raw):
            return subprocess.run([sys.executable, "-B", str(SCRIPT)], input=raw,
                                  capture_output=True, check=False)
        self.assertEqual(run(json.dumps(fixture()).encode()).returncode, 0)
        for raw in (b'{"schema_version":1,"schema_version":1}', b"private input", b"\xff"):
            result = run(raw)
            self.assertEqual(result.returncode, 2)
            self.assertEqual(result.stderr, b"")
            self.assertEqual(json.loads(result.stdout)["status"], "BLOCKED")
            self.assertNotIn(b"private input", result.stdout)


if __name__ == "__main__":
    unittest.main()
