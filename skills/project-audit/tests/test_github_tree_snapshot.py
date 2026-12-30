import copy
import json
import pathlib
import subprocess
import sys
import unittest

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "github_tree_snapshot.py"
sys.path.insert(0, str(SCRIPT.parent))
import github_tree_snapshot as snapshot


def fixture():
    commit, tree = "a" * 40, "b" * 40
    return {"schema_version": 1, "commit_sha": commit,
            "commit": {"sha": commit, "tree": {"sha": tree}},
            "tree": {"sha": tree, "truncated": False, "tree": [
                {"path": "src", "mode": "040000", "type": "tree", "sha": "c" * 40},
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
