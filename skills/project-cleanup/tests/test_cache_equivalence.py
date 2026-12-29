import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import cache_equivalence as ce


def sha(b):
    return hashlib.sha256(b).hexdigest()


def sample():
    entries = [{"type": "directory", "path": "dir"},
               {"type": "file", "path": "dir/data", "size": 3, "sha256": sha(b"abc")},
               {"type": "symlink", "path": "alias", "target": "dir/data"}]
    canonical = {"source_id": sha(b"source"), "entries": entries}
    return dict(schema_version=1, canonical=canonical, canonical_sha256=ce.digest(canonical),
                observed=copy.deepcopy(entries), observed_complete=True,
                observed_source_id=canonical["source_id"], recovery_verified=True)


class CacheEquivalenceTests(unittest.TestCase):
    def test_exact_order_independent_but_never_authorizes_deletion(self):
        value = sample()
        value["observed"].reverse()
        result = ce.compare(value)
        self.assertEqual(result["status"], "SUPPLIED_EQUIVALENT")
        self.assertFalse(result["deletion_authorized"])
        self.assertEqual(result["provenance"], "NOT_VERIFIED")

    def test_changed_type_target_file_and_missing(self):
        for change in (lambda r: r[1].update(sha256=sha(b"xyz")),
                       lambda r: r[2].update(target="dir/other"),
                       lambda r: r[2].update(type="junction"),
                       lambda r: r.pop(), lambda r: r.clear()):
            value = sample()
            change(value["observed"])
            self.assertEqual(ce.compare(value)["status"], "DIFFERENT")

    def test_incomplete_or_unverified_recovery_never_matches(self):
        for field, bad, status in (("observed_complete", False, "UNKNOWN"),
                                   ("observed_source_id", None, "UNKNOWN"),
                                   ("observed_source_id", sha(b"other"), "DIFFERENT"),
                                   ("recovery_verified", None, "RECOVERY_UNVERIFIED")):
            value = sample()
            value[field] = bad
            self.assertEqual(ce.compare(value)["status"], status)

    def test_pin_alias_traversal_and_link_parent_rejected(self):
        value = sample()
        value["canonical"]["entries"][0]["path"] = "changed"
        with self.assertRaisesRegex(ValueError, "CANONICAL_PIN"):
            ce.compare(value)
        for extra in ({"type": "directory", "path": "DIR"},
                      {"type": "symlink", "path": "bad", "target": "../outside"},
                      {"type": "directory", "path": "alias/child"},
                      {"type": "file", "path": "../outside", "size": 0, "sha256": sha(b"")}):
            value = sample()
            value["observed"].append(extra)
            with self.assertRaises(ValueError):
                ce.compare(value)

    def test_cli_redacts_paths_and_rejects_duplicate_keys(self):
        command = [sys.executable, "-B", str(SCRIPTS / "cache_equivalence.py")]
        p = subprocess.run(command, input=json.dumps(sample()), capture_output=True, text=True)
        self.assertEqual(p.returncode, 0)
        self.assertNotIn("dir/data", p.stdout)
        p = subprocess.run(command, input='{"a":1,"a":2}', capture_output=True, text=True)
        self.assertEqual(p.returncode, 2)
        self.assertEqual(json.loads(p.stdout)["status"], "BLOCKED")


if __name__ == "__main__":
    unittest.main()
