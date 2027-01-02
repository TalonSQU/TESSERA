import json
from pathlib import Path
import unittest


class InstalledDiscoveryEvidenceTests(unittest.TestCase):
    def test_recorded_observation_has_bounded_claims(self):
        path = Path(__file__).resolve().parents[1] / "docs/audits/codex-user-discovery-745809f.json"
        report = json.loads(path.read_text(encoding="utf-8"))
        self.assertRegex(report["catalog_source_commit"], r"^[0-9a-f]{40}$")
        self.assertRegex(report["probe_git_blob"], r"^[0-9a-f]{40}$")
        for key in ("probe_sha256", "codex_sha256"):
            self.assertRegex(report[key], r"^[0-9a-f]{64}$")
        expected = report["initial"]["found"]
        self.assertEqual(len(expected), len(set(expected)))
        self.assertEqual(len(expected), 16)
        for phase in ("initial", "force_reload", "fresh_process"):
            self.assertEqual(report[phase], {"found": expected, "missing": []})
        for key in ("desktop_activation", "skill_execution", "os_isolation", "release_byte_equivalence"):
            self.assertEqual(report[key], "NOT_VERIFIED")
        self.assertFalse(report["production_apply"])
        self.assertFalse(report["model_requests"])

    def test_recorded_objects_match_git(self):
        import hashlib
        import subprocess
        root = Path(__file__).resolve().parents[1]
        report = json.loads((root / "docs/audits/codex-user-discovery-745809f.json").read_bytes())
        def git(*args):
            return subprocess.check_output(["git", "-C", str(root), *args], timeout=15)
        def oid(raw):
            return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw,
                                usedforsecurity=False).hexdigest()
        for key in ("catalog_source_commit", "catalog_git_blob", "probe_git_blob"):
            self.assertRegex(report[key], r"^[0-9a-f]{40}$")
        catalog = git("show", report["catalog_source_commit"] + ":CATALOG.json")
        self.assertEqual(oid(catalog), report["catalog_git_blob"])
        names = sorted([row["id"] for row in json.loads(catalog)["skills"]] + ["tessera"])
        self.assertEqual(report["initial"]["found"], names)
        probe = git("cat-file", "blob", report["probe_git_blob"])
        self.assertEqual(oid(probe), report["probe_git_blob"])
        self.assertEqual(hashlib.sha256(probe).hexdigest(), report["probe_sha256"])
