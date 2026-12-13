"""UP02.03: recovery observations on disposable same-volume fixtures."""
import json
import os
import pathlib
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "tools"))
import profile_plan as p
import profile_recovery as r


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = pathlib.Path(temp.name).resolve()
        self.profile, self.stage, self.backup = [root / n for n in ("profile", "stage", "backup")]
        for folder in (self.profile, self.stage, self.backup):
            folder.mkdir()
        self.old = self.profile / "alpha"
        self.new = self.stage / "alpha"
        self.saved = self.backup / "alpha"
        for path, version in ((self.old, "0.0.1"), (self.new, "0.0.2")):
            path.mkdir()
            (path / "VERSION").write_bytes((version + "\n").encode())
            (path / "SKILL.md").write_bytes(b"fixture\n")
        def fingerprint(path):
            budget = p.Budget()
            return p.snapshot(path, p.inventory(path, budget), budget)[1]
        self.record = {"schema_version": 1, "repository": p.REPO, "id": "alpha",
                       "operation": "update", "phase": "PREPARED",
                       "old_version": "0.0.1", "new_version": "0.0.2",
                       "old_sha256": fingerprint(self.old), "new_sha256": fingerprint(self.new)}

    def inspect(self):
        return r.inspect(self.profile, self.stage, self.backup, json.dumps(self.record).encode())

    def test_prepared(self):
        got = self.inspect()
        self.assertEqual(got["state"], "NOT_STARTED")
        self.assertFalse(got["apply_authorized"])
        self.assertTrue(self.old.exists() and self.new.exists() and not self.saved.exists())

    def test_interrupted_after_first_rename(self):
        self.old.rename(self.saved)
        self.assertEqual(self.inspect()["state"], "OLD_IN_BACKUP")
        self.record["phase"] = "OLD_MOVED"
        self.assertEqual(self.inspect()["state"], "OLD_IN_BACKUP")
        self.assertTrue(self.saved.exists() and self.new.exists() and not self.old.exists())

    def test_interrupted_after_second_rename(self):
        self.old.rename(self.saved)
        self.record["phase"] = "OLD_MOVED"
        self.new.rename(self.old)
        self.assertEqual(self.inspect()["state"], "NEW_PRESENT_OLD_RETAINED")
        for phase in ("NEW_MOVED", "VERIFIED"):
            self.record["phase"] = phase
            self.assertEqual(self.inspect()["state"], "NEW_PRESENT_OLD_RETAINED")

    def test_two_steps_ahead_blocked(self):
        self.old.rename(self.saved)
        self.new.rename(self.old)
        self.assertEqual(self.inspect()["status"], "BLOCKED")

    def test_local_edit_blocked(self):
        (self.old / "SKILL.md").write_bytes(b"owner edit")
        self.assertEqual(self.inspect()["layout"]["profile"], "OTHER")
        self.assertEqual(self.inspect()["status"], "BLOCKED")

    def test_missing_stage_blocked(self):
        self.new.rename(self.stage / "unselected")
        self.assertEqual(self.inspect()["status"], "BLOCKED")
        self.assertTrue((self.stage / "unselected").exists())

    def test_install_states(self):
        self.old.rename(self.profile / "unselected")
        self.record.update(operation="install", old_version=None, old_sha256=None)
        self.assertEqual(self.inspect()["state"], "NOT_STARTED")
        self.new.rename(self.old)
        self.assertEqual(self.inspect()["state"], "NEW_PRESENT")
        self.assertTrue((self.profile / "unselected").exists())

    def test_wrong_journal_fields_refused(self):
        self.record["id"] = "../alpha"
        with self.assertRaises(p.CatalogError):
            self.inspect()

    def test_invalid_phase_refused(self):
        self.record["phase"] = "UNKNOWN"
        with self.assertRaises(p.CatalogError):
            self.inspect()

    def test_unrelated_skill_not_read(self):
        extra = self.profile / "unselected"
        extra.mkdir()
        (extra / "marker").write_bytes(b"unrelated")
        self.assertEqual(self.inspect()["state"], "NOT_STARTED")
        self.assertEqual((extra / "marker").read_bytes(), b"unrelated")


    def observe_layout(self, files=None):
        return r._observe_layout(self.profile, self.stage, self.backup, "alpha",
                                 p.Budget(), expected_files=files)

    def test_exact_layout_returns_snapshots_and_identities(self):
        files = ["SKILL.md", "VERSION"]
        first = self.observe_layout(files)
        self.assertEqual(first[0], (("0.0.1", self.record["old_sha256"]),
                                    ("0.0.2", self.record["new_sha256"]), None))
        self.assertEqual(first, self.observe_layout(files))
        self.assertEqual(len(first[1]), 3)
        self.assertEqual([name for name, _ in first[2][0]], ["", "SKILL.md", "VERSION"])
        self.assertIsNone(first[2][2])
        self.assertTrue(self.old.exists() and self.new.exists() and not self.saved.exists())

    def test_unexpected_content_in_any_position_blocks_before_snapshot(self):
        (self.new / "private-fixture").write_bytes(b"fixture")
        with mock.patch.object(r, "snapshot", wraps=r.snapshot) as read:
            with self.assertRaisesRegex(p.CatalogError, "RECOVERY_INVENTORY_CHANGED"):
                self.observe_layout(["VERSION", "SKILL.md"])
            read.assert_not_called()

    def test_unexpected_empty_directory_blocks_before_snapshot(self):
        (self.new / "extra").mkdir()
        with mock.patch.object(r, "snapshot", wraps=r.snapshot) as read:
            with self.assertRaisesRegex(p.CatalogError, "RECOVERY_INVENTORY_CHANGED"):
                self.observe_layout(["VERSION", "SKILL.md"])
            read.assert_not_called()

    def test_invalid_expected_file_scope_refused(self):
        for files in ([], ["VERSION", "SKILL.md", "../outside"],
                      ["VERSION", "SKILL.md", "skill.md"],
                      ["VERSION", "SKILL.md", "SKILL.md"],
                      ["VERSION", "SKILL.md", "folder", "folder/file"]):
            with self.subTest(files=files), self.assertRaisesRegex(
                    p.CatalogError, "RECOVERY_EXPECTED_FILES"):
                self.observe_layout(files)

    def test_same_bytes_but_changed_identity_observed(self):
        files = ["VERSION", "SKILL.md"]
        first = self.observe_layout(files)
        path = self.old / "SKILL.md"
        data = path.read_bytes()
        path.write_bytes(data)
        info = path.stat()
        os.utime(path, ns=(info.st_atime_ns, info.st_mtime_ns + 2_000_000_000))
        second = self.observe_layout(files)
        self.assertEqual(first[0], second[0])
        self.assertNotEqual(first[2], second[2])

    def test_absence_transition_reflected_without_writes(self):
        files = ["VERSION", "SKILL.md"]
        first = self.observe_layout(files)
        self.old.rename(self.saved)
        second = self.observe_layout(files)
        self.assertEqual(second[0], (None, first[0][1], first[0][0]))
        self.assertTrue(self.saved.exists() and self.new.exists() and not self.old.exists())


    def test_exact_nested_scope_and_case_collision(self):
        for root in (self.old, self.new):
            folder = root / "references"
            folder.mkdir()
            (folder / "example.md").write_bytes(b"fixture")
        files = ["VERSION", "SKILL.md", "references/example.md"]
        first = self.observe_layout(files)
        self.assertEqual(first, self.observe_layout(files))
        self.assertIn("references/example.md", [name for name, _ in first[2][0]])
        with self.assertRaisesRegex(p.CatalogError, "RECOVERY_EXPECTED_FILES"):
            self.observe_layout(files + ["References/another.md"])

    def test_cross_device_skill_root_refused_before_snapshot(self):
        real_inventory = r.inventory
        def foreign(path, budget):
            rows = real_inventory(path, budget)
            if path == self.new:
                rows[""] = mock.Mock(wraps=rows[""])
                rows[""].st_dev = self.stage.stat().st_dev + 1
            return rows

        with mock.patch.object(r, "inventory", side_effect=foreign), \
                mock.patch.object(r, "snapshot", wraps=r.snapshot) as read:
            with self.assertRaisesRegex(p.CatalogError, "RECOVERY_CROSS_DEVICE_TARGET"):
                self.observe_layout(["VERSION", "SKILL.md"])
            read.assert_not_called()

    def copies(self):
        return (("0.0.1", self.record["old_sha256"], ["SKILL.md", "VERSION"]),
                ("0.0.2", self.record["new_sha256"], ["SKILL.md", "VERSION"]))

    def test_upgrade_observer_accepts_equal_shapes_with_distinct_versions(self):
        copies = self.copies()
        got = r._observe_layout(self.profile, self.stage, self.backup, "alpha",
                                p.Budget(), expected_copies=copies)
        self.assertEqual(got[0], ((copies[0][0], copies[0][1]),
                                  (copies[1][0], copies[1][1]), None))

    def test_upgrade_observer_rejects_unexpected_shape_before_reads(self):
        (self.new / "private-fixture").write_bytes(b"fixture")
        with mock.patch.object(r, "snapshot", wraps=r.snapshot) as read:
            with self.assertRaisesRegex(p.CatalogError, "RECOVERY_INVENTORY_CHANGED"):
                r._observe_layout(self.profile, self.stage, self.backup, "alpha",
                                  p.Budget(), expected_copies=self.copies())
            read.assert_not_called()

    def test_upgrade_observer_refuses_wrong_digest_and_wrong_shape_binding(self):
        copies = self.copies()
        (self.new / "SKILL.md").write_bytes(b"edited")
        with self.assertRaisesRegex(p.CatalogError, "RECOVERY_COPY_MISMATCH"):
            r._observe_layout(self.profile, self.stage, self.backup, "alpha",
                              p.Budget(), expected_copies=copies)
        (self.new / "SKILL.md").write_bytes(b"fixture\n")
        (self.new / "extra").write_bytes(b"fixture")
        swapped = ((copies[0][0], copies[0][1], ["SKILL.md", "VERSION", "extra"]),
                   copies[1])
        with self.assertRaisesRegex(p.CatalogError, "RECOVERY_COPY_MISMATCH"):
            r._observe_layout(self.profile, self.stage, self.backup, "alpha",
                              p.Budget(), expected_copies=swapped)

    def test_upgrade_observer_refuses_scope_conflict_and_downgrade(self):
        copies = self.copies()
        with self.assertRaisesRegex(p.CatalogError, "RECOVERY_SCOPE_CONFLICT"):
            r._observe_layout(self.profile, self.stage, self.backup, "alpha",
                              p.Budget(), expected_files=["SKILL.md", "VERSION"], expected_copies=copies)
        with self.assertRaisesRegex(p.CatalogError, "RECOVERY_COPY_SCOPE"):
            r._observe_layout(self.profile, self.stage, self.backup, "alpha",
                              p.Budget(), expected_copies=tuple(reversed(copies)))

    def test_strict_scope_refuses_reserved_skill_name_before_io(self):
        with mock.patch.object(r, "ordinary_root", wraps=r.ordinary_root) as root:
            with self.assertRaisesRegex(p.CatalogError, "RECOVERY_ID"):
                r._observe_layout(self.profile, self.stage, self.backup, "con",
                                  p.Budget(), expected_files=["VERSION", "SKILL.md"])
            root.assert_not_called()


if __name__ == "__main__":
    unittest.main()
