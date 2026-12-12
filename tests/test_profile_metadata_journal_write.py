"""Checked same-version append primitive in self-created temporary journals.

This is not a migration executor. No caller path or production profile is used.
"""
import os
import pathlib
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "tools"))
from catalog_index import CatalogError, REPO, REPO_ID
import profile_journal as j
from profile_metadata_journal import _history, _parse_record, DIRECTIONS
from profile_migration import canonical
from profile_plan import Budget


class MetadataJournalWriteTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="tessera-metadata-journal-")
        self.addCleanup(temporary.cleanup)
        self.root = pathlib.Path(temporary.name).resolve()
        self.expected = {"schema_version": 1, "kind": "SAME_VERSION_METADATA_JOURNAL",
                         "repository": REPO, "repository_id": REPO_ID,
                         "plan_sha256": "a" * 64, "id": "fixture-alpha",
                         "direction": "REVERSE", "version": "0.0.6",
                         "old_sha256": "b" * 64, "new_sha256": "c" * 64}

    def observe(self, root, budget):
        return _history(root, self.expected, budget=budget)

    def append(self, phase, *, observation=None, observe=None, record=None):
        budget = Budget()
        if observation is None:
            observation = self.observe(self.root, budget)
        if observe is None:
            observe = lambda root: self.observe(root, budget)
        if record is None:
            record = {**self.expected, "phase": phase}
        return j._append_checked(self.root, record, observation, DIRECTIONS["REVERSE"],
                                 observe, lambda raw: _parse_record(raw, self.expected),
                                 canonical, budget)

    def test_exact_reverse_sequence_retains_previous_objects(self):
        previous = ()
        for phase in j.PHASES:
            result = self.append(phase)
            self.assertEqual(result["file_fsync"], "COMPLETED")
            self.assertFalse(result["apply_authorized"])
            self.assertEqual(result["directory_durability"], "NOT_VERIFIED")
            history, _, entries = self.observe(self.root, Budget())
            self.assertEqual(entries[:-1], previous)
            previous = entries
        self.assertEqual([r["phase"] for r in history], list(j.PHASES))
        with self.assertRaisesRegex(CatalogError, "JOURNAL_COMPLETE"):
            self.append("VERIFIED")

    def test_phase_gap_and_duplicate_do_not_write(self):
        with self.assertRaisesRegex(CatalogError, "JOURNAL_PHASE_ORDER"):
            self.append("OLD_MOVED")
        self.assertEqual(list(self.root.iterdir()), [])
        self.append("PREPARED")
        first = self.observe(self.root, Budget())
        for phase in ("PREPARED", "NEW_MOVED"):
            with self.assertRaisesRegex(CatalogError, "JOURNAL_PHASE_ORDER"):
                self.append(phase)
        self.assertEqual(self.observe(self.root, Budget()), first)

    def test_changed_record_rejected_before_write(self):
        self.append("PREPARED")
        first = self.observe(self.root, Budget())
        changed = {**self.expected, "phase": "OLD_MOVED", "direction": "FORWARD"}
        with self.assertRaisesRegex(CatalogError, "JOURNAL_RECORD_CHANGED"):
            self.append("OLD_MOVED", record=changed)
        self.assertEqual(self.observe(self.root, Budget()), first)

    def test_first_record_wrong_direction_or_plan_refused_before_write(self):
        for changed in ({**self.expected, "phase": "PREPARED", "direction": "FORWARD"},
                        {**self.expected, "phase": "PREPARED", "plan_sha256": "f" * 64},
                        {**self.expected, "phase": "PREPARED", "schema_version": True}):
            with self.subTest(changed=changed):
                with self.assertRaisesRegex(CatalogError, "METADATA_JOURNAL_RECORD"):
                    self.append("PREPARED", record=changed)
                self.assertEqual(list(self.root.iterdir()), [])

    def test_stale_observation_rejects_same_byte_change(self):
        self.append("PREPARED")
        first = self.observe(self.root, Budget())
        path = self.root / j.FILES[0]
        data = path.read_bytes()
        path.write_bytes(data)
        info = path.stat()
        os.utime(path, ns=(info.st_atime_ns, info.st_mtime_ns + 2_000_000_000))
        with self.assertRaisesRegex(CatalogError, "JOURNAL_CHANGED_BEFORE_APPEND"):
            self.append("OLD_MOVED", observation=first)
        self.assertFalse((self.root / j.FILES[1]).exists())
        self.assertEqual(path.read_bytes(), data)

    def test_fsync_failure_keeps_created_evidence(self):
        with mock.patch.object(j.os, "fsync", side_effect=OSError("fixture failure")):
            with self.assertRaises(OSError):
                self.append("PREPARED")
        path = self.root / j.FILES[0]
        self.assertTrue(path.is_file())
        # No retry or inference of durability from a readable record.
        before = path.read_bytes()
        with self.assertRaisesRegex(CatalogError, "JOURNAL_PHASE_ORDER"):
            self.append("PREPARED")
        self.assertEqual(path.read_bytes(), before)

    def test_collision_at_exclusive_open_not_overwritten(self):
        real_open = j.os.open
        path = self.root / j.FILES[0]
        def collision(target, flags, *args):
            if flags & j.os.O_EXCL:
                path.write_bytes(b"fixture collision")
            return real_open(target, flags, *args)
        with mock.patch.object(j.os, "open", side_effect=collision):
            with self.assertRaises(FileExistsError):
                self.append("PREPARED")
        self.assertEqual(path.read_bytes(), b"fixture collision")

    def test_postcheck_detects_changed_old_record_identity(self):
        self.append("PREPARED")
        path = self.root / j.FILES[0]
        first = self.observe(self.root, Budget())
        actual_write = j._write_exclusive
        def changed(*args):
            actual_write(*args)
            raw = path.read_bytes()
            path.write_bytes(raw)
            info = path.stat()
            os.utime(path, ns=(info.st_atime_ns, info.st_mtime_ns + 2_000_000_000))
        with mock.patch.object(j, "_write_exclusive", side_effect=changed):
            with self.assertRaisesRegex(CatalogError, "JOURNAL_POSTCHECK"):
                self.append("OLD_MOVED", observation=first)
        self.assertTrue((self.root / j.FILES[1]).exists())
        self.assertEqual(len(self.observe(self.root, Budget())[0]), 2)


if __name__ == "__main__":
    unittest.main()
