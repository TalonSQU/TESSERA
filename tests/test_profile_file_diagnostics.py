"""Read-only historical file diagnostics never expose unexpected local names."""
import pathlib
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "tools"))
import profile_file_diagnostics as diag
from skill_tree import snapshot_raw
from profile_plan import Budget


class FileDiagnosticsTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        base = pathlib.Path(temp.name).resolve()
        self.raw, self.installed = base / "raw", base / "installed"
        self.raw.mkdir()
        self.installed.mkdir()
        (self.raw / "VERSION").write_text("0.0.1\n", encoding="utf-8")
        (self.raw / "SKILL.md").write_bytes(b"---\nname: alpha\ndescription: Fixture\n---\nBody\n")
        (self.raw / "public.txt").write_bytes(b"public")
        (self.installed / "VERSION").write_bytes((self.raw / "VERSION").read_bytes())
        (self.installed / "public.txt").write_bytes(b"edited")
        (self.installed / "private-secret-name.txt").write_bytes(b"secret-content")
        (self.installed / "SKILL.md").write_bytes(
            b"---\nname: alpha\ndescription: Fixture\nmetadata:\n"
            b"    github-repo: https://github.com/TalonSQU/TESSERA\n"
            b"    github-path: skills/alpha\n"
            b"    github-ref: refs/tags/alpha/v0.0.1\n"
            b"    github-pinned: refs/tags/alpha/v0.0.1\n"
            + b"    github-tree-sha: PLACEHOLDER\n---\nBody\n")
        _, self.tree, _, _ = snapshot_raw(self.raw, Budget())
        path = self.installed / "SKILL.md"
        path.write_bytes(path.read_bytes().replace(b"PLACEHOLDER", self.tree.encode()))
        self.observed = {"status": "HISTORICAL_PIN_OBSERVED",
            "skill": {"id": "alpha", "path": "skills/alpha", "version": "0.0.1",
                      "ref": "refs/tags/alpha/v0.0.1", "tree": self.tree,
                      "tag_object": "a" * 40, "commit": "b" * 40},
            "historical_anchor": {"ref": "refs/tags/v0.1.0", "tag_object": "c" * 40,
                                  "commit": "b" * 40}}

    def diagnose(self):
        with mock.patch.object(diag, "observe_historical_pin", return_value=self.observed), \
             mock.patch.object(diag, "verify_repository", return_value=diag.REPO_ID):
            return diag.diagnose(None, self.installed, self.raw, skill="alpha",
                skill_version="0.0.1", anchor_version="0.1.0", recorded_tree=self.tree,
                source=diag.REPO)

    def test_only_confirmed_public_paths_are_reported(self):
        report = self.diagnose()
        self.assertEqual(report["decision"], "BLOCKED")
        self.assertFalse(report["apply_authorized"])
        self.assertEqual(report["tree"], self.tree)
        self.assertEqual(report["commit"], self.observed["skill"]["commit"])
        self.assertEqual(report["historical_anchor"], self.observed["historical_anchor"])
        self.assertEqual(report["declared_source"], diag.REPO)
        self.assertEqual(report["files"], {"SKILL.md": "HEADER_EQUIVALENT", "VERSION": "MATCH",
                                           "public.txt": "CONTENT_DIFFERS"})
        self.assertTrue(report["unexpected_entries"])
        self.assertNotIn("private-secret-name", str(report))
        self.assertNotIn("secret-content", str(report))

    def test_unexpected_files_are_never_opened(self):
        opened = []
        read = diag.read_file

        def guarded(path, *args, **kwargs):
            opened.append(path.name)
            self.assertNotEqual(path.name, "private-secret-name.txt")
            return read(path, *args, **kwargs)

        with mock.patch.object(diag, "read_file", side_effect=guarded):
            self.diagnose()
        self.assertEqual(set(opened), {"SKILL.md", "VERSION", "public.txt"})

    def test_raw_tree_must_match_observed_tree(self):
        (self.raw / "public.txt").write_bytes(b"tampered")
        with self.assertRaisesRegex(ValueError, "DIAGNOSTIC_RAW_TREE"):
            self.diagnose()

    def test_changed_ref_blocks_report(self):
        changed = {**self.observed, "historical_anchor": {"ref": "different"}}
        with mock.patch.object(diag, "observe_historical_pin",
                               side_effect=[self.observed, changed]), \
             mock.patch.object(diag, "verify_repository", return_value=diag.REPO_ID):
            with self.assertRaisesRegex(ValueError, "DIAGNOSTIC_REF_CHANGED"):
                diag.diagnose(None, self.installed, self.raw, skill="alpha",
                              skill_version="0.0.1", anchor_version="0.1.0",
                              recorded_tree=self.tree, source=diag.REPO)

    def test_mutation_after_comparison_blocks_report(self):
        def observe():
            if (self.installed / "public.txt").read_bytes() == b"edited":
                observe.calls += 1
                if observe.calls == 2:
                    (self.installed / "public.txt").write_bytes(b"changed again")
            return self.observed

        observe.calls = 0
        with mock.patch.object(diag, "observe_historical_pin", side_effect=lambda *a, **k: observe()), \
             mock.patch.object(diag, "verify_repository", return_value=diag.REPO_ID):
            with self.assertRaises(ValueError):
                diag.diagnose(None, self.installed, self.raw, skill="alpha",
                              skill_version="0.0.1", anchor_version="0.1.0",
                              recorded_tree=self.tree, source=diag.REPO)

    def test_new_private_entry_with_restored_directory_time_blocks(self):
        (self.installed / "private-secret-name.txt").unlink()
        calls = 0

        def observe(*args, **kwargs):
            nonlocal calls
            calls += 1
            if calls == 2:
                before = self.installed.stat()
                (self.installed / "new-private.txt").write_bytes(b"private")
                os.utime(self.installed, ns=(before.st_atime_ns, before.st_mtime_ns))
            return self.observed

        with mock.patch.object(diag, "observe_historical_pin", side_effect=observe), \
             mock.patch.object(diag, "verify_repository", return_value=diag.REPO_ID):
            with self.assertRaises(ValueError):
                diag.diagnose(None, self.installed, self.raw, skill="alpha",
                              skill_version="0.0.1", anchor_version="0.1.0",
                              recorded_tree=self.tree, source=diag.REPO)

    def test_public_bytes_with_restored_file_time_block(self):
        path = self.installed / "public.txt"
        path.write_bytes(b"public")
        calls = 0

        def observe(*args, **kwargs):
            nonlocal calls
            calls += 1
            if calls == 2:
                before = path.stat()
                path.write_bytes(b"edited")
                os.utime(path, ns=(before.st_atime_ns, before.st_mtime_ns))
            return self.observed

        with mock.patch.object(diag, "observe_historical_pin", side_effect=observe), \
             mock.patch.object(diag, "verify_repository", return_value=diag.REPO_ID):
            with self.assertRaises(ValueError):
                diag.diagnose(None, self.installed, self.raw, skill="alpha",
                              skill_version="0.0.1", anchor_version="0.1.0",
                              recorded_tree=self.tree, source=diag.REPO)

    def test_raw_new_entry_is_not_opened_on_recheck(self):
        calls = 0
        read = diag.read_file

        def guarded(path, *args, **kwargs):
            self.assertNotEqual(path.name, "new-private.txt")
            return read(path, *args, **kwargs)

        def observe(*args, **kwargs):
            nonlocal calls
            calls += 1
            if calls == 2:
                before = self.raw.stat()
                (self.raw / "new-private.txt").write_bytes(b"private")
                os.utime(self.raw, ns=(before.st_atime_ns, before.st_mtime_ns))
            return self.observed

        with mock.patch.object(diag, "observe_historical_pin", side_effect=observe), \
             mock.patch.object(diag, "verify_repository", return_value=diag.REPO_ID), \
             mock.patch.object(diag, "read_file", side_effect=guarded):
            with self.assertRaises(ValueError):
                diag.diagnose(None, self.installed, self.raw, skill="alpha",
                              skill_version="0.0.1", anchor_version="0.1.0",
                              recorded_tree=self.tree, source=diag.REPO)

    def test_raw_bytes_with_restored_file_time_block(self):
        path = self.raw / "public.txt"
        calls = 0

        def observe(*args, **kwargs):
            nonlocal calls
            calls += 1
            if calls == 2:
                before = path.stat()
                path.write_bytes(b"edited")
                os.utime(path, ns=(before.st_atime_ns, before.st_mtime_ns))
            return self.observed

        with mock.patch.object(diag, "observe_historical_pin", side_effect=observe), \
             mock.patch.object(diag, "verify_repository", return_value=diag.REPO_ID):
            with self.assertRaises(ValueError):
                diag.diagnose(None, self.installed, self.raw, skill="alpha",
                              skill_version="0.0.1", anchor_version="0.1.0",
                              recorded_tree=self.tree, source=diag.REPO)

    def test_missing_and_modified_header_are_classified(self):
        (self.installed / "public.txt").unlink()
        (self.installed / "SKILL.md").write_bytes(b"private malformed header")
        report = self.diagnose()
        self.assertEqual(report["files"]["public.txt"], "MISSING")
        self.assertEqual(report["files"]["SKILL.md"], "CONTENT_DIFFERS")
        self.assertNotIn("private malformed", str(report))

    def test_header_equivalence_does_not_claim_byte_equality(self):
        path = self.installed / "SKILL.md"
        path.write_bytes(path.read_bytes().replace(b"---\nBody", b"---\n\nBody"))
        self.assertEqual(self.diagnose()["files"]["SKILL.md"], "HEADER_EQUIVALENT")

    def test_untracked_candidate_compares_exact_bytes_without_provenance(self):
        (self.installed / "SKILL.md").write_bytes((self.raw / "SKILL.md").read_bytes())
        with mock.patch.object(diag, "observe_candidate", return_value=self.observed), \
             mock.patch.object(diag, "verify_repository", return_value=diag.REPO_ID):
            report = diag.diagnose(None, self.installed, self.raw, skill="alpha",
                skill_version="0.0.1", anchor_version="0.1.0", recorded_tree=self.tree,
                source=diag.REPO, untracked=True)
        self.assertEqual(report["files"]["SKILL.md"], "MATCH")
        self.assertEqual(report["comparison_mode"], "UNTRACKED_RAW_BYTES")
        self.assertEqual(report["installed_provenance"], "NOT_VERIFIED")
        self.assertFalse(report["apply_authorized"])

    def test_untracked_cannot_claim_floating_metadata(self):
        with self.assertRaisesRegex(ValueError, "DIAGNOSTIC_MODE"):
            diag.diagnose(None, self.installed, self.raw, skill="alpha",
                skill_version="0.0.1", anchor_version="0.1.0", recorded_tree=self.tree,
                source=diag.REPO, untracked=True, observed_ref="main")

    def test_candidate_requires_exact_catalog_version_and_tree(self):
        catalog = {"skills": [self.observed["skill"]], "catalog_ref": "refs/tags/v0.1.0",
                   "catalog_tag_object": "c" * 40, "catalog_commit": "b" * 40}
        with mock.patch.object(diag, "resolve", return_value=catalog):
            args = dict(skill="alpha", skill_version="0.0.1", anchor_version="0.1.0",
                        recorded_tree=self.tree)
            self.assertEqual(diag.observe_candidate(None, **args)["skill"]["tree"], self.tree)
            with self.assertRaisesRegex(ValueError, "DIAGNOSTIC_CANDIDATE"):
                diag.observe_candidate(None, **{**args, "recorded_tree": "0" * 40})

    def test_candidate_never_resolves_latest_implicitly(self):
        with mock.patch.object(diag, "resolve") as resolve:
            with self.assertRaises(ValueError):
                diag.observe_candidate(None, skill="alpha", skill_version="0.0.1",
                                       anchor_version=None, recorded_tree=self.tree)
            resolve.assert_not_called()
