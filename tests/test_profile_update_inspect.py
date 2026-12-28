"""UP02-P01: bounded metadata observations; never authorize migration."""
import json
import pathlib
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "tools"))
import profile_update_inspect as u
import profile_lock as lock
import gh_stage
from skill_tree import snapshot_raw


class UpdateInspectTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = pathlib.Path(temp.name).resolve() / ".agents"
        self.profile = self.root / "skills"
        self.profile.mkdir(parents=True)
        self.names = ("alpha", "beta")
        self.resolution = json.dumps({"status": "RESOLVED", "repository": u.REPO,
            "install_authorized": False, "operation": "update", "selection": "ALL",
            "catalog_skill_count": 2, "selected_count": 2, "unselected_count": 0,
            "skills": [{"id": name, "path": "skills/" + name, "version": "0.0.2",
                        "ref": "refs/tags/" + name + "/v0.0.2", "tag_object": "a" * 40,
                        "commit": "b" * 40, "tree": "c" * 40} for name in self.names]}).encode()
        self.entries = {}

    def add(self, name, *, source=u.REPO, floating=False, version="0.0.1", tree="d" * 40,
            repo_id=None):
        folder = self.profile / name
        folder.mkdir()
        (folder / "VERSION").write_bytes((version + "\n").encode())
        ref = "main" if floating else "refs/tags/" + name + "/v" + version
        meta = {"github-repo": "https://github.com/" + source, "github-path": "skills/" + name,
                "github-ref": ref, "github-tree-sha": tree}
        if not floating:
            meta["github-pinned"] = ref
        if repo_id is not None:
            meta["github-repo-id"] = '"' + repo_id + '"'
        header = "---\nname: " + name + "\ndescription: Fixture\nmetadata:\n"
        (folder / "SKILL.md").write_bytes((header + "".join("    " + k + ": " + v + "\n"
            for k, v in meta.items()) + "---\nBody\n").encode())
        entry = {"source": source, "sourceType": "github",
                 "sourceUrl": "https://github.com/" + source + ".git",
                 "skillPath": "skills/" + name + "/SKILL.md", "skillFolderHash": tree,
                 "installedAt": "2026-01-01", "updatedAt": "2026-01-01"}
        if not floating:
            entry["pinnedRef"] = ref
        self.entries[name] = entry
        self.write_lock()
        return folder

    def write_lock(self):
        (self.root / lock.NAME).write_bytes(lock.encoded({"version": 3, "skills": self.entries}))

    def inspect(self):
        return u.inspect(self.root, self.resolution)

    def test_pinned_legacy_and_floating_metadata_not_authorized(self):
        self.add("alpha", source=u.LEGACY_REPO)
        self.add("beta", floating=True)
        report = self.inspect()
        a, b = report["decisions"]
        self.assertEqual(a["installed"]["metadata_kind"], "PINNED_METADATA")
        self.assertEqual(b["installed"]["metadata_kind"], "FLOATING_MAIN_METADATA")
        self.assertIsNone(b["installed"]["pin"])
        self.assertEqual([x["lock"] for x in (a, b)], ["METADATA_AGREES"] * 2)
        self.assertEqual([x["decision"] for x in (a, b)], ["BLOCKED"] * 2)
        self.assertFalse(report["apply_authorized"])
        self.assertEqual(a["local_changes"], "NOT_VERIFIED")

    def test_exact_metadata_is_not_skip(self):
        self.add("alpha", version="0.0.2", tree="c" * 40, repo_id=u.REPO_ID)
        self.assertEqual(self.inspect()["decisions"][0]["reason"], "EXACT_TREE_BYTES_NOT_VERIFIED")

    def test_untracked_header_is_distinct_and_never_authorizes_update(self):
        folder = self.add("alpha")
        (folder / "SKILL.md").write_bytes(b"---\nname: alpha\ndescription: Fixture\n---\nBody\n")
        report = self.inspect()
        row = report["decisions"][0]
        self.assertEqual(row["reason"], "UPDATE_UNTRACKED_METADATA")
        self.assertEqual(row["decision"], "BLOCKED")
        self.assertFalse(report["apply_authorized"])
        self.assertEqual(row["historical_tree_proof"], "NOT_VERIFIED")

    def test_absence_candidate_and_lock_orphan(self):
        self.assertEqual(self.inspect()["decisions"][0]["decision"], "INSTALL_CANDIDATE")
        self.entries["alpha"] = {}
        self.write_lock()
        self.assertEqual(self.inspect()["decisions"][0]["reason"], "LOCK_WITHOUT_DIRECTORY")

    def test_lock_mismatch_blocks(self):
        self.add("alpha")
        self.entries["alpha"]["skillFolderHash"] = "e" * 40
        self.write_lock()
        row = self.inspect()["decisions"][0]
        self.assertEqual(row["reason"], "UPDATE_LOCK_MISMATCH")
        self.assertEqual(row["lock_diagnostics"]["fields"]["skillFolderHash"], "DIFFERS")

    def test_lock_diagnostics_known_alternative_source_still_blocks(self):
        self.add("alpha", source=u.LEGACY_REPO)
        self.entries["alpha"].update(source=u.REPO, sourceUrl="https://github.com/" + u.REPO + ".git")
        self.write_lock()
        row = self.inspect()["decisions"][0]
        self.assertEqual(row["decision"], "BLOCKED")
        self.assertEqual(row["reason"], "UPDATE_LOCK_MISMATCH")
        self.assertEqual(row["lock"], "MISMATCH")
        fields = row["lock_diagnostics"]["fields"]
        self.assertEqual(fields["source"], "KNOWN_ALTERNATIVE_SOURCE")
        self.assertEqual(fields["sourceUrl"], "KNOWN_ALTERNATIVE_SOURCE")
        self.assertEqual(fields["skillFolderHash"], "MATCH")

    def test_lock_diagnostics_never_disclose_unknown_keys_or_values(self):
        self.add("alpha")
        self.entries["alpha"]["private_fixture_key"] = "private_fixture_value"
        self.entries["alpha"]["sourceUrl"] = "unrelated-private-fixture"
        self.entries["alpha"]["installedAt"] = ""
        self.entries["alpha"]["updatedAt"] = ["private_fixture_value"]
        del self.entries["alpha"]["skillPath"]
        self.write_lock()
        report = self.inspect()
        row = report["decisions"][0]
        fields = row["lock_diagnostics"]["fields"]
        self.assertEqual(row["reason"], "UPDATE_LOCK_MISMATCH")
        self.assertEqual(fields["sourceUrl"], "DIFFERS")
        self.assertEqual(fields["installedAt"], "INVALID_LENGTH")
        self.assertEqual(fields["updatedAt"], "INVALID_TYPE")
        self.assertEqual(fields["skillPath"], "MISSING")
        self.assertEqual(row["lock_diagnostics"]["unknown_field_count"], 1)
        for marker in ("private_fixture_key", "private_fixture_value", "unrelated-private-fixture"):
            self.assertNotIn(marker, json.dumps(report))

    def test_lock_diagnostics_floating_unexpected_pin_blocks(self):
        self.add("alpha", floating=True)
        self.entries["alpha"]["pinnedRef"] = "private-fixture-pin"
        self.write_lock()
        row = self.inspect()["decisions"][0]
        self.assertEqual(row["reason"], "UPDATE_LOCK_MISMATCH")
        self.assertEqual(row["lock_diagnostics"]["fields"]["pinnedRef"], "UNEXPECTED")
        self.assertNotIn("private-fixture-pin", json.dumps(row))

    def test_lock_diagnostics_missing_pin_blocks(self):
        self.add("alpha")
        del self.entries["alpha"]["pinnedRef"]
        self.write_lock()
        row = self.inspect()["decisions"][0]
        self.assertEqual(row["lock_diagnostics"]["fields"]["pinnedRef"], "MISSING")
        self.assertEqual(row["decision"], "BLOCKED")

    def test_lock_diagnostics_non_object_blocks(self):
        self.add("alpha")
        self.entries["alpha"] = "private-fixture-entry"
        self.write_lock()
        row = self.inspect()["decisions"][0]
        self.assertEqual(row["lock_diagnostics"], {"entry": "INVALID_TYPE"})
        self.assertNotIn("private-fixture-entry", json.dumps(row))

    def test_lock_diagnostics_not_needed_for_matching_entry(self):
        self.add("alpha")
        row = self.inspect()["decisions"][0]
        self.assertEqual(row["lock"], "METADATA_AGREES")
        self.assertNotIn("lock_diagnostics", row)
        self.assertEqual(row["decision"], "BLOCKED")

    def test_unknown_source_not_disclosed(self):
        self.add("alpha", source="other/private")
        result = self.inspect()["decisions"][0]
        self.assertEqual(result["reason"], "UPDATE_SOURCE")
        self.assertNotIn("other/private", json.dumps(result))

    def test_wrong_repository_id_blocks(self):
        self.add("alpha", repo_id="1")
        self.assertEqual(self.inspect()["decisions"][0]["reason"], "UPDATE_REPOSITORY_ID")

    def test_downgrade_not_authorized(self):
        self.add("alpha", version="0.0.3")
        self.assertEqual(self.inspect()["decisions"][0]["reason"], "DOWNGRADE_NOT_AUTHORIZED")

    def test_does_not_read_extra_or_neighbor_files(self):
        folder = self.add("alpha")
        (folder / "private.txt").write_bytes(b"fixture")
        other = self.profile / "neighbor"
        other.mkdir()
        (other / "SKILL.md").write_bytes(b"fixture")
        before = (self.root / lock.NAME).read_bytes()
        with mock.patch.object(u, "read_file", wraps=u.read_file) as read:
            self.inspect()
        self.assertEqual({x.args[0].name for x in read.call_args_list}, {"SKILL.md", "VERSION"})
        self.assertEqual((self.root / lock.NAME).read_bytes(), before)

    def test_lock_change_during_inspection_blocks(self):
        self.add("alpha")
        before = (self.root / lock.NAME).read_bytes()
        after = lock.encoded({"version": 3, "skills": {}})
        with mock.patch.object(lock, "observed", side_effect=[before, after]):
            with self.assertRaisesRegex(u.CatalogError, "UPDATE_PROFILE_CHANGED"):
                self.inspect()

    def test_floating_with_pin_lock_conflict(self):
        self.add("alpha", floating=True)
        self.entries["alpha"]["pinnedRef"] = "main"
        self.write_lock()
        self.assertEqual(self.inspect()["decisions"][0]["reason"], "UPDATE_LOCK_MISMATCH")


    def historical_fixture(self, *, source=u.LEGACY_REPO, floating=False, target_same=False):
        raw = self.root.parent / "raw"
        folder = raw / "alpha"
        folder.mkdir(parents=True)
        (folder / "VERSION").write_bytes(b"0.0.1\n")
        (folder / "SKILL.md").write_bytes(b"---\nname: alpha\ndescription: Fixture\n---\nBody\n")
        (folder / "fixture.txt").write_bytes(b"fixture")
        _, tree, _, _ = snapshot_raw(folder, u.Budget())
        installed = self.add("alpha", source=source, floating=floating, tree=tree)
        (installed / "fixture.txt").write_bytes(b"fixture")
        desired = json.loads(self.resolution)
        desired.update(selection="EXPLICIT", selected_count=1, unselected_count=1)
        desired["skills"] = desired["skills"][:1]
        if target_same:
            desired["skills"][0].update(version="0.0.1", ref="refs/tags/alpha/v0.0.1", tree=tree)
        self.single = json.dumps(desired).encode()
        self.raw = raw
        self.observation = {
            "historical_anchor": {"ref": "refs/tags/v0.0.88", "tag_object": "e" * 40,
                                  "commit": "f" * 40},
            "skill": {"id": "alpha", "path": "skills/alpha", "version": "0.0.1",
                      "ref": "refs/tags/alpha/v0.0.1", "tag_object": "a" * 40,
                      "commit": "f" * 40, "tree": tree}, "api_calls": 10}
        return self.profile / "alpha"

    def repository(self, path):
        self.assertEqual(path, "")
        return {"id": int(u.REPO_ID), "full_name": u.REPO}

    def prove(self, get=None):
        with mock.patch.object(gh_stage, "observe_historical_pin", return_value=self.observation):
            return u.prove_historical_pin(get or self.repository, self.root, self.single,
                                          self.raw, anchor_version="0.0.88")

    def test_history_binds_real_bytes_and_lock_without_authority(self):
        self.historical_fixture()
        before = (self.root / lock.NAME).read_bytes()
        result = self.prove()
        self.assertEqual(result["status"], "HISTORICAL_PIN_PROFILE_MATCH")
        self.assertEqual(result["lock_sha256"], lock.dig(before))
        self.assertEqual(result["migration_kind"], "UPGRADE_CANDIDATE")
        self.assertEqual(result["decision"], "BLOCKED")
        self.assertFalse(result["apply_authorized"])
        self.assertFalse(result["snapshot_atomic"])
        self.assertEqual((self.root / lock.NAME).read_bytes(), before)

    def test_history_same_version_is_review_not_skip(self):
        self.historical_fixture(target_same=True)
        self.assertEqual(self.prove()["migration_kind"], "SAME_VERSION_REVIEW")

    def test_history_same_version_conflicting_tree_blocks(self):
        self.historical_fixture(target_same=True)
        target = json.loads(self.single)
        target["skills"][0]["tree"] = "0" * 40
        self.single = json.dumps(target).encode()
        with self.assertRaisesRegex(u.CatalogError, "UPDATE_HISTORY_SAME_VERSION_TREE_CONFLICT"):
            self.prove()

    def test_history_changed_skill_body_blocks(self):
        folder = self.historical_fixture()
        header = folder / "SKILL.md"
        header.write_bytes(header.read_bytes().replace(b"Body", b"Changed"))
        with self.assertRaisesRegex(u.CatalogError, "GH_BODY_CHANGED"):
            self.prove()

    def test_history_unknown_repository_id_blocks_before_bytes(self):
        self.historical_fixture()
        with mock.patch.object(u, "verify_history") as check:
            with self.assertRaisesRegex(u.CatalogError, "UPDATE_CANONICAL_REPOSITORY"):
                self.prove(lambda path: {"id": 1, "full_name": u.REPO})
            check.assert_not_called()

    def test_history_lock_conflict_blocks_before_bytes(self):
        self.historical_fixture()
        self.entries["alpha"]["skillFolderHash"] = "0" * 40
        self.write_lock()
        with mock.patch.object(u, "verify_history") as check:
            with self.assertRaisesRegex(u.CatalogError, "UPDATE_HISTORY_METADATA_BLOCKED"):
                self.prove()
            check.assert_not_called()

    def test_history_lock_changed_after_comparison_blocks(self):
        self.historical_fixture()
        real = u.verify_history

        def changed(*args, **kwargs):
            result = real(*args, **kwargs)
            self.entries["alpha"]["updatedAt"] = "2026-02-01"
            self.write_lock()
            return result

        with mock.patch.object(u, "verify_history", side_effect=changed):
            with self.assertRaisesRegex(u.CatalogError, "UPDATE_PROFILE_CHANGED"):
                self.prove()

    def test_history_auxiliary_bytes_changed_after_comparison_blocks(self):
        folder = self.historical_fixture()
        real = u.verify_history

        def changed(*args, **kwargs):
            result = real(*args, **kwargs)
            (folder / "fixture.txt").write_bytes(b"changed")
            return result

        with mock.patch.object(u, "verify_history", side_effect=changed):
            with self.assertRaisesRegex(u.CatalogError, "UPDATE_HISTORY_BYTES_CHANGED"):
                self.prove()

    def test_history_extra_file_after_comparison_blocks_without_read(self):
        folder = self.historical_fixture()
        real = u.verify_history

        def changed(*args, **kwargs):
            result = real(*args, **kwargs)
            (folder / "private.txt").write_bytes(b"fixture")
            return result

        with mock.patch.object(u, "verify_history", side_effect=changed), \
                mock.patch.object(u, "snapshot", wraps=u.snapshot) as read:
            with self.assertRaisesRegex(u.CatalogError, "UPDATE_HISTORY_INVENTORY_CHANGED"):
                self.prove()
            read.assert_not_called()

    def test_history_raw_changed_after_comparison_blocks(self):
        self.historical_fixture()
        real = u.verify_history

        def changed(*args, **kwargs):
            result = real(*args, **kwargs)
            (self.raw / "alpha" / "fixture.txt").write_bytes(b"changed")
            return result

        with mock.patch.object(u, "verify_history", side_effect=changed):
            with self.assertRaisesRegex(u.CatalogError, "UPDATE_HISTORY_RAW_CHANGED"):
                self.prove()

    def test_history_floating_not_treated_as_pin(self):
        self.historical_fixture(floating=True)
        with self.assertRaisesRegex(u.CatalogError, "UPDATE_HISTORY_PIN_REQUIRED"):
            self.prove()

    def test_history_downgrade_not_authorized(self):
        self.historical_fixture()
        target = json.loads(self.single)
        target["skills"][0].update(version="0.0.0", ref="refs/tags/alpha/v0.0.0")
        self.single = json.dumps(target).encode()
        with self.assertRaisesRegex(u.CatalogError, "UPDATE_HISTORY_METADATA_BLOCKED"):
            self.prove()

    def test_history_multi_selection_refused(self):
        self.historical_fixture()
        self.single = self.resolution
        with self.assertRaisesRegex(u.CatalogError, "UPDATE_HISTORY_SELECTION"):
            self.prove()


    def prove_floating(self):
        observed = self.observation
        observed.update(repository_id=u.REPO_ID, observed_main_commit="9" * 40)
        observed["skill"].update(ref="main", tag_object=observed["historical_anchor"]["tag_object"])
        with mock.patch.object(gh_stage, "observe_floating_main", return_value=observed):
            return u.prove_historical_floating(self.repository, self.root, self.single,
                                               self.raw, anchor_version="0.0.88")

    def test_floating_history_binds_real_bytes_and_lock(self):
        self.historical_fixture(floating=True)
        result = self.prove_floating()
        self.assertEqual(result["status"], "HISTORICAL_FLOATING_PROFILE_MATCH")
        self.assertEqual(result["lock"], "METADATA_AGREES_REOBSERVED")
        self.assertEqual(result["observed_main_commit"], "9" * 40)
        self.assertEqual(result["install_commit"], "NOT_VERIFIED")
        self.assertFalse(result["apply_authorized"])

    def test_floating_history_rejects_pinned_profile(self):
        self.historical_fixture()
        with self.assertRaisesRegex(u.CatalogError, "UPDATE_HISTORY_FLOATING_REQUIRED"):
            self.prove_floating()

    def test_floating_history_changed_body_blocks(self):
        folder = self.historical_fixture(floating=True)
        header = folder / "SKILL.md"
        header.write_bytes(header.read_bytes().replace(b"Body", b"Changed"))
        with self.assertRaisesRegex(u.CatalogError, "GH_BODY_CHANGED"):
            self.prove_floating()

    def diagnose_conflict(self, *, floating=False):
        if floating:
            observed = self.observation
            observed.update(repository_id=u.REPO_ID, observed_main_commit="9" * 40)
            observed["skill"].update(ref="main", tag_object=observed["historical_anchor"]["tag_object"])
        name = "observe_floating_main" if floating else "observe_historical_pin"
        with mock.patch.object(gh_stage, name, return_value=self.observation):
            return u.diagnose_historical_lock_conflict(
                self.repository, self.root, self.single, self.raw,
                anchor_version="0.0.88", floating=floating)

    def test_conflict_diagnosis_keeps_pinned_lock_blocked_and_redacted(self):
        self.historical_fixture()
        self.entries["alpha"]["skillFolderHash"] = "0" * 40
        self.entries["alpha"]["private_fixture_key"] = "private_fixture_value"
        self.write_lock()
        before = (self.root / lock.NAME).read_bytes()
        result = self.diagnose_conflict()
        self.assertEqual(result["status"], "HISTORICAL_BYTES_MATCH_LOCK_CONFLICT")
        self.assertEqual(result["lock"], "MISMATCH_REOBSERVED")
        self.assertEqual(result["reason"], "LOCK_CONFLICT_UNRESOLVED")
        self.assertEqual(result["decision"], "BLOCKED")
        self.assertEqual(result["lock_ownership"], "NOT_VERIFIED")
        self.assertEqual(result["lock_sha256"], lock.dig(before))
        self.assertFalse(result["apply_authorized"])
        self.assertFalse(result["snapshot_atomic"])
        self.assertNotIn("private_fixture", json.dumps(result))
        self.assertEqual((self.root / lock.NAME).read_bytes(), before)
        with self.assertRaisesRegex(u.CatalogError, "UPDATE_HISTORY_METADATA_BLOCKED"):
            self.prove()

    def test_conflict_diagnosis_floating_with_unexpected_pin(self):
        self.historical_fixture(floating=True)
        self.entries["alpha"]["pinnedRef"] = "unrelated-fixture-pin"
        self.write_lock()
        result = self.diagnose_conflict(floating=True)
        self.assertEqual(result["status"], "HISTORICAL_BYTES_MATCH_LOCK_CONFLICT")
        self.assertEqual(result["lock_diagnostics"]["fields"]["pinnedRef"], "UNEXPECTED")
        self.assertNotIn("unrelated-fixture-pin", json.dumps(result))
        self.assertFalse(result["apply_authorized"])

    def test_conflict_diagnosis_refuses_matching_or_absent_lock(self):
        self.historical_fixture()
        with self.assertRaisesRegex(u.CatalogError, "UPDATE_HISTORY_CONFLICT_REQUIRED"):
            self.diagnose_conflict()
        self.entries.clear()
        self.write_lock()
        with self.assertRaisesRegex(u.CatalogError, "UPDATE_HISTORY_CONFLICT_REQUIRED"):
            self.diagnose_conflict()

    def test_conflict_diagnosis_rejects_modified_bytes(self):
        folder = self.historical_fixture()
        self.entries["alpha"]["skillFolderHash"] = "0" * 40
        self.write_lock()
        header = folder / "SKILL.md"
        header.write_bytes(header.read_bytes().replace(b"Body", b"Changed"))
        with self.assertRaisesRegex(u.CatalogError, "GH_BODY_CHANGED"):
            self.diagnose_conflict()

    def test_conflict_diagnosis_rejects_changed_lock(self):
        self.historical_fixture()
        self.entries["alpha"]["skillFolderHash"] = "0" * 40
        self.write_lock()
        real = u.verify_history

        def changed(*args, **kwargs):
            result = real(*args, **kwargs)
            self.entries["alpha"]["updatedAt"] = "2026-02-01"
            self.write_lock()
            return result

        with mock.patch.object(u, "verify_history", side_effect=changed):
            with self.assertRaisesRegex(u.CatalogError, "UPDATE_PROFILE_CHANGED"):
                self.diagnose_conflict()

    def test_conflict_diagnosis_refuses_downgrade(self):
        self.historical_fixture()
        self.entries["alpha"]["skillFolderHash"] = "0" * 40
        self.write_lock()
        target = json.loads(self.single)
        target["skills"][0].update(version="0.0.0", ref="refs/tags/alpha/v0.0.0")
        self.single = json.dumps(target).encode()
        with mock.patch.object(u, "verify_history") as check:
            with self.assertRaisesRegex(u.CatalogError, "UPDATE_HISTORY_DOWNGRADE"):
                self.diagnose_conflict()
            check.assert_not_called()
