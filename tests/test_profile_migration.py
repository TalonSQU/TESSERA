"""Historical migration plans use actual fixture bytes and detached locks."""
import contextlib
import io
import itertools
import json
import os
import pathlib
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "tools"))
import profile_migration as m
import tessera as cli
import profile_lock as lock
import profile_batch_apply
import profile_metadata_journal as mj
import profile_metadata_lock as ml
import profile_metadata_transaction as mt
import profile_metadata_steps as ms
import profile_journal as pj
from profile_move import move_verified
import gh_stage
from catalog_index import CatalogError, REPO, LEGACY_REPO, REPO_ID
from profile_plan import Budget
from skill_tree import snapshot_raw


class MigrationTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = pathlib.Path(temp.name).resolve()
        self.current = self.root / "current" / ".agents"
        self.incoming = self.root / "incoming" / ".agents"
        self.raw = self.root / "target-raw"
        for p in (self.current / "skills", self.incoming / "skills", self.raw):
            p.mkdir(parents=True)
        self.history, self.old, self.fresh, self.witness, self.refs = {}, {}, {}, {}, {}
        self.target_rows = []
        self.release = {"id": 7, "tag_name": "v0.1.1", "draft": False,
                        "prerelease": False, "immutable": True,
                        "published_at": "2026-01-01T00:00:00Z"}
        self.neighbor = {"opaque": "unchanged-fixture"}

    @staticmethod
    def write_extra_files(folder, paths):
        for relative in paths:
            path = folder / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"extra fixture")

    def raw_skill(self, root, name, v, *, extra_files=()):
        folder = root / name
        folder.mkdir(parents=True)
        (folder / "VERSION").write_bytes((v + "\n").encode())
        (folder / "SKILL.md").write_bytes(
            ("---\nname: " + name + "\ndescription: Fixture\n---\nBody\n").encode())
        (folder / "fixture.txt").write_bytes(b"fixture")
        self.write_extra_files(folder, extra_files)
        return snapshot_raw(folder, Budget())[1]

    def installed(self, root, name, v, tree, source, ref, floating, *, extra_files=()):
        folder = root / "skills" / name
        folder.mkdir()
        (folder / "VERSION").write_bytes((v + "\n").encode())
        (folder / "fixture.txt").write_bytes(b"fixture")
        self.write_extra_files(folder, extra_files)
        tracking = {"github-repo": "https://github.com/" + source,
                    "github-path": "skills/" + name, "github-ref": ref, "github-tree-sha": tree}
        if not floating:
            tracking["github-pinned"] = ref
        header = "---\nname: " + name + "\ndescription: Fixture\nmetadata:\n"
        (folder / "SKILL.md").write_bytes((header + "".join("    " + k + ": " + x + "\n"
            for k, x in tracking.items()) + "---\nBody\n").encode())
        entry = {"source": source, "sourceType": "github",
                 "sourceUrl": "https://github.com/" + source + ".git",
                 "skillPath": "skills/" + name + "/SKILL.md", "skillFolderHash": tree,
                 "installedAt": "old" if root == self.current else "new",
                 "updatedAt": "old" if root == self.current else "new"}
        if not floating:
            entry["pinnedRef"] = ref
        return entry

    def add(self, name, *, floating=False, same=False, old_extra=(), new_extra=()):
        anchor = "0.0." + str(88 + len(self.history))
        old_raw = self.root / ("raw-" + name)
        self.history[name] = (anchor, old_raw)
        tree = self.raw_skill(old_raw, name, "0.0.1", extra_files=old_extra)
        old_ref = "refs/heads/main" if floating else "refs/tags/" + name + "/v0.0.1"
        self.old[name] = self.installed(self.current, name, "0.0.1", tree, LEGACY_REPO, old_ref, floating,
                                        extra_files=old_extra)
        v = "0.0.1" if same else "0.0.2"
        new_tree = self.raw_skill(self.raw, name, v, extra_files=new_extra)
        new_ref = "refs/tags/" + name + "/v" + v
        self.fresh[name] = self.installed(self.incoming, name, v, new_tree, REPO, new_ref, False,
                                          extra_files=new_extra)
        root_tag = ("%040x" % (100 + len(self.history)))
        commit = ("%040x" % (200 + len(self.history)))
        skill_tag = root_tag if floating else ("%040x" % (300 + len(self.history)))
        anchor_ref = "refs/tags/v" + anchor
        self.refs[anchor_ref] = (root_tag, commit)
        if not floating:
            self.refs[old_ref] = (skill_tag, commit)
        self.witness[name] = {"historical_anchor": {"ref": anchor_ref, "tag_object": root_tag, "commit": commit},
                              "skill": {"id": name, "path": "skills/" + name, "version": "0.0.1",
                                        "tree": tree, "ref": old_ref, "tag_object": skill_tag, "commit": commit},
                              "repository_id": REPO_ID, "observed_main_commit": "9" * 40, "api_calls": 1}
        self.target_rows.append({"id": name, "path": "skills/" + name, "version": v,
                                 "ref": new_ref, "tree": new_tree,
                                 "tag_object": "a" * 40, "commit": "b" * 40})
        self.write_locks()

    def write_locks(self):
        (self.current / lock.NAME).write_bytes(lock.encoded(
            {"version": 3, "skills": {**self.old, "neighbor": self.neighbor}}))
        (self.incoming / lock.NAME).write_bytes(lock.encoded({"version": 3, "skills": self.fresh}))

    def resolve(self, *args, **kwargs):
        self.assertEqual(kwargs["skills"], sorted(self.history))
        self.assertEqual(kwargs["operation"], "update")
        return {"status": "RESOLVED", "repository": REPO, "operation": "update",
                "catalog_ref": "refs/tags/v0.1.1", "catalog_tag_object": "c" * 40,
                "catalog_commit": "d" * 40, "selection": "EXPLICIT",
                "catalog_skill_count": 4, "selected_count": len(self.target_rows),
                "unselected_count": 4 - len(self.target_rows), "skills": self.target_rows,
                "install_authorized": False, "api_calls": 1}

    def get(self, path):
        if not path:
            return {"id": int(REPO_ID), "full_name": REPO}
        if path in ("releases/latest", "releases/tags/v0.1.1"):
            return dict(self.release)
        if path == "git/ref/heads/main":
            return {"ref": "refs/heads/main", "object": {"type": "commit", "sha": "9" * 40}}
        for ref, (tag, commit) in self.refs.items():
            if path == "git/ref/" + ref.removeprefix("refs/"):
                return {"ref": ref, "object": {"type": "tag", "sha": tag}}
            if path == "git/tags/" + tag:
                return {"sha": tag, "tag": ref.removeprefix("refs/tags/"), "message": "fixture",
                        "object": {"type": "commit", "sha": commit}}
        self.fail("unexpected endpoint")

    def historical(self, get, **kwargs):
        return self.witness[kwargs["skill"]]

    def plan(self, *, resolve=None, **options):
        with mock.patch.object(m, "resolve", side_effect=resolve or self.resolve), \
                mock.patch.object(gh_stage, "observe_historical_pin", side_effect=self.historical), \
                mock.patch.object(gh_stage, "observe_floating_main", side_effect=self.historical):
            return m.plan(self.get, self.current, self.incoming, self.raw,
                          catalog_version=options.pop("catalog_version", "0.1.1"),
                          history=self.history, **options)

    def test_mixed_plan_preserves_lock_entries_and_is_not_apply_receipt(self):
        self.add("alpha")
        self.add("beta", floating=True, same=True)
        old_bytes = (self.current / lock.NAME).read_bytes()
        new_bytes = (self.incoming / lock.NAME).read_bytes()
        result = self.plan()
        self.assertEqual(result["status"], "HISTORICAL_MIGRATION_PLAN_ONLY")
        self.assertEqual([r["kind"] for r in result["records"]],
                         ["UPGRADE_REVIEW", "SAME_VERSION_METADATA_REVIEW"])
        expected = {**{k: {**v, "installedAt": "old"} for k, v in self.fresh.items()},
                    "neighbor": self.neighbor}
        self.assertEqual(result["desired_lock_sha256"],
                         lock.dig(lock.encoded({"version": 3, "skills": expected})))
        self.assertEqual(result["plan_sha256"], m.fingerprint(
            {k: v for k, v in result.items() if k != "plan_sha256"}))
        self.assertFalse(result["apply_authorized"])
        self.assertFalse(result["snapshot_atomic"])
        self.assertNotIn("neighbor", json.dumps(result))
        self.assertEqual((self.current / lock.NAME).read_bytes(), old_bytes)
        self.assertEqual((self.incoming / lock.NAME).read_bytes(), new_bytes)
        with self.assertRaisesRegex(CatalogError, "BATCH_INPUT"):
            profile_batch_apply.manifest(result)


    def test_upgrade_exact_old_new_inventories_and_renames(self):
        self.add("alpha", old_extra=("legacy.txt",),
                 new_extra=("notes/current.txt", "notes/extra.txt"))
        self.add("beta", floating=True, same=True)
        before = (self.current / lock.NAME).read_bytes()
        incoming = (self.incoming / lock.NAME).read_bytes()
        report = self.plan()
        upgrade, same = report["records"]
        self.assertEqual(upgrade["old_file_paths"],
                         ["SKILL.md", "VERSION", "fixture.txt", "legacy.txt"])
        self.assertEqual(upgrade["new_file_paths"],
                         ["SKILL.md", "VERSION", "fixture.txt", "notes/current.txt", "notes/extra.txt"])
        self.assertEqual(upgrade["replacement_file_paths"],
                         sorted(set(upgrade["old_file_paths"]) | set(upgrade["new_file_paths"])))
        self.assertNotIn("old_file_paths", same)
        self.assertNotIn("new_file_paths", same)
        self.assertEqual(report["plan_sha256"], m.fingerprint(
            {k: v for k, v in report.items() if k != "plan_sha256"}))
        self.assertFalse(report["apply_authorized"])
        with self.assertRaisesRegex(CatalogError, "BATCH_INPUT"):
            profile_batch_apply.manifest(report)
        profile, stage, backup = self.current / "skills", self.incoming / "skills", self.root / "backup"
        backup.mkdir()
        old = ("0.0.1", upgrade["old_proof"]["stage_sha256"])
        new = ("0.0.2", upgrade["new_proof"]["stage_sha256"])
        def observed():
            return m._observe_upgrade_layout(profile, stage, backup, upgrade, Budget())[0]
        self.assertEqual(observed(), (old, new, None))
        (profile / "alpha").rename(backup / "alpha")
        self.assertEqual(observed(), (None, new, old))
        (stage / "alpha").rename(profile / "alpha")
        self.assertEqual(observed(), (new, None, old))
        (profile / "alpha").rename(stage / "alpha")
        self.assertEqual(observed(), (None, new, old))
        (backup / "alpha").rename(profile / "alpha")
        self.assertEqual(observed(), (old, new, None))
        self.assertTrue((profile / "alpha/legacy.txt").is_file())
        self.assertFalse((profile / "alpha/notes").exists())
        self.assertEqual((self.current / lock.NAME).read_bytes(), before)
        self.assertEqual((self.incoming / lock.NAME).read_bytes(), incoming)

    def test_upgrade_refuses_unexpected_incoming_file(self):
        self.add("alpha", new_extra=("notes/current.txt",))
        (self.incoming / "skills/alpha/rogue.txt").write_bytes(b"not in public tree")
        with self.assertRaises(CatalogError):
            self.plan()

    def test_upgrade_scope_rejects_missing_or_inconsistent_lists(self):
        self.add("alpha", new_extra=("notes/current.txt",))
        record = self.plan()["records"][0]
        for changed in ({k: v for k, v in record.items() if k != "old_file_paths"},
                        {**record, "replacement_file_paths": record["old_file_paths"]},
                        {**record, "new_file_paths": list(reversed(record["new_file_paths"]))},
                        {**record, "new_file_paths": record["new_file_paths"] + ["../outside"]}):
            with self.subTest(changed=changed), self.assertRaises(CatalogError):
                m._upgrade_copy_scopes(changed)

    def test_upgrade_double_observation_refuses_drift(self):
        self.add("alpha")
        record = self.plan()["records"][0]
        backup = self.root / "backup"
        backup.mkdir()
        real = m._observe_layout
        calls = 0
        def drift(*args, **kwargs):
            nonlocal calls
            result = real(*args, **kwargs)
            calls += 1
            if calls == 1:
                (self.current / "skills/alpha").rename(backup / "alpha")
            return result
        with mock.patch.object(m, "_observe_layout", side_effect=drift):
            with self.assertRaisesRegex(CatalogError, "UPGRADE_RECOVERY_CHANGED"):
                m._observe_upgrade_layout(self.current / "skills", self.incoming / "skills",
                                          backup, record, Budget())

    def mixed_upgrade_lock_inputs(self):
        self.add("alpha", old_extra=("legacy.txt",), new_extra=("notes/current.txt",))
        self.add("beta", floating=True, same=True)
        self.add("gamma", floating=True)
        original = {"version": 3, "skills": {**self.old, "neighbor": self.neighbor},
                    "extra": {"opaque": "unchanged-fixture"}}
        before = json.dumps(original, indent=2).encode("utf-8") + b"\n"
        (self.current / lock.NAME).write_bytes(before)
        incoming = (self.incoming / lock.NAME).read_bytes()
        report = self.plan()
        desired = lock.encoded({**original, "skills": {
            **{k: {**v, "installedAt": "old"} for k, v in self.fresh.items()},
            "neighbor": self.neighbor}})
        self.assertEqual(report["desired_lock_sha256"], lock.dig(desired))
        return report, before, incoming, desired

    @staticmethod
    def seal_upgrade_report(report):
        report = {k: v for k, v in report.items() if k != "plan_sha256"}
        return {**report, "plan_sha256": m.fingerprint(report)}

    def test_mixed_historical_lock_contract_from_fixture_plan(self):
        report, before, incoming, desired = self.mixed_upgrade_lock_inputs()
        got, names, result = m._mixed_historical_lock_contract(
            m.canonical(report), report["plan_sha256"], before, incoming)
        self.assertEqual(got, report)
        self.assertEqual(names, {"alpha", "beta", "gamma"})
        self.assertEqual(result, desired)
        self.assertFalse(got["apply_authorized"])
        self.assertEqual((self.current / lock.NAME).read_bytes(), before)
        self.assertEqual((self.incoming / lock.NAME).read_bytes(), incoming)
        self.assertEqual(lock.parse(result)["skills"]["neighbor"], self.neighbor)
        self.assertEqual(lock.parse(result)["extra"], lock.parse(before)["extra"])
        with self.assertRaisesRegex(CatalogError, "METADATA_RECOVERY_KIND"):
            m._same_version_lock_contract(m.canonical(report), before, incoming)
        with self.assertRaisesRegex(CatalogError, "BATCH_INPUT"):
            profile_batch_apply.manifest(report)

    def test_forward_review_binds_independent_plan_and_profile_scope(self):
        report, before, incoming, _ = self.mixed_upgrade_lock_inputs()
        raw = m.canonical(report)
        result = m.review_forward_binding(raw, before, incoming,
            expected_plan_sha256=report["plan_sha256"],
            expected_profile_scope_sha256=report["profile_scope_sha256"])
        self.assertEqual(result["status"], "FORWARD_REVIEW_BINDING_ONLY")
        self.assertEqual(result["selected_count"], 3)
        self.assertEqual(result["decision"], "BLOCKED")
        self.assertFalse(result["apply_authorized"])
        self.assertFalse(result["current_scope_rechecked"])
        self.assertEqual(result["exclusive_access"], "NOT_VERIFIED")
        for field, code in (("expected_plan_sha256", "UPGRADE_BIND_PLAN_DIGEST"),
                            ("expected_profile_scope_sha256", "FORWARD_BIND_PROFILE_SCOPE")):
            inputs = {"expected_plan_sha256": report["plan_sha256"],
                      "expected_profile_scope_sha256": report["profile_scope_sha256"]}
            inputs[field] = "0" * 64
            with self.subTest(field=field), self.assertRaisesRegex(CatalogError, code):
                m.review_forward_binding(raw, before, incoming, **inputs)

        changed = self.seal_upgrade_report({**report, "profile_scope_sha256": "1" * 64})
        with self.assertRaisesRegex(CatalogError, "UPGRADE_BIND_PLAN_DIGEST"):
            m.review_forward_binding(m.canonical(changed), before, incoming,
                expected_plan_sha256=report["plan_sha256"],
                expected_profile_scope_sha256=report["profile_scope_sha256"])
        with self.assertRaisesRegex(CatalogError, "FORWARD_BIND_PROFILE_SCOPE"):
            m.review_forward_binding(m.canonical(changed), before, incoming,
                expected_plan_sha256=changed["plan_sha256"],
                expected_profile_scope_sha256=report["profile_scope_sha256"])
        with self.assertRaises(CatalogError):
            m.review_forward_binding(raw + b" ", before, incoming,
                expected_plan_sha256=report["plan_sha256"],
                expected_profile_scope_sha256=report["profile_scope_sha256"])
        with self.assertRaises(CatalogError):
            m.review_forward_binding(raw, before + b" ", incoming,
                expected_plan_sha256=report["plan_sha256"],
                expected_profile_scope_sha256=report["profile_scope_sha256"])

    def test_cli_forward_binding_recomputes_and_never_authorizes(self):
        self.add("alpha")
        self.add("beta", floating=True, same=True)
        args = self.cli_args()
        before = (self.current / lock.NAME).read_bytes()
        incoming = (self.incoming / lock.NAME).read_bytes()
        code, stdout, stderr = self.cli_run(args)
        self.assertEqual((code, stderr), (0, ""))
        report = json.loads(stdout)
        flags = ["--bind-forward-plan-sha256", report["plan_sha256"],
                 "--bind-profile-scope-sha256", report["profile_scope_sha256"]]
        code, stdout, stderr = self.cli_run(args + flags)
        self.assertEqual((code, stderr), (0, ""))
        result = json.loads(stdout)
        self.assertEqual(result["status"], "FORWARD_REVIEW_BINDING_ONLY")
        self.assertFalse(result["apply_authorized"])
        self.assertFalse(result["current_scope_rechecked"])
        self.assertEqual(result["decision"], "BLOCKED")
        self.assertEqual((self.current / lock.NAME).read_bytes(), before)
        self.assertEqual((self.incoming / lock.NAME).read_bytes(), incoming)
        self.assertNotIn(str(self.root), stdout)
        changed = flags.copy()
        changed[1] = "0" * 64
        code, stdout, stderr = self.cli_run(args + changed)
        self.assertEqual((code, stdout), (2, ""))
        self.assertIn("UPGRADE_BIND_PLAN_DIGEST", stderr)

        with mock.patch.object(cli, "gh_transport") as transport, \
             contextlib.redirect_stderr(io.StringIO()):
            for invalid in (flags[:2], flags[2:], flags[:-1] + ["invalid"], flags + ["--apply"],
                            flags + ["--defer-review"]):
                with self.subTest(invalid=invalid):
                    self.assertEqual(cli.main(args + invalid), 2)
            transport.assert_not_called()

    def test_forward_binding_rechecks_profile_root_identity_after_plan(self):
        report, _, _, _ = self.mixed_upgrade_lock_inputs()
        result = cli.historical_forward_binding(report, self.current, self.incoming,
            plan_sha256=report["plan_sha256"], scope_sha256=report["profile_scope_sha256"])
        self.assertTrue(result["profile_root_identity_rechecked"])
        self.assertFalse(result["current_scope_rechecked"])
        profile = self.current / "skills"
        profile.rename(self.current / "retained-skills")
        profile.mkdir()
        with self.assertRaisesRegex(CatalogError, "FORWARD_PROFILE_ROOT_CHANGED"):
            cli.historical_forward_binding(report, self.current, self.incoming,
                plan_sha256=report["plan_sha256"], scope_sha256=report["profile_scope_sha256"])

    def test_forward_binding_rechecks_skills_identity_independently(self):
        report, _, _, _ = self.mixed_upgrade_lock_inputs()
        skills = (self.current / "skills").lstat()
        original_identity = m.identity

        def changed_skills_identity(info):
            value = original_identity(info)
            if (info.st_dev, info.st_ino) == (skills.st_dev, skills.st_ino):
                return (*value, "changed-skills-identity")
            return value

        # Simulate only the skills identity changing, keeping .agents unchanged.
        with mock.patch.object(m, "identity", side_effect=changed_skills_identity):
            with self.assertRaisesRegex(CatalogError, "FORWARD_PROFILE_ROOT_CHANGED"):
                m.recheck_forward_profile_scope(self.current, report["profile_scope_sha256"])

    def test_upgrade_identity_negative_matrix(self):
        self.add("alpha")
        record = self.plan()["records"][0]
        self.assertEqual(m._validate_upgrade_record(record)[0], "alpha")
        changes = (("installed", "source", "attacker/other"),
                   ("installed", "repository_id", "123"),
                   ("installed", "tree", "f" * 40),
                   ("installed", "pin", "refs/tags/alpha/v0.0.0"),
                   ("new_proof", "ref", "refs/heads/main"),
                   ("new_proof", "tree", record["old_proof"]["tree"]),
                   ("new_proof", "commit", record["old_proof"]["commit"]),
                   ("new_proof", "tag_object", record["old_proof"]["tag_object"]),
                   ("new_proof", "raw_sha256", record["old_proof"]["raw_sha256"]),
                   ("new_proof", "stage_sha256", record["old_proof"]["stage_sha256"]),
                   ("new_proof", "version", "0.0.0"),
                   ("historical_anchor", "commit", "f" * 40),
                   ("historical_anchor", "ref", "refs/heads/main"))
        for parent, key, value in changes:
            changed = json.loads(m.canonical(record))
            changed[parent][key] = value
            with self.subTest(parent=parent, key=key), self.assertRaises(CatalogError):
                m._validate_upgrade_record(changed)
        changed = json.loads(m.canonical(record))
        changed["id"] = changed["old_proof"]["id"] = changed["new_proof"]["id"] = "con"
        with self.assertRaisesRegex(CatalogError, "UPGRADE_BIND_ID"):
            m._validate_upgrade_record(changed)

    def test_upgrade_floating_anchor_mismatch_refused(self):
        self.add("alpha", floating=True)
        record = self.plan()["records"][0]
        self.assertEqual(m._validate_upgrade_record(record)[0], "alpha")
        for field in ("tag", "head"):
            changed = json.loads(m.canonical(record))
            if field == "tag":
                changed["historical_anchor"]["tag_object"] = "f" * 40
            else:
                changed["observed_main_commit"] = record["old_proof"]["commit"]
            with self.subTest(field=field), self.assertRaisesRegex(CatalogError, "UPGRADE_BIND_FLOATING"):
                m._validate_upgrade_record(changed)

    def test_mixed_historical_lock_refuses_rehashed_plan_and_bad_scopes(self):
        report, before, incoming, _ = self.mixed_upgrade_lock_inputs()
        changed = json.loads(m.canonical(report))
        changed["records"][0]["historical_anchor"]["ref"] = "refs/tags/v0.0.89"
        changed = self.seal_upgrade_report(changed)
        with self.assertRaisesRegex(CatalogError, "UPGRADE_BIND_PLAN_DIGEST"):
            m._mixed_historical_lock_contract(m.canonical(changed), report["plan_sha256"],
                                              before, incoming)
        for change in ({"path_scope": "WRONG"},
                       {"old_file_paths": ["SKILL.md", "VERSION"]},
                       {"replacement_file_paths": ["SKILL.md", "VERSION", "../escape"]}):
            changed = json.loads(m.canonical(report))
            changed["records"][1].update(change)
            changed = self.seal_upgrade_report(changed)
            with self.subTest(change=change), self.assertRaises(CatalogError):
                m._mixed_historical_lock_contract(m.canonical(changed), changed["plan_sha256"],
                                                  before, incoming)

    def test_mixed_historical_lock_refuses_rehashed_bad_rows(self):
        report, before, incoming, _ = self.mixed_upgrade_lock_inputs()
        for direction in ("before", "incoming"):
            old, fresh = lock.parse(before), lock.parse(incoming)
            (old if direction == "before" else fresh)["skills"]["alpha"]["skillFolderHash"] = "f" * 40
            bb, ii = lock.encoded(old), lock.encoded(fresh)
            changed = self.seal_upgrade_report({**report, "current_lock_sha256": lock.dig(bb),
                "incoming_lock_sha256": lock.dig(ii), "desired_lock_sha256":
                lock.dig(m.desired_lock_bytes(old, fresh, {"alpha", "beta", "gamma"}))})
            with self.subTest(direction=direction), self.assertRaises(CatalogError):
                m._mixed_historical_lock_contract(m.canonical(changed), changed["plan_sha256"], bb, ii)

    def test_mixed_historical_lock_requires_at_least_one_upgrade(self):
        report, before, incoming, desired = self.same_version_lock_inputs()
        self.assertEqual(m._same_version_lock_contract(m.canonical(report), before, incoming)[2], desired)
        with self.assertRaisesRegex(CatalogError, "UPGRADE_BIND_UPGRADE_REQUIRED"):
            m._mixed_historical_lock_contract(m.canonical(report), report["plan_sha256"],
                                              before, incoming)

    def upgrade_journal_inputs(self):
        report, before, incoming, _ = self.mixed_upgrade_lock_inputs()
        roots = {d: self.root / ("upgrade-" + d.lower()) for d in mj.DIRECTIONS}
        for root in roots.values():
            root.mkdir()
        record = report["records"][0]
        return report, before, incoming, roots, record

    @staticmethod
    def write_upgrade_phase(root, report, record, direction, index):
        expected = mj._upgrade_expected(report, record, direction, report["plan_sha256"])
        raw = m.canonical({**expected, "phase": pj.PHASES[index]})
        (root / pj.FILES[index]).write_bytes(raw)
        return raw

    def test_upgrade_journal_observes_forward_reverse_and_cancel(self):
        report, before, incoming, roots, record = self.upgrade_journal_inputs()
        f, rev, cancel = (roots[d] for d in ("FORWARD", "REVERSE", "CANCEL"))
        args = (f, m.canonical(report), report["plan_sha256"], "alpha", before, incoming)
        self.write_upgrade_phase(f, report, record, "FORWARD", 0)
        self.write_upgrade_phase(cancel, report, record, "CANCEL", 0)
        self.write_upgrade_phase(cancel, report, record, "CANCEL", 3)
        got = mj.observe_upgrade(*args, cancel_root=cancel)
        self.assertEqual(got["status"], "UPGRADE_JOURNAL_OBSERVATION_ONLY")
        self.assertEqual(got["cancel_phase"], "VERIFIED")
        self.assertFalse(got["apply_authorized"])
        with self.assertRaisesRegex(CatalogError, "METADATA_JOURNAL_REVERSE_BOUNDARY"):
            mj.observe_upgrade(*args, reverse_root=rev)
        with self.assertRaisesRegex(CatalogError, "METADATA_JOURNAL_DIRECTION"):
            mj.observe_upgrade(*args, reverse_root=rev, cancel_root=cancel)
        for index in (1, 2, 3):
            self.write_upgrade_phase(f, report, record, "FORWARD", index)
        for index in (0, 1, 2, 3):
            self.write_upgrade_phase(rev, report, record, "REVERSE", index)
        got = mj.observe_upgrade(*args, reverse_root=rev)
        self.assertEqual((got["forward_phase"], got["reverse_phase"]), ("VERIFIED", "VERIFIED"))
        self.assertEqual(got["record_counts"], {"FORWARD": 4, "REVERSE": 4})
        self.assertFalse(got["apply_authorized"])
        with self.assertRaisesRegex(CatalogError, "METADATA_JOURNAL_CANCEL_BOUNDARY"):
            mj.observe_upgrade(*args, cancel_root=cancel)
        self.assertEqual((self.current / lock.NAME).read_bytes(), before)
        self.assertEqual((self.incoming / lock.NAME).read_bytes(), incoming)

    def test_upgrade_journal_refuses_tampered_identity_and_gap(self):
        report, before, incoming, roots, record = self.upgrade_journal_inputs()
        f = roots["FORWARD"]
        args = (f, m.canonical(report), report["plan_sha256"], "alpha", before, incoming)
        expected = mj._upgrade_expected(report, record, "FORWARD", report["plan_sha256"])
        raw = self.write_upgrade_phase(f, report, record, "FORWARD", 0)
        for key, value in (("old_version", "0.0.0"), ("new_version", "0.0.3"),
                           ("scope_sha256", "f" * 64), ("plan_sha256", "f" * 64),
                           ("direction", "REVERSE"), ("kind", "SAME_VERSION_METADATA_JOURNAL")):
            (f / pj.FILES[0]).write_bytes(m.canonical({**expected, "phase": "PREPARED", key: value}))
            with self.subTest(key=key), self.assertRaisesRegex(CatalogError, "METADATA_JOURNAL_RECORD"):
                mj.observe_upgrade(*args)
        (f / pj.FILES[0]).write_bytes(raw)
        self.write_upgrade_phase(f, report, record, "FORWARD", 2)
        with self.assertRaisesRegex(CatalogError, "JOURNAL_PHASE_GAP"):
            mj.observe_upgrade(*args)

    def test_upgrade_journal_refuses_rehashed_plan_and_other_record(self):
        report, before, incoming, roots, record = self.upgrade_journal_inputs()
        changed = json.loads(m.canonical(report))
        changed["records"][0]["historical_anchor"]["ref"] = "refs/tags/v0.0.89"
        changed = self.seal_upgrade_report(changed)
        with self.assertRaisesRegex(CatalogError, "UPGRADE_BIND_PLAN_DIGEST"):
            mj._upgrade_expected(changed, changed["records"][0], "FORWARD", report["plan_sha256"])
        with self.assertRaisesRegex(CatalogError, "UPGRADE_BIND_DIRECTION"):
            mj._upgrade_expected(report, record, "UNKNOWN", report["plan_sha256"])
        with self.assertRaisesRegex(CatalogError, "UPGRADE_RECOVERY_SCOPE"):
            mj.observe_upgrade(roots["FORWARD"], m.canonical(report), report["plan_sha256"],
                               "beta", before, incoming)

    def test_upgrade_journal_refuses_drift_between_observations(self):
        report, before, incoming, roots, record = self.upgrade_journal_inputs()
        f = roots["FORWARD"]
        self.write_upgrade_phase(f, report, record, "FORWARD", 0)
        original = mj._history
        calls = 0
        def changed(root, expected):
            nonlocal calls
            calls += 1
            if calls == 2:
                self.write_upgrade_phase(f, report, record, "FORWARD", 1)
            return original(root, expected)
        with mock.patch.object(mj, "_history", side_effect=changed):
            with self.assertRaisesRegex(CatalogError, "METADATA_JOURNAL_CHANGED"):
                mj.observe_upgrade(f, m.canonical(report), report["plan_sha256"],
                                   "alpha", before, incoming)

    def same_version_lock_inputs(self):
        self.add("alpha", floating=True, same=True)
        self.add("beta", floating=True, same=True)
        # Preserve noncanonical original bytes and unrelated top-level fields.
        original = {"version": 3, "skills": {**self.old, "neighbor": self.neighbor},
                    "extra": {"opaque": "unchanged-fixture"}}
        before = json.dumps(original, indent=2).encode("utf-8") + b"\n"
        (self.current / lock.NAME).write_bytes(before)
        incoming = (self.incoming / lock.NAME).read_bytes()
        result = self.plan()
        desired = lock.encoded({**original, "skills": {
            **{k: {**v, "installedAt": "old"} for k, v in self.fresh.items()},
            "neighbor": self.neighbor}})
        self.assertEqual(result["desired_lock_sha256"], lock.dig(desired))
        return result, before, incoming, desired

    def test_mixed_reverse_phase_layout_oracle(self):
        report, _, _, _ = self.mixed_upgrade_lock_inputs()
        oracle = {
            (None, ("NEW", "ABSENT", "OLD")): "ROLLBACK_NOT_STARTED",
            ("PREPARED", ("NEW", "ABSENT", "OLD")): "ROLLBACK_NOT_STARTED",
            ("PREPARED", ("ABSENT", "NEW", "OLD")): "DISPLACED_NEW_RETAINED",
            ("OLD_MOVED", ("ABSENT", "NEW", "OLD")): "DISPLACED_NEW_RETAINED",
            ("OLD_MOVED", ("OLD", "NEW", "ABSENT")): "OLD_RESTORED_NEW_RETAINED",
            ("NEW_MOVED", ("OLD", "NEW", "ABSENT")): "OLD_RESTORED_NEW_RETAINED",
            ("VERIFIED", ("OLD", "NEW", "ABSENT")): "OLD_RESTORED_NEW_RETAINED",
        }
        for record in report["records"][:2]:
            old, new = record["old_proof"], record["new_proof"]
            values = {"OLD": (old["version"], old["stage_sha256"]),
                      "NEW": (new["version"], new["stage_sha256"]), "ABSENT": None,
                      "OTHER": ("0.0.0", "f" * 64)}
            accepted = 0
            for phase, labels in itertools.product((None, *pj.PHASES),
                                                    itertools.product(values, repeat=3)):
                snapshots = tuple(values[label] for label in labels)
                if record["kind"] == "UPGRADE_REVIEW":
                    state = m._upgrade_reverse_state(record, phase, snapshots)
                elif phase is None:
                    state = ("ROLLBACK_NOT_STARTED" if m.classify_forward(
                        record, "VERIFIED", snapshots)["state"] == "NEW_PRESENT_OLD_RETAINED"
                             else "AMBIGUOUS")
                else:
                    state = m.classify_reverse(record, "VERIFIED", phase, snapshots)["state"]
                with self.subTest(id=record["id"], phase=phase, labels=labels):
                    self.assertEqual(state, oracle.get((phase, labels), "AMBIGUOUS"))
                accepted += state != "AMBIGUOUS"
            self.assertEqual(accepted, 7)

    def test_mixed_reverse_batch_lock_layout_matrix(self):
        report, before, incoming, desired = self.mixed_upgrade_lock_inputs()
        receipt = lock.change_receipt(desired, before)
        lock_cases = {"PREPARE": ((desired, None, None), None),
                      "PREPARED": ((desired, before, None), receipt),
                      "MOVED": ((None, before, desired), receipt),
                      "APPLIED": ((before, None, desired), receipt)}
        states = ("START", "MIDDLE", "PENDING", "DONE")
        allowed = 0
        for lock_phase, (lock_snapshots, proof) in lock_cases.items():
            for boundaries in itertools.product(states, repeat=3):
                observations = {}
                for record, boundary in zip(report["records"], boundaries):
                    old, new = record["old_proof"], record["new_proof"]
                    a = (old["version"], old["stage_sha256"])
                    b = (new["version"], new["stage_sha256"])
                    phase, snapshots = {"START": (None, (b, None, a)),
                        "MIDDLE": ("PREPARED", (None, b, a)),
                        "PENDING": ("OLD_MOVED", (a, b, None)),
                        "DONE": ("VERIFIED", (a, b, None))}[boundary]
                    observations[record["id"]] = {"forward_phase": "VERIFIED",
                                                   "reverse_phase": phase, "snapshots": snapshots}
                args = (m.canonical(report), report["plan_sha256"], before, incoming,
                        lock_snapshots, proof, observations)
                bad = (lock_phase == "PREPARE" and boundaries != ("START",) * 3 or
                       lock_phase in ("MOVED", "APPLIED") and boundaries != ("DONE",) * 3)
                with self.subTest(lock_phase=lock_phase, boundaries=boundaries):
                    if bad:
                        with self.assertRaises(CatalogError):
                            m.model_mixed_reverse_batch(*args)
                    else:
                        result = m.model_mixed_reverse_batch(*args)
                        self.assertEqual(result["status"], "UPGRADE_REVERSE_BATCH_MODEL_ONLY")
                        self.assertEqual(result["lock_phase"], lock_phase)
                        self.assertEqual(result["supplied_files_complete"], boundaries == ("DONE",) * 3)
                        self.assertFalse(result["apply_authorized"])
                        allowed += 1
        self.assertEqual(allowed, 67)

    def test_same_version_lock_restore_model_from_actual_fixture_plan(self):
        report, before, incoming, desired = self.same_version_lock_inputs()
        result = m.model_same_version_lock_restore(m.canonical(report), before, incoming, desired)
        self.assertEqual(result["status"], "METADATA_LOCK_RESTORE_MODEL_ONLY")
        self.assertEqual(result["selected_count"], 2)
        self.assertEqual(result["lock_change"], "RESTORE_REQUIRED")
        self.assertEqual(result["restore_lock_sha256"], lock.dig(before))
        self.assertNotEqual(lock.dig(before), lock.dig(lock.encoded(lock.parse(before))))
        self.assertEqual(result["unselected_entries"], "PRESERVED_IN_SUPPLIED_BYTES")
        self.assertEqual(result["file_recovery"], "NOT_VERIFIED")
        self.assertEqual(result["decision"], "BLOCKED")
        self.assertFalse(result["apply_authorized"])
        self.assertNotIn("unchanged-fixture", json.dumps(result))
        self.assertEqual((self.current / lock.NAME).read_bytes(), before)
        self.assertEqual((self.incoming / lock.NAME).read_bytes(), incoming)

    def test_same_version_lock_restore_rejects_input_and_current_drift(self):
        report, before, incoming, desired = self.same_version_lock_inputs()
        raw = m.canonical(report)
        for changed in ((before + b" ", incoming, desired),
                        (before, incoming + b" ", desired)):
            with self.assertRaisesRegex(CatalogError, "METADATA_LOCK_INPUT_DIGEST"):
                m.model_same_version_lock_restore(raw, *changed)
        for changed in (desired + b" ", before, lock.encoded(
                {**lock.parse(desired), "extra": {"opaque": "changed"}})):
            with self.assertRaisesRegex(CatalogError, "METADATA_LOCK_CURRENT_CHANGED"):
                m.model_same_version_lock_restore(raw, before, incoming, changed)

    def test_same_version_lock_restore_rejects_forged_digest_and_changed_neighbor(self):
        report, before, incoming, desired = self.same_version_lock_inputs()
        with self.assertRaisesRegex(CatalogError, "METADATA_LOCK_PLAN_DIGEST"):
            m.model_same_version_lock_restore(m.canonical({**report, "selected_count": 1}),
                                              before, incoming, desired)
        altered = lock.parse(desired)
        altered["skills"]["neighbor"] = {"opaque": "changed"}
        changed = lock.encoded(altered)
        forged = {**report, "desired_lock_sha256": lock.dig(changed)}
        forged["plan_sha256"] = m.fingerprint({k: v for k, v in forged.items() if k != "plan_sha256"})
        with self.assertRaisesRegex(CatalogError, "METADATA_LOCK_DESIRED_DIGEST"):
            m.model_same_version_lock_restore(m.canonical(forged), before, incoming, changed)

    def test_same_version_lock_restore_rejects_conflicting_old_row_even_when_rehashed(self):
        report, before, incoming, desired = self.same_version_lock_inputs()
        altered = lock.parse(before)
        altered["skills"]["alpha"]["skillFolderHash"] = "0" * 40
        changed = lock.encoded(altered)
        forged = {**report, "current_lock_sha256": lock.dig(changed)}
        forged["plan_sha256"] = m.fingerprint({k: v for k, v in forged.items() if k != "plan_sha256"})
        with self.assertRaisesRegex(CatalogError, "METADATA_LOCK_OLD_ROW"):
            m.model_same_version_lock_restore(m.canonical(forged), changed, incoming, desired)

    def test_same_version_lock_restore_rejects_mixed_plan(self):
        self.add("alpha")
        self.add("beta", floating=True, same=True)
        report = self.plan()
        before = (self.current / lock.NAME).read_bytes()
        incoming = (self.incoming / lock.NAME).read_bytes()
        desired = lock.encoded({"version": 3, "skills": {
            **{k: {**v, "installedAt": "old"} for k, v in self.fresh.items()},
            "neighbor": self.neighbor}})
        with self.assertRaisesRegex(CatalogError, "METADATA_RECOVERY_KIND"):
            m.model_same_version_lock_restore(m.canonical(report), before, incoming, desired)


    def test_same_version_lock_recovery_complete_layout_matrix(self):
        report, before, incoming, desired = self.same_version_lock_inputs()
        raw = m.canonical(report)
        reverse = lock.change_receipt(desired, before)
        wrong = lock.change_receipt(before, desired)
        other = lock.encoded({"version": 3, "skills": {"unrelated": {}}})
        values = {"DESIRED": desired, "ORIGINAL": before, "ABSENT": None, "OTHER": other}
        receipts = {"ABSENT": None, "MATCH": reverse, "WRONG_DIRECTION": wrong}
        accepted = {
            ("ABSENT", ("DESIRED", "ABSENT", "ABSENT")): "PREPARE",
            ("MATCH", ("DESIRED", "ABSENT", "ABSENT")): "PREPARE",
            ("MATCH", ("DESIRED", "ORIGINAL", "ABSENT")): "PREPARED",
            ("MATCH", ("ABSENT", "ORIGINAL", "DESIRED")): "MOVED",
            ("MATCH", ("ORIGINAL", "ABSENT", "DESIRED")): "APPLIED",
        }
        for kind, receipt in receipts.items():
            for labels in itertools.product(values, repeat=3):
                with self.subTest(receipt=kind, layout=labels):
                    snapshots = tuple(values[x] for x in labels)
                    expected = accepted.get((kind, labels))
                    if expected is None:
                        with self.assertRaisesRegex(CatalogError, "TRANSACTION_LOCK_(LAYOUT|RECEIPT)"):
                            m.model_same_version_lock_recovery(raw, before, incoming, snapshots, receipt)
                    else:
                        result = m.model_same_version_lock_recovery(raw, before, incoming, snapshots, receipt)
                        self.assertEqual(result["lock_phase"], expected)
                        self.assertEqual(result["status"], "METADATA_LOCK_RECOVERY_MODEL_ONLY")
                        self.assertEqual(result["reverse_receipt_sha256"], lock.dig(receipt))
                        self.assertEqual(result["restore_lock_sha256"], lock.dig(before))
                        self.assertEqual(result["forward_journal_preservation"], "REQUIRED_NOT_VERIFIED")
                        self.assertEqual(result["file_recovery"], "NOT_VERIFIED")
                        self.assertFalse(result["apply_authorized"])
                        self.assertNotIn("unchanged-fixture", json.dumps(result))
        self.assertEqual((self.current / lock.NAME).read_bytes(), before)
        self.assertEqual((self.incoming / lock.NAME).read_bytes(), incoming)

    def test_same_version_lock_recovery_refuses_malformed_observations(self):
        report, before, incoming, desired = self.same_version_lock_inputs()
        raw = m.canonical(report)
        for snapshots in (None, (desired, None), (desired, b"", None),
                          (desired, bytearray(before), None),
                          (desired, b"x" * (lock.LIMIT + 1), None)):
            with self.subTest(kind=type(snapshots).__name__):
                with self.assertRaisesRegex(CatalogError, "METADATA_LOCK_LAYOUT_INPUT"):
                    m.model_same_version_lock_recovery(raw, before, incoming, snapshots, None)
        for receipt in ("invalid", b"", b"x" * 1025):
            with self.assertRaisesRegex(CatalogError, "METADATA_LOCK_RECEIPT_INPUT"):
                m.model_same_version_lock_recovery(raw, before, incoming, (desired, None, None), receipt)


    def test_reverse_batch_requires_prepared_lock_and_all_verified_files(self):
        report, before, incoming, desired = self.same_version_lock_inputs()
        raw = m.canonical(report)
        receipt = lock.change_receipt(desired, before)
        lock_cases = {
            "PREPARE": ((desired, None, None), None),
            "PREPARED": ((desired, before, None), receipt),
            "MOVED": ((None, before, desired), receipt),
            "APPLIED": ((before, None, desired), receipt),
        }
        def files(record, state):
            v = record["installed"]["version"]
            old = (v, record["old_proof"]["stage_sha256"])
            new = (v, record["new_proof"]["stage_sha256"])
            phase, snapshots = {
                "START": (None, (new, None, old)),
                "MIDDLE": ("PREPARED", (None, new, old)),
                "PENDING": ("OLD_MOVED", (old, new, None)),
                "DONE": ("VERIFIED", (old, new, None)),
            }[state]
            return {"forward_phase": "VERIFIED", "reverse_phase": phase,
                    "snapshots": snapshots}
        for lock_phase, (snapshots, proof) in lock_cases.items():
            for states in itertools.product(("START", "MIDDLE", "PENDING", "DONE"), repeat=2):
                observations = {r["id"]: files(r, state)
                                for r, state in zip(report["records"], states)}
                with self.subTest(lock_phase=lock_phase, states=states):
                    error = ("METADATA_REVERSE_BATCH_LOCK_NOT_PREPARED"
                             if lock_phase == "PREPARE" and states != ("START", "START")
                             else "METADATA_REVERSE_BATCH_FILES_INCOMPLETE"
                             if lock_phase in ("MOVED", "APPLIED") and states != ("DONE", "DONE")
                             else None)
                    if error:
                        with self.assertRaisesRegex(CatalogError, error):
                            m.model_same_version_reverse_batch(raw, before, incoming,
                                                               snapshots, proof, observations)
                    else:
                        result = m.model_same_version_reverse_batch(raw, before, incoming,
                                                                    snapshots, proof, observations)
                        self.assertEqual(result["status"], "METADATA_REVERSE_BATCH_MODEL_ONLY")
                        self.assertEqual(result["supplied_files_complete"], states == ("DONE", "DONE"))
                        self.assertEqual(result["file_recovery"], "NOT_VERIFIED")
                        self.assertFalse(result["apply_authorized"])
                        self.assertEqual(result["lock_phase"], lock_phase)
        self.assertEqual((self.current / lock.NAME).read_bytes(), before)
        self.assertEqual((self.incoming / lock.NAME).read_bytes(), incoming)

    def test_reverse_batch_refuses_missing_extra_and_ambiguous_observations(self):
        report, before, incoming, desired = self.same_version_lock_inputs()
        raw = m.canonical(report)
        receipt = lock.change_receipt(desired, before)
        observations = {}
        for record in report["records"]:
            v = record["installed"]["version"]
            old = (v, record["old_proof"]["stage_sha256"])
            new = (v, record["new_proof"]["stage_sha256"])
            observations[record["id"]] = {"forward_phase": "VERIFIED", "reverse_phase": None,
                                          "snapshots": (new, None, old)}
        def observe(rows):
            return m.model_same_version_reverse_batch(raw, before, incoming,
                                                       (desired, before, None), receipt, rows)
        for rows in ({}, {**observations, "unrelated": {}},
                     {"alpha": observations["alpha"]}):
            with self.assertRaisesRegex(CatalogError, "METADATA_REVERSE_BATCH_SELECTION"):
                observe(rows)
        alpha = observations["alpha"]
        for changed, error in (
                ({**alpha, "forward_phase": "OLD_MOVED"}, "METADATA_REVERSE_BATCH_OBSERVATION"),
                ({**alpha, "snapshots": (None, None, None)}, "METADATA_REVERSE_BATCH_FILE_LAYOUT"),
                ({**alpha, "reverse_phase": "VERIFIED"}, "METADATA_REVERSE_BATCH_FILE_LAYOUT")):
            with self.assertRaisesRegex(CatalogError, error):
                observe({**observations, "alpha": changed})

    def cli_args(self):
        args = ["update", "--scope", "codex-user", "--agents-root", str(self.current),
                "--gh", str(self.root / "fixture-gh"),
                "--stage-agents-root", str(self.incoming), "--stage-raw", str(self.raw)]
        for name, (anchor, raw) in sorted(self.history.items()):
            args.extend(["--skill", name, "--history", name, anchor, str(raw)])
        return args

    def cli_run(self, args):
        stdout, stderr = io.StringIO(), io.StringIO()
        with mock.patch.object(cli, "gh_transport", return_value=self.get), \
                mock.patch.object(m, "resolve", side_effect=self.resolve), \
                mock.patch.object(gh_stage, "observe_historical_pin", side_effect=self.historical), \
                mock.patch.object(gh_stage, "observe_floating_main", side_effect=self.historical), \
                contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            code = cli.main(args)
        return code, stdout.getvalue(), stderr.getvalue()

    def test_cli_mixed_pinned_floating_historical_plan(self):
        self.add("alpha")
        self.add("beta", floating=True, same=True)
        before = (self.current / lock.NAME).read_bytes()
        code, stdout, stderr = self.cli_run(self.cli_args())
        self.assertEqual((code, stderr), (0, ""))
        result = json.loads(stdout)
        self.assertEqual(result["status"], "HISTORICAL_MIGRATION_PLAN_ONLY")
        self.assertEqual(result["publication"], "IMMUTABLE_RELEASE_REOBSERVED")
        self.assertEqual(result["release"]["tag"], "v0.1.1")
        self.assertEqual(result["stage_isolation"], "NOT_VERIFIED")
        self.assertEqual(result["release_asset_attestation"], "NOT_VERIFIED")
        self.assertFalse(result["apply_authorized"])
        self.assertEqual([r["kind"] for r in result["records"]],
                         ["UPGRADE_REVIEW", "SAME_VERSION_METADATA_REVIEW"])
        self.assertEqual([r["replacement_file_paths"] for r in result["records"]],
                         [["SKILL.md", "VERSION", "fixture.txt"]] * 2)
        self.assertEqual(result["plan_sha256"], m.fingerprint(
            {k: v for k, v in result.items() if k != "plan_sha256"}))
        self.assertNotIn(str(self.root), stdout)
        self.assertNotIn("unchanged-fixture", stdout)
        self.assertEqual((self.current / lock.NAME).read_bytes(), before)
        with self.assertRaisesRegex(CatalogError, "BATCH_INPUT"):
            profile_batch_apply.manifest(result)

    def test_cli_historical_unknown_lock_blocks_before_stage(self):
        self.add("alpha")
        self.old["alpha"]["pinnedRef"] = "unknown-fixture"
        self.write_locks()
        with mock.patch.object(m, "verify") as verify:
            code, stdout, stderr = self.cli_run(self.cli_args())
            verify.assert_not_called()
        self.assertEqual((code, stdout), (2, ""))
        self.assertEqual(stderr, "BLOCKED: MIGRATION_METADATA_BLOCKED\n")

    def test_cli_historical_apply_refused_before_transport(self):
        self.add("alpha")
        with mock.patch.object(cli, "gh_transport") as transport, contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(cli.main(self.cli_args() + ["--apply"]), 2)
            transport.assert_not_called()

    def test_cli_historical_selection_and_mode_errors_before_transport(self):
        self.add("alpha")
        args = self.cli_args()
        common = args[:args.index("--skill")]
        cases = [
            common + ["--all", "--history", "alpha", "0.0.88", str(self.raw)],
            args + ["--skill", "beta"],
            args + ["--history", "alpha", "0.0.88", str(self.raw)],
            args + ["--baseline-version", "0.1.0", "--baseline-raw", str(self.raw),
                    "--baseline-agents-root", str(self.incoming)],
            ["install"] + args[1:],
        ]
        for argv in cases:
            with self.subTest(argv=argv[0]), mock.patch.object(cli, "gh_transport") as transport, \
                    contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(cli.main(argv), 2)
                transport.assert_not_called()

    def test_cli_historical_relative_raw_refused_before_transport(self):
        self.add("alpha")
        args = self.cli_args()
        args[-1] = "relative-raw"
        with mock.patch.object(cli, "gh_transport") as transport, contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(cli.main(args), 2)
            transport.assert_not_called()

    def test_published_historical_rejects_mutable_before_resolve(self):
        self.add("alpha")
        self.release["immutable"] = False
        resolver = mock.Mock()
        with self.assertRaisesRegex(CatalogError, "CLI_RELEASE_METADATA"):
            self.plan(resolve=resolver, require_published=True)
        resolver.assert_not_called()

    def test_published_historical_latest_change_blocks(self):
        self.add("alpha")
        original = self.get
        calls = 0

        def changed(path):
            nonlocal calls
            result = original(path)
            if path == "releases/latest":
                calls += 1
                if calls == 2:
                    result["id"] = 8
            return result

        with mock.patch.object(self, "get", side_effect=changed):
            with self.assertRaisesRegex(CatalogError, "MIGRATION_RELEASE_CHANGED"):
                self.plan(require_published=True, catalog_version=None)

    def test_published_historical_late_bytes_change_blocks(self):
        self.add("alpha")
        original = self.get
        calls = 0

        def changed(path):
            nonlocal calls
            result = original(path)
            if path == "releases/tags/v0.1.1":
                calls += 1
                if calls == 2:
                    (self.incoming / "skills" / "alpha" / "fixture.txt").write_bytes(b"changed")
            return result

        with mock.patch.object(self, "get", side_effect=changed):
            with self.assertRaisesRegex(CatalogError, "MIGRATION_BYTES_CHANGED"):
                self.plan(require_published=True)

    def test_unpublished_exact_history_keeps_original_contract(self):
        self.add("alpha")
        result = self.plan()
        self.assertIsNone(result["release"])
        self.assertEqual(result["publication"], "NOT_VERIFIED")
        self.assertFalse(result["apply_authorized"])

    def test_absent_current_lock_blocks(self):
        self.add("alpha")
        (self.current / lock.NAME).unlink()
        with self.assertRaisesRegex(CatalogError, "MIGRATION_LOCK_REQUIRED"):
            self.plan()

    def test_unselected_incoming_entry_blocks(self):
        self.add("alpha")
        self.fresh["neighbor"] = self.neighbor
        self.write_locks()
        with self.assertRaisesRegex(CatalogError, "MIGRATION_LOCK_SELECTION"):
            self.plan()

    def test_old_lock_conflict_blocks(self):
        self.add("alpha")
        self.old["alpha"]["skillFolderHash"] = "0" * 40
        self.write_locks()
        with self.assertRaisesRegex(CatalogError, "MIGRATION_METADATA_BLOCKED"):
            self.plan()

    def test_incoming_lock_conflict_blocks(self):
        self.add("alpha")
        self.fresh["alpha"]["skillFolderHash"] = "0" * 40
        self.write_locks()
        with self.assertRaisesRegex(CatalogError, "LOCK_PIN"):
            self.plan()

    def test_target_changed_blocks(self):
        self.add("alpha")
        first = self.resolve(None, skills=["alpha"], operation="update")
        second = {**first, "catalog_commit": "e" * 40}
        with self.assertRaisesRegex(CatalogError, "MIGRATION_TARGET_CHANGED"):
            self.plan(resolve=mock.Mock(side_effect=[first, second]))

    def test_persistent_extra_installed_file_not_read(self):
        self.add("alpha")
        original = self.resolve
        calls = 0

        def changed(*args, **kwargs):
            nonlocal calls
            calls += 1
            if calls == 2:
                (self.current / "skills" / "alpha" / "private.txt").write_bytes(b"fixture")
            return original(*args, **kwargs)

        with self.assertRaisesRegex(CatalogError, "MIGRATION_INVENTORY_CHANGED"):
            self.plan(resolve=changed)

    def test_persistent_incoming_change_blocks(self):
        self.add("alpha")
        original = self.resolve
        calls = 0

        def changed(*args, **kwargs):
            nonlocal calls
            calls += 1
            if calls == 2:
                (self.incoming / "skills" / "alpha" / "fixture.txt").write_bytes(b"changed")
            return original(*args, **kwargs)

        with self.assertRaisesRegex(CatalogError, "MIGRATION_BYTES_CHANGED"):
            self.plan(resolve=changed)

    def test_downgrade_blocks_before_stage(self):
        self.add("alpha")
        self.target_rows[0].update(version="0.0.0", ref="refs/tags/alpha/v0.0.0")
        with mock.patch.object(m, "verify") as verify:
            with self.assertRaisesRegex(CatalogError, "MIGRATION_METADATA_BLOCKED"):
                self.plan()
            verify.assert_not_called()

    def test_lock_changed_after_proof_blocks(self):
        self.add("alpha")
        original = self.resolve
        calls = 0

        def changed(*args, **kwargs):
            nonlocal calls
            calls += 1
            if calls == 2:
                self.old["alpha"]["updatedAt"] = "changed"
                self.write_locks()
            return original(*args, **kwargs)

        with self.assertRaisesRegex(CatalogError, "MIGRATION_LOCK_CHANGED"):
            self.plan(resolve=changed)

    def test_overlapping_roots_block_before_api(self):
        self.add("alpha")
        self.history["alpha"] = ("0.0.88", self.raw)
        with mock.patch.object(self, "get") as get:
            with self.assertRaisesRegex(CatalogError, "PROFILE_OVERLAPPING_ROOTS"):
                self.plan()
            get.assert_not_called()

    def test_anchor_changed_blocks(self):
        self.add("alpha")
        old_get = self.get

        def changed(path):
            result = old_get(path)
            if path == "git/ref/tags/v0.0.88":
                result["object"]["sha"] = "f" * 40
            return result

        # Use a valid replacement annotated tag to exercise explicit ref binding.
        def new_get(path):
            if path == "git/tags/" + "f" * 40:
                return {"sha": "f" * 40, "tag": "v0.0.88", "message": "fixture",
                        "object": {"type": "commit", "sha": self.refs["refs/tags/v0.0.88"][1]}}
            return changed(path)

        with mock.patch.object(self, "get", side_effect=new_get):
            with self.assertRaisesRegex(CatalogError, "MIGRATION_ANCHOR_CHANGED"):
                self.plan()

    @unittest.skipIf(os.name == "nt", "POSIX ordinary mode fixture")
    def test_same_version_different_raw_modes_blocks(self):
        self.add("alpha", same=True)
        for folder in (self.raw / "alpha", self.incoming / "skills" / "alpha"):
            (folder / "fixture.txt").chmod(0o600)
        # Git tree still matches because both raw files are ordinary non-executable.
        self.assertEqual(snapshot_raw(self.raw / "alpha", Budget())[1],
                         self.target_rows[0]["tree"])
        with self.assertRaisesRegex(CatalogError, "MIGRATION_SAME_VERSION_RAW"):
            self.plan()

    def test_same_version_different_tree_blocks(self):
        self.add("alpha", same=True)
        folder = self.raw / "alpha"
        (folder / "fixture.txt").write_bytes(b"changed")
        (self.incoming / "skills" / "alpha" / "fixture.txt").write_bytes(b"changed")
        tree = snapshot_raw(folder, Budget())[1]
        old_tree = self.target_rows[0]["tree"]
        self.target_rows[0]["tree"] = tree
        self.fresh["alpha"]["skillFolderHash"] = tree
        p = self.incoming / "skills" / "alpha" / "SKILL.md"
        p.write_bytes(p.read_bytes().replace(old_tree.encode(), tree.encode()))
        self.write_locks()
        with self.assertRaisesRegex(CatalogError, "UPDATE_HISTORY_SAME_VERSION_TREE_CONFLICT"):
            self.plan()


    def metadata_journal_fixture(self):
        report, before, incoming, _ = self.same_version_lock_inputs()
        roots = {d: self.root / ("journal-" + d.lower())
                 for d in ("FORWARD", "REVERSE", "CANCEL")}
        for p in roots.values():
            p.mkdir()
        record = next(r for r in report["records"] if r["id"] == "alpha")
        return report, before, incoming, roots, record

    def write_metadata_phase(self, root, report, record, journal_direction, index, **changes):
        # Independent literal schema; do not generate expected test bytes from
        # the implementation's _expected helper.
        raw = m.canonical({"schema_version": 1, "kind": "SAME_VERSION_METADATA_JOURNAL",
                           "repository": REPO, "repository_id": REPO_ID,
                           "plan_sha256": report["plan_sha256"], "id": record["id"],
                           "direction": journal_direction, "version": record["installed"]["version"],
                           "old_sha256": record["old_proof"]["stage_sha256"],
                           "new_sha256": record["new_proof"]["stage_sha256"],
                           "phase": pj.PHASES[index], **changes})
        (root / pj.FILES[index]).write_bytes(raw)
        return raw

    def test_metadata_journal_forward_and_reverse_observation(self):
        report, before, incoming, roots, record = self.metadata_journal_fixture()
        for i in range(4):
            self.write_metadata_phase(roots["FORWARD"], report, record, "FORWARD", i)
        for i in range(2):
            self.write_metadata_phase(roots["REVERSE"], report, record, "REVERSE", i)
        saved = {p: p.read_bytes() for root in roots.values() for p in root.iterdir()}
        result = mj.observe(roots["FORWARD"], m.canonical(report), report["plan_sha256"],
                            "alpha", before, incoming, reverse_root=roots["REVERSE"])
        self.assertEqual(result["forward_phase"], "VERIFIED")
        self.assertEqual(result["reverse_phase"], "OLD_MOVED")
        self.assertEqual(result["record_counts"], {"FORWARD": 4, "REVERSE": 2})
        self.assertFalse(result["apply_authorized"])
        self.assertFalse(result["snapshot_atomic"])
        self.assertEqual(result["journal_authenticity"], "NOT_VERIFIED")
        self.assertEqual(result["file_recovery"], "NOT_VERIFIED")
        self.assertEqual({p: p.read_bytes() for root in roots.values()
                          for p in root.iterdir()}, saved)
        with self.assertRaises(CatalogError):
            pj.scan(roots["FORWARD"])

    def test_metadata_journal_cancel_prefix_and_wrong_boundary(self):
        report, before, incoming, roots, record = self.metadata_journal_fixture()
        f, c = roots["FORWARD"], roots["CANCEL"]
        self.write_metadata_phase(f, report, record, "FORWARD", 0)
        for i in (0, 3):
            self.write_metadata_phase(c, report, record, "CANCEL", i)
        args = (f, m.canonical(report), report["plan_sha256"], "alpha", before, incoming)
        self.assertEqual(mj.observe(*args, cancel_root=c)["cancel_phase"], "VERIFIED")
        with self.assertRaisesRegex(CatalogError, "METADATA_JOURNAL_REVERSE_BOUNDARY"):
            mj.observe(*args, reverse_root=roots["REVERSE"])
        with self.assertRaisesRegex(CatalogError, "METADATA_JOURNAL_DIRECTION"):
            mj.observe(*args, cancel_root=c, reverse_root=roots["REVERSE"])
        for i in (1, 2):
            self.write_metadata_phase(f, report, record, "FORWARD", i)
        with self.assertRaisesRegex(CatalogError, "METADATA_JOURNAL_CANCEL_BOUNDARY"):
            mj.observe(*args, cancel_root=c)

    def test_metadata_journal_rejects_wrong_record_and_noncanonical(self):
        report, before, incoming, roots, record = self.metadata_journal_fixture()
        f = roots["FORWARD"]
        args = (f, m.canonical(report), report["plan_sha256"], "alpha", before, incoming)
        for changes in ({"schema_version": True}, {"extra": "unknown"}, {"id": "beta"},
                        {"direction": "REVERSE"}, {"direction": "UNKNOWN"},
                        {"plan_sha256": "f" * 64}, {"old_sha256": "f" * 64},
                        {"version": "0.0.7"}, {"phase": "VERIFIED"}):
            with self.subTest(changes=changes):
                self.write_metadata_phase(f, report, record, "FORWARD", 0, **changes)
                with self.assertRaises(CatalogError):
                    mj.observe(*args)
        raw = self.write_metadata_phase(f, report, record, "FORWARD", 0)
        (f / pj.FILES[0]).write_bytes(raw + b" ")
        with self.assertRaises(CatalogError):
            mj.observe(*args)

    def test_metadata_journal_rejects_empty_gap_unknown_and_overlap(self):
        report, before, incoming, roots, record = self.metadata_journal_fixture()
        f = roots["FORWARD"]
        args = (f, m.canonical(report), report["plan_sha256"], "alpha", before, incoming)
        with self.assertRaisesRegex(CatalogError, "METADATA_JOURNAL_FORWARD_REQUIRED"):
            mj.observe(*args)
        self.write_metadata_phase(f, report, record, "FORWARD", 0)
        self.write_metadata_phase(f, report, record, "FORWARD", 2)
        with self.assertRaisesRegex(CatalogError, "JOURNAL_PHASE_GAP"):
            mj.observe(*args)
        (f / pj.FILES[2]).unlink()
        (f / "unknown.json").write_bytes(b"fixture")
        with self.assertRaisesRegex(CatalogError, "JOURNAL_UNKNOWN_ENTRY"):
            mj.observe(*args)
        (f / "unknown.json").unlink()
        with self.assertRaisesRegex(CatalogError, "PROFILE_OVERLAPPING_ROOTS"):
            mj.observe(*args, reverse_root=f)

    def test_metadata_journal_rejects_plan_and_selection_mismatch(self):
        report, before, incoming, roots, record = self.metadata_journal_fixture()
        f = roots["FORWARD"]
        self.write_metadata_phase(f, report, record, "FORWARD", 0)
        raw = m.canonical(report)
        for supplied, name in (("f" * 64, "alpha"), (report["plan_sha256"], "unknown")):
            with self.subTest(name=name), self.assertRaises(CatalogError):
                mj.observe(f, raw, supplied, name, before, incoming)
        with self.assertRaises(CatalogError):
            mj.observe(f, raw + b" ", report["plan_sha256"], "alpha", before, incoming)
        with self.assertRaises(CatalogError):
            mj.observe(f, raw, report["plan_sha256"], "alpha", before + b" ", incoming)

    def test_metadata_journal_rejects_second_observation_drift(self):
        report, before, incoming, roots, record = self.metadata_journal_fixture()
        f = roots["FORWARD"]
        self.write_metadata_phase(f, report, record, "FORWARD", 0)
        original = mj._history
        calls = 0

        def changed(root, expected):
            nonlocal calls
            calls += 1
            if calls == 2:
                self.write_metadata_phase(f, report, record, "FORWARD", 1)
            return original(root, expected)

        with mock.patch.object(mj, "_history", side_effect=changed):
            with self.assertRaisesRegex(CatalogError, "METADATA_JOURNAL_CHANGED"):
                mj.observe(f, m.canonical(report), report["plan_sha256"],
                           "alpha", before, incoming)


    def test_metadata_journal_rejects_case_alias_and_nonregular_entry(self):
        report, before, incoming, roots, record = self.metadata_journal_fixture()
        f = roots["FORWARD"]
        args = (f, m.canonical(report), report["plan_sha256"], "alpha", before, incoming)
        raw = self.write_metadata_phase(f, report, record, "FORWARD", 0)
        (f / pj.FILES[0]).unlink()
        alias = f / pj.FILES[0].upper()
        alias.write_bytes(raw)
        with self.assertRaisesRegex(CatalogError, "JOURNAL_UNKNOWN_ENTRY"):
            mj.observe(*args)
        alias.unlink()
        (f / pj.FILES[0]).mkdir()
        with self.assertRaisesRegex(CatalogError, "JOURNAL_ENTRY"):
            mj.observe(*args)

    def test_metadata_journal_rejects_hardlinked_record(self):
        report, before, incoming, roots, record = self.metadata_journal_fixture()
        f = roots["FORWARD"]
        self.write_metadata_phase(f, report, record, "FORWARD", 0)
        alias = self.root / "hardlink-fixture"
        try:
            os.link(f / pj.FILES[0], alias)
        except (OSError, NotImplementedError):
            self.skipTest("hardlinks unavailable on fixture filesystem")
        with self.assertRaisesRegex(CatalogError, "JOURNAL_ENTRY"):
            mj.observe(f, m.canonical(report), report["plan_sha256"], "alpha", before, incoming)

    def test_metadata_journal_rejects_changed_identity_with_equal_records(self):
        report, before, incoming, roots, record = self.metadata_journal_fixture()
        f = roots["FORWARD"]
        self.write_metadata_phase(f, report, record, "FORWARD", 0)
        original = mj._history
        calls = 0

        def changed(root, expected):
            nonlocal calls
            calls += 1
            rows, root_identity, file_ids = original(root, expected)
            if calls == 2:
                # The bytes/phase are unchanged but the supplied identity differs.
                file_ids = ((file_ids[0][0], ("changed-fixture",)),)
            return rows, root_identity, file_ids

        with mock.patch.object(mj, "_history", side_effect=changed):
            with self.assertRaisesRegex(CatalogError, "METADATA_JOURNAL_CHANGED"):
                mj.observe(f, m.canonical(report), report["plan_sha256"],
                           "alpha", before, incoming)


    def test_metadata_journal_rejects_symlink_record(self):
        report, before, incoming, roots, record = self.metadata_journal_fixture()
        f = roots["FORWARD"]
        raw = self.write_metadata_phase(f, report, record, "FORWARD", 0)
        target = self.root / "symlink-target-fixture"
        p = f / pj.FILES[0]
        p.rename(target)
        try:
            p.symlink_to(target)
        except (OSError, NotImplementedError):
            self.skipTest("symlinks unavailable on fixture filesystem")
        with self.assertRaisesRegex(CatalogError, "PROFILE_LINK_OR_IDENTITY"):
            mj.observe(f, m.canonical(report), report["plan_sha256"],
                       "alpha", before, incoming)
        self.assertEqual(target.read_bytes(), raw)

    def test_metadata_journal_rejects_actual_same_byte_rewrite(self):
        report, before, incoming, roots, record = self.metadata_journal_fixture()
        f = roots["FORWARD"]
        raw = self.write_metadata_phase(f, report, record, "FORWARD", 0)
        p = f / pj.FILES[0]
        original = mj._history
        calls = 0

        def changed(root, expected):
            nonlocal calls
            calls += 1
            if calls == 2:
                p.write_bytes(raw)
                info = p.stat()
                os.utime(p, ns=(info.st_atime_ns, info.st_mtime_ns + 2_000_000_000))
            return original(root, expected)

        with mock.patch.object(mj, "_history", side_effect=changed):
            with self.assertRaisesRegex(CatalogError, "METADATA_JOURNAL_CHANGED"):
                mj.observe(f, m.canonical(report), report["plan_sha256"],
                           "alpha", before, incoming)
        self.assertEqual(p.read_bytes(), raw)


    def complete_reverse_journal_fixture(self):
        report, before, incoming, _ = self.same_version_lock_inputs()
        root = self.root / "batch-journals"
        root.mkdir()
        for record in report["records"]:
            parent = root / record["id"]
            parent.mkdir()
            for direction in ("FORWARD", "REVERSE", "CANCEL"):
                (parent / direction.lower()).mkdir()
            for i in range(4):
                self.write_metadata_phase(parent / "forward", report, record, "FORWARD", i)
        return root, report, before, incoming

    def observe_reverse_journals(self, fixture):
        root, report, before, incoming = fixture
        return mj.observe_reverse_batch(root, m.canonical(report), report["plan_sha256"],
                                        before, incoming)

    def test_complete_reverse_journals_require_all_selected_skills_and_explicit_empty_cancel(self):
        fixture = self.complete_reverse_journal_fixture()
        root, report, _, _ = fixture
        record = next(row for row in report["records"] if row["id"] == "alpha")
        for i in range(2):
            self.write_metadata_phase(root / "alpha" / "reverse", report, record, "REVERSE", i)
        saved = {p: p.read_bytes() for p in root.rglob("*.json")}
        result = self.observe_reverse_journals(fixture)
        self.assertEqual(result["status"], "METADATA_REVERSE_BATCH_JOURNALS_OBSERVED")
        self.assertEqual(result["selected_count"], 2)
        self.assertEqual([row["reverse_phase"] for row in result["journals"]], ["OLD_MOVED", None])
        self.assertTrue(all(row["record_counts"]["CANCEL"] == 0 for row in result["journals"]))
        self.assertFalse(result["apply_authorized"])
        self.assertEqual(result["file_recovery"], "NOT_VERIFIED")
        self.assertEqual(saved, {p: p.read_bytes() for p in root.rglob("*.json")})

    def test_complete_reverse_journals_missing_root_blocks_before_any_reads(self):
        fixture = self.complete_reverse_journal_fixture()
        root = fixture[0]
        (root / "beta" / "cancel").rmdir()
        with mock.patch.object(mj, "_history", wraps=mj._history) as read:
            with self.assertRaisesRegex(CatalogError, "METADATA_BATCH_JOURNAL_ENTRIES"):
                self.observe_reverse_journals(fixture)
            read.assert_not_called()

    def test_complete_reverse_journals_unselected_and_case_alias_block(self):
        fixture = self.complete_reverse_journal_fixture()
        root = fixture[0]
        (root / "extra").mkdir()
        with self.assertRaisesRegex(CatalogError, "METADATA_BATCH_JOURNAL_ENTRIES"):
            self.observe_reverse_journals(fixture)
        (root / "extra").rmdir()
        (root / "beta").rename(root / "temporary")
        (root / "temporary").rename(root / "BETA")
        with self.assertRaisesRegex(CatalogError, "METADATA_BATCH_JOURNAL_ENTRIES"):
            self.observe_reverse_journals(fixture)

    def test_complete_reverse_journals_unfinished_forward_or_cancel_blocks(self):
        fixture = self.complete_reverse_journal_fixture()
        root, report, _, _ = fixture
        record = next(row for row in report["records"] if row["id"] == "beta")
        (root / "beta" / "forward" / pj.FILES[3]).unlink()
        with self.assertRaisesRegex(CatalogError, "METADATA_BATCH_JOURNAL_FORWARD"):
            self.observe_reverse_journals(fixture)
        self.write_metadata_phase(root / "beta" / "forward", report, record, "FORWARD", 3)
        self.write_metadata_phase(root / "beta" / "cancel", report, record, "CANCEL", 0)
        with self.assertRaisesRegex(CatalogError, "METADATA_BATCH_JOURNAL_CANCEL"):
            self.observe_reverse_journals(fixture)

    def test_complete_reverse_journals_cross_skill_substitution_blocks(self):
        fixture = self.complete_reverse_journal_fixture()
        root = fixture[0]
        (root / "beta" / "forward" / pj.FILES[0]).write_bytes(
            (root / "alpha" / "forward" / pj.FILES[0]).read_bytes())
        with self.assertRaisesRegex(CatalogError, "METADATA_JOURNAL_RECORD"):
            self.observe_reverse_journals(fixture)

    def test_complete_reverse_journals_observed_reverse_change_blocks(self):
        fixture = self.complete_reverse_journal_fixture()
        root, report, _, _ = fixture
        record = next(row for row in report["records"] if row["id"] == "beta")
        original = mj._reverse_batch_snapshot
        calls = 0

        def changed(*args):
            nonlocal calls
            calls += 1
            if calls == 2:
                self.write_metadata_phase(root / "beta" / "reverse", report, record, "REVERSE", 0)
            return original(*args)

        with mock.patch.object(mj, "_reverse_batch_snapshot", side_effect=changed):
            with self.assertRaisesRegex(CatalogError, "METADATA_BATCH_JOURNAL_CHANGED"):
                self.observe_reverse_journals(fixture)

    def test_complete_reverse_journals_reject_linked_directory_before_reads(self):
        fixture = self.complete_reverse_journal_fixture()
        root = fixture[0]
        leaf = root / "beta" / "reverse"
        leaf.rmdir()
        try:
            leaf.symlink_to(root / "alpha" / "reverse", target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("directory symlinks unavailable on fixture filesystem")
        with mock.patch.object(mj, "_history", wraps=mj._history) as read:
            with self.assertRaisesRegex(CatalogError, "PROFILE_LINK_OR_IDENTITY"):
                self.observe_reverse_journals(fixture)
            read.assert_not_called()


    def complete_reverse_lock_fixture(self):
        report, before, incoming, desired = self.same_version_lock_inputs()
        forward = tuple(self.root / ("forward-lock-" + role) for role in ("stage", "backup", "journal"))
        reverse = tuple(self.root / ("reverse-lock-" + role) for role in ("stage", "backup", "journal"))
        for path in forward + reverse:
            path.mkdir()
        (self.current / lock.NAME).write_bytes(desired)
        (forward[1] / lock.NAME).write_bytes(before)
        (forward[2] / "lock-change.json").write_bytes(lock.change_receipt(before, desired))
        return report, before, incoming, desired, forward, reverse

    def observe_reverse_lock(self, fixture):
        report, before, incoming, _, forward, reverse = fixture
        return ml.observe_reverse_lock(self.current, forward, reverse, m.canonical(report),
                                       report["plan_sha256"], before, incoming)

    def test_reverse_lock_observer_actual_phase_transitions(self):
        fixture = self.complete_reverse_lock_fixture()
        _, before, _, desired, forward, reverse = fixture
        first = self.observe_reverse_lock(fixture)
        self.assertEqual(first["lock_phase"], "PREPARE")
        self.assertEqual(first["forward_lock_evidence"], "OBSERVED_CONSISTENT")
        self.assertFalse(first["apply_authorized"])
        self.assertEqual(first["file_recovery"], "NOT_VERIFIED")
        (reverse[2] / "lock-change.json").write_bytes(lock.change_receipt(desired, before))
        (reverse[0] / lock.NAME).write_bytes(before)
        self.assertEqual(self.observe_reverse_lock(fixture)["lock_phase"], "PREPARED")
        (self.current / lock.NAME).rename(reverse[1] / lock.NAME)
        self.assertEqual(self.observe_reverse_lock(fixture)["lock_phase"], "MOVED")
        (reverse[0] / lock.NAME).rename(self.current / lock.NAME)
        result = self.observe_reverse_lock(fixture)
        self.assertEqual(result["lock_phase"], "APPLIED")
        self.assertEqual(result["observed_lock_sha256"], [lock.dig(before), None, lock.dig(desired)])
        self.assertEqual((forward[1] / lock.NAME).read_bytes(), before)
        self.assertEqual((self.current / lock.NAME).read_bytes(), before)

    def test_reverse_lock_observer_refuses_missing_or_wrong_forward_evidence(self):
        fixture = self.complete_reverse_lock_fixture()
        _, before, _, desired, forward, _ = fixture
        receipt = forward[2] / "lock-change.json"
        receipt.unlink()
        with self.assertRaisesRegex(CatalogError, "METADATA_LOCK_FORWARD_EVIDENCE"):
            self.observe_reverse_lock(fixture)
        receipt.write_bytes(lock.change_receipt(desired, before))
        with self.assertRaisesRegex(CatalogError, "METADATA_LOCK_FORWARD_EVIDENCE"):
            self.observe_reverse_lock(fixture)
        receipt.write_bytes(lock.change_receipt(before, desired))
        (forward[1] / lock.NAME).write_bytes(desired)
        with self.assertRaisesRegex(CatalogError, "METADATA_LOCK_FORWARD_EVIDENCE"):
            self.observe_reverse_lock(fixture)

    def test_reverse_lock_observer_unexpected_dedicated_entry_blocks_before_content(self):
        fixture = self.complete_reverse_lock_fixture()
        (fixture[-1][2] / "unknown").write_bytes(b"fixture")
        with mock.patch.object(ml, "read_file", wraps=ml.read_file) as read:
            with self.assertRaisesRegex(CatalogError, "METADATA_LOCK_DIRECTORY_ENTRIES"):
                self.observe_reverse_lock(fixture)
            read.assert_not_called()

    def test_reverse_lock_observer_overlapping_roots_block(self):
        fixture = self.complete_reverse_lock_fixture()
        report, before, incoming, desired, forward, reverse = fixture
        with self.assertRaisesRegex(CatalogError, "PROFILE_OVERLAPPING_ROOTS"):
            self.observe_reverse_lock((report, before, incoming, desired, forward, (forward[0], *reverse[1:])))

    def test_reverse_lock_observer_same_byte_receipt_drift_blocks(self):
        fixture = self.complete_reverse_lock_fixture()
        path = fixture[-2][2] / "lock-change.json"
        real = ml._reverse_lock_snapshot
        calls = 0

        def changed(*args):
            nonlocal calls
            calls += 1
            if calls == 2:
                path.write_bytes(path.read_bytes())
                info = path.stat()
                os.utime(path, ns=(info.st_atime_ns, info.st_mtime_ns + 2_000_000_000))
            return real(*args)

        with mock.patch.object(ml, "_reverse_lock_snapshot", side_effect=changed):
            with self.assertRaisesRegex(CatalogError, "METADATA_LOCK_CHANGED"):
                self.observe_reverse_lock(fixture)

    def test_reverse_lock_observer_refuses_wrong_direction_receipt(self):
        fixture = self.complete_reverse_lock_fixture()
        _, before, _, desired, _, reverse = fixture
        (reverse[2] / "lock-change.json").write_bytes(lock.change_receipt(before, desired))
        with self.assertRaisesRegex(CatalogError, "TRANSACTION_LOCK_RECEIPT"):
            self.observe_reverse_lock(fixture)

    def test_reverse_lock_observer_refuses_hardlinked_lock(self):
        fixture = self.complete_reverse_lock_fixture()
        path = self.current / lock.NAME
        try:
            os.link(path, self.root / "lock-alias-fixture")
        except (OSError, NotImplementedError):
            self.skipTest("hardlinks unavailable on fixture filesystem")
        with self.assertRaisesRegex(CatalogError, "METADATA_LOCK_ENTRY"):
            self.observe_reverse_lock(fixture)


    def test_reverse_lock_observer_refuses_case_alias_and_oversized_receipt(self):
        fixture = self.complete_reverse_lock_fixture()
        path = self.current / lock.NAME
        raw = path.read_bytes()
        temporary = self.current / "rename-fixture"
        path.rename(temporary)
        alias = self.current / lock.NAME.upper()
        temporary.rename(alias)
        with self.assertRaisesRegex(CatalogError, "LOCK_FILE_ALIAS"):
            self.observe_reverse_lock(fixture)
        alias.rename(temporary)
        temporary.rename(path)
        self.assertEqual(path.read_bytes(), raw)
        (fixture[-1][2] / "lock-change.json").write_bytes(b"x" * 1025)
        with self.assertRaisesRegex(CatalogError, "METADATA_LOCK_ENTRY"):
            self.observe_reverse_lock(fixture)

    def test_reverse_lock_observer_exact_noop_requires_empty_transaction_roots(self):
        fixture = self.complete_reverse_lock_fixture()
        _, before, _, _, forward, reverse = fixture
        (self.current / lock.NAME).write_bytes(before)
        (forward[1] / lock.NAME).unlink()
        (forward[2] / "lock-change.json").unlink()
        state, receipt, _, _, _ = ml._reverse_lock_snapshot(
            self.current, forward, reverse, before, before, Budget())
        self.assertEqual(lock.classify_change(before, before, state, receipt), "NOOP")
        (reverse[2] / "lock-change.json").write_bytes(lock.change_receipt(before, before))
        state, receipt, _, _, _ = ml._reverse_lock_snapshot(
            self.current, forward, reverse, before, before, Budget())
        with self.assertRaisesRegex(CatalogError, "TRANSACTION_NOOP_LAYOUT"):
            lock.classify_change(before, before, state, receipt)

    def test_reverse_lock_observer_refuses_symlinked_lock(self):
        fixture = self.complete_reverse_lock_fixture()
        path = self.current / lock.NAME
        target = self.root / "lock-target"
        path.rename(target)
        try:
            path.symlink_to(target)
        except (OSError, NotImplementedError):
            self.skipTest("symlinks unavailable on fixture filesystem")
        with self.assertRaisesRegex(CatalogError, "PROFILE_LINK_OR_IDENTITY"):
            self.observe_reverse_lock(fixture)


    def test_complete_reverse_journals_same_bytes_changed_within_pass(self):
        fixture = self.complete_reverse_journal_fixture()
        root = fixture[0]
        path = root / "alpha" / "forward" / pj.FILES[0]
        original = mj._history

        def changed(directory, *args, **kwargs):
            if directory == root / "beta" / "cancel":
                path.write_bytes(path.read_bytes())
                info = path.stat()
                os.utime(path, ns=(info.st_atime_ns, info.st_mtime_ns + 2_000_000_000))
            return original(directory, *args, **kwargs)

        with mock.patch.object(mj, "_history", side_effect=changed):
            with self.assertRaisesRegex(CatalogError, "METADATA_BATCH_JOURNAL_CHANGED"):
                self.observe_reverse_journals(fixture)

    def test_complete_reverse_journals_refuses_hardlinked_record(self):
        fixture = self.complete_reverse_journal_fixture()
        path = fixture[0] / "alpha" / "forward" / pj.FILES[0]
        try:
            os.link(path, self.root / "batch-journal-alias")
        except (OSError, NotImplementedError):
            self.skipTest("hardlinks unavailable on fixture filesystem")
        with self.assertRaisesRegex(CatalogError, "JOURNAL_ENTRY"):
            self.observe_reverse_journals(fixture)

    def test_complete_reverse_journals_obeys_shared_budget(self):
        root, report, _, _ = self.complete_reverse_journal_fixture()
        budget = Budget()
        budget.read = 128 * 1024 * 1024
        with self.assertRaisesRegex(CatalogError, "PROFILE_BUDGET"):
            mj._reverse_batch_snapshot(root, report, {"alpha", "beta"}, budget)


    def coupled_fixture(self):
        report, before, incoming, desired, forward, reverse = self.complete_reverse_lock_fixture()
        profile, stage, backup, logs = (self.current / "skills", self.incoming / "skills",
                                        self.root / "file-backup", self.root / "coupled-journals")
        backup.mkdir()
        logs.mkdir()
        for record in report["records"]:
            name = record["id"]
            (profile / name).rename(backup / name)
            (stage / name).rename(profile / name)
            for direction in ("forward", "reverse", "cancel"):
                (logs / name / direction).mkdir(parents=True)
            for i in range(4):
                self.write_metadata_phase(logs / name / "forward", report, record, "FORWARD", i)
        return profile, stage, backup, logs, forward, reverse, report, before, incoming, desired

    def observe_coupled(self, fixture):
        profile, stage, backup, logs, forward, reverse, report, before, incoming, _ = fixture
        return mt.observe_reverse_batch(profile, stage, backup, logs, self.current,
                                        forward, reverse, m.canonical(report),
                                        report["plan_sha256"], before, incoming)

    def prepare_coupled_lock(self, fixture):
        _, _, _, _, _, reverse, _, before, _, desired = fixture
        (reverse[0] / lock.NAME).write_bytes(before)
        (reverse[2] / "lock-change.json").write_bytes(lock.change_receipt(desired, before))

    def restore_coupled_skill(self, fixture, record):
        profile, stage, backup, logs, *_ = fixture
        report = fixture[6]
        name = record["id"]
        root = logs / name / "reverse"
        self.write_metadata_phase(root, report, record, "REVERSE", 0)
        (profile / name).rename(stage / name)
        self.write_metadata_phase(root, report, record, "REVERSE", 1)
        (backup / name).rename(profile / name)
        for i in (2, 3):
            self.write_metadata_phase(root, report, record, "REVERSE", i)

    def test_coupled_reverse_actual_full_sequence(self):
        fixture = self.coupled_fixture()
        profile, stage, backup, logs, forward, reverse, report, before, incoming, desired = fixture
        got = self.observe_coupled(fixture)
        self.assertEqual(got["lock_phase"], "PREPARE")
        self.assertFalse(got["observed_files_complete"])
        self.prepare_coupled_lock(fixture)
        self.assertEqual(self.observe_coupled(fixture)["lock_phase"], "PREPARED")
        self.restore_coupled_skill(fixture, report["records"][0])
        self.assertFalse(self.observe_coupled(fixture)["observed_files_complete"])
        self.restore_coupled_skill(fixture, report["records"][1])
        self.assertTrue(self.observe_coupled(fixture)["observed_files_complete"])
        (self.current / lock.NAME).rename(reverse[1] / lock.NAME)
        self.assertEqual(self.observe_coupled(fixture)["lock_phase"], "MOVED")
        (reverse[0] / lock.NAME).rename(self.current / lock.NAME)
        got = self.observe_coupled(fixture)
        self.assertEqual(got["lock_phase"], "APPLIED")
        self.assertTrue(got["observed_files_complete"])
        self.assertEqual(got["file_recovery"], "NOT_VERIFIED")
        self.assertFalse(got["apply_authorized"])
        self.assertNotIn(str(self.root), json.dumps(got))
        self.assertNotIn("unchanged-fixture", json.dumps(got))
        self.assertEqual((self.current / lock.NAME).read_bytes(), before)
        self.assertEqual((forward[1] / lock.NAME).read_bytes(), before)
        self.assertEqual((reverse[1] / lock.NAME).read_bytes(), desired)

    def test_coupled_reverse_rejects_early_file_or_lock_move(self):
        fixture = self.coupled_fixture()
        report, reverse = fixture[6], fixture[5]
        self.restore_coupled_skill(fixture, report["records"][0])
        with self.assertRaisesRegex(CatalogError, "METADATA_REVERSE_BATCH_LOCK_NOT_PREPARED"):
            self.observe_coupled(fixture)
        self.prepare_coupled_lock(fixture)
        (self.current / lock.NAME).rename(reverse[1] / lock.NAME)
        with self.assertRaisesRegex(CatalogError, "METADATA_REVERSE_BATCH_FILES_INCOMPLETE"):
            self.observe_coupled(fixture)

    def test_coupled_reverse_requires_empty_cancel_and_explicit_leaves(self):
        fixture = self.coupled_fixture()
        logs, report = fixture[3], fixture[6]
        record = report["records"][0]
        root = logs / record["id"] / "cancel"
        self.write_metadata_phase(root, report, record, "CANCEL", 0)
        with self.assertRaisesRegex(CatalogError, "METADATA_BATCH_JOURNAL_CANCEL"):
            self.observe_coupled(fixture)
        (root / pj.FILES[0]).unlink()
        root.rmdir()
        with self.assertRaisesRegex(CatalogError, "METADATA_BATCH_JOURNAL_ENTRIES"):
            self.observe_coupled(fixture)

    def test_coupled_reverse_refuses_changed_file_after_journal_and_file_scan(self):
        fixture = self.coupled_fixture()
        target = fixture[0] / "alpha" / "SKILL.md"
        original = mt._reverse_lock_snapshot
        def changed(*args, **kwargs):
            result = original(*args, **kwargs)
            data = target.read_bytes()
            target.write_bytes(data)
            info = target.stat()
            os.utime(target, ns=(info.st_atime_ns, info.st_mtime_ns + 2_000_000_000))
            return result
        with mock.patch.object(mt, "_reverse_lock_snapshot", side_effect=changed):
            with self.assertRaisesRegex(CatalogError, "METADATA_COUPLED_CHANGED"):
                self.observe_coupled(fixture)

    def test_coupled_reverse_refuses_changed_forward_receipt(self):
        fixture = self.coupled_fixture()
        (fixture[4][2] / "lock-change.json").write_bytes(b"wrong")
        with self.assertRaisesRegex(CatalogError, "METADATA_LOCK_FORWARD_EVIDENCE"):
            self.observe_coupled(fixture)

    def test_coupled_reverse_refuses_extra_selected_content_before_snapshot(self):
        fixture = self.coupled_fixture()
        (fixture[0] / "alpha" / "private-fixture").write_bytes(b"fixture")
        with self.assertRaisesRegex(CatalogError, "RECOVERY_INVENTORY_CHANGED"):
            self.observe_coupled(fixture)

    def test_coupled_reverse_wrong_profile_relation_and_overlapping_root(self):
        fixture = self.coupled_fixture()
        with self.assertRaisesRegex(CatalogError, "METADATA_COUPLED_PROFILE_ROOT"):
            self.observe_coupled((fixture[1], fixture[0], *fixture[2:]))
        with self.assertRaisesRegex(CatalogError, "PROFILE_OVERLAPPING_ROOTS"):
            self.observe_coupled((fixture[0], fixture[2], *fixture[2:]))

    def test_coupled_reverse_refuses_wrong_expected_plan_digest(self):
        fixture = self.coupled_fixture()
        profile, stage, backup, logs, forward, reverse, report, before, incoming, _ = fixture
        with self.assertRaisesRegex(CatalogError, "METADATA_JOURNAL_PLAN"):
            mt.observe_reverse_batch(profile, stage, backup, logs, self.current,
                                     forward, reverse, m.canonical(report), "f" * 64,
                                     before, incoming)


    def test_coupled_reverse_rechecks_directory_entries_after_lock_scan(self):
        fixture = self.coupled_fixture()
        target = fixture[0] / "alpha" / "new-fixture"
        original = mt._reverse_lock_snapshot
        def changed(*args, **kwargs):
            result = original(*args, **kwargs)
            target.write_bytes(b"fixture")
            return result
        with mock.patch.object(mt, "_reverse_lock_snapshot", side_effect=changed):
            with self.assertRaisesRegex(CatalogError, "METADATA_COUPLED_CHANGED"):
                self.observe_coupled(fixture)

    def test_coupled_reverse_rechecks_forward_journal_after_lock_scan(self):
        fixture = self.coupled_fixture()
        target = fixture[3] / "alpha" / "forward" / pj.FILES[0]
        original = mt._reverse_lock_snapshot
        def changed(*args, **kwargs):
            result = original(*args, **kwargs)
            data = target.read_bytes()
            target.write_bytes(data)
            info = target.stat()
            os.utime(target, ns=(info.st_atime_ns, info.st_mtime_ns + 2_000_000_000))
            return result
        with mock.patch.object(mt, "_reverse_lock_snapshot", side_effect=changed):
            with self.assertRaisesRegex(CatalogError, "METADATA_COUPLED_CHANGED"):
                self.observe_coupled(fixture)

    def test_coupled_reverse_checks_scope_before_root_access(self):
        fixture = self.coupled_fixture()
        profile, stage, backup, logs, forward, reverse, report, before, incoming, _ = fixture
        changed = json.loads(m.canonical(report))
        changed["records"][0]["replacement_file_paths"].append("../fixture")
        changed["plan_sha256"] = m.fingerprint({k: v for k, v in changed.items()
                                               if k != "plan_sha256"})
        with mock.patch.object(mt, "ordinary_root", wraps=mt.ordinary_root) as root:
            with self.assertRaisesRegex(CatalogError, "RECOVERY_EXPECTED_FILES"):
                mt.observe_reverse_batch(profile, stage, backup, logs, self.current,
                                         forward, reverse, m.canonical(changed),
                                         changed["plan_sha256"], before, incoming)
            root.assert_not_called()


    def test_coupled_reverse_observes_interrupted_file_renames(self):
        fixture = self.coupled_fixture()
        profile, stage, backup, logs, _, _, report, *_ = fixture
        self.prepare_coupled_lock(fixture)
        record = report["records"][0]
        name = record["id"]
        root = logs / name / "reverse"

        def state():
            rows = self.observe_coupled(fixture)["file_observations"]
            return next(row["state"] for row in rows if row["id"] == name)

        self.write_metadata_phase(root, report, record, "REVERSE", 0)
        self.assertEqual(state(), "ROLLBACK_NOT_STARTED")
        (profile / name).rename(stage / name)
        self.assertEqual(state(), "DISPLACED_NEW_RETAINED")
        self.write_metadata_phase(root, report, record, "REVERSE", 1)
        self.assertEqual(state(), "DISPLACED_NEW_RETAINED")
        (backup / name).rename(profile / name)
        self.assertEqual(state(), "OLD_RESTORED_NEW_RETAINED")
        self.write_metadata_phase(root, report, record, "REVERSE", 2)
        self.assertEqual(state(), "OLD_RESTORED_NEW_RETAINED")
        self.assertFalse(self.observe_coupled(fixture)["observed_files_complete"])

    def test_coupled_reverse_blocks_two_unrecorded_file_moves(self):
        fixture = self.coupled_fixture()
        profile, stage, backup, logs, _, _, report, *_ = fixture
        self.prepare_coupled_lock(fixture)
        record = report["records"][0]
        name = record["id"]
        self.write_metadata_phase(logs / name / "reverse", report, record, "REVERSE", 0)
        (profile / name).rename(stage / name)
        (backup / name).rename(profile / name)
        with self.assertRaisesRegex(CatalogError, "METADATA_REVERSE_BATCH_FILE_LAYOUT"):
            self.observe_coupled(fixture)

    def test_coupled_reverse_rejects_cross_component_observed_identity_alias(self):
        fixture = self.coupled_fixture()
        original = mt._reverse_lock_snapshot
        def alias(*args, **kwargs):
            snapshots, receipt, data, roots, entries = original(*args, **kwargs)
            # A simulated filesystem identity collision, not a real bind mount.
            shared = mt.identity(mt.metadata(fixture[0] / "alpha" / "SKILL.md"))
            entries = (shared, *entries[1:])
            return snapshots, receipt, data, roots, entries
        with mock.patch.object(mt, "_reverse_lock_snapshot", side_effect=alias):
            with self.assertRaisesRegex(CatalogError, "METADATA_COUPLED_OBJECT_ALIAS"):
                self.observe_coupled(fixture)

    def test_coupled_reverse_rechecks_lock_entry_after_file_recheck(self):
        fixture = self.coupled_fixture()
        target = fixture[4][1] / lock.NAME
        original = mt._recheck_files
        def changed(*args, **kwargs):
            original(*args, **kwargs)
            data = target.read_bytes()
            target.write_bytes(data)
            info = target.stat()
            os.utime(target, ns=(info.st_atime_ns, info.st_mtime_ns + 2_000_000_000))
        with mock.patch.object(mt, "_recheck_files", side_effect=changed):
            with self.assertRaisesRegex(CatalogError, "METADATA_COUPLED_CHANGED"):
                self.observe_coupled(fixture)


    def reverse_step_observations(self, report, boundaries):
        result = {}
        for record in report["records"]:
            name = record["id"]
            v = record["installed"]["version"]
            old = (v, record["old_proof"]["stage_sha256"])
            new = (v, record["new_proof"]["stage_sha256"])
            phase, snapshots = {
                "START": (None, (new, None, old)),
                "PREPARED": ("PREPARED", (new, None, old)),
                "FIRST_MOVE": ("PREPARED", (None, new, old)),
                "OLD_MOVED": ("OLD_MOVED", (None, new, old)),
                "SECOND_MOVE": ("OLD_MOVED", (old, new, None)),
                "NEW_MOVED": ("NEW_MOVED", (old, new, None)),
                "DONE": ("VERIFIED", (old, new, None)),
            }[boundaries[name]]
            result[name] = {"forward_phase": "VERIFIED", "reverse_phase": phase,
                            "snapshots": snapshots}
        return result

    def test_reverse_step_all_file_boundaries(self):
        report, before, incoming, desired = self.same_version_lock_inputs()
        receipt = lock.change_receipt(desired, before)
        expected = {
            "START": "RECORD_REVERSE_PREPARED",
            "PREPARED": "MOVE_NEW_TO_STAGE",
            "FIRST_MOVE": "RECORD_REVERSE_OLD_MOVED",
            "OLD_MOVED": "MOVE_OLD_TO_PROFILE",
            "SECOND_MOVE": "RECORD_REVERSE_NEW_MOVED",
            "NEW_MOVED": "RECORD_REVERSE_VERIFIED",
            "DONE": "RECORD_REVERSE_PREPARED",
        }
        for boundary, step in expected.items():
            with self.subTest(boundary=boundary):
                observations = self.reverse_step_observations(
                    report, {"alpha": boundary, "beta": "START"})
                result = ms.plan_next_reverse_step(
                    m.canonical(report), report["plan_sha256"], before, incoming,
                    (desired, before, None), receipt, observations)
                self.assertEqual(result["next_step"], step)
                self.assertEqual(result["id"], "beta" if boundary == "DONE" else "alpha")
                self.assertFalse(result["apply_authorized"])
                self.assertFalse(result["write_action_performed"])
                self.assertFalse(result["automatic_retry"])
                self.assertTrue(result["requires_fresh_observation"])
                self.assertTrue(result["requires_independent_authority"])

    def test_reverse_step_all_lock_boundaries(self):
        report, before, incoming, desired = self.same_version_lock_inputs()
        receipt = lock.change_receipt(desired, before)
        start = self.reverse_step_observations(report, {"alpha": "START", "beta": "START"})
        done = self.reverse_step_observations(report, {"alpha": "DONE", "beta": "DONE"})
        cases = [
            ((desired, None, None), None, start, "RECORD_REVERSE_LOCK_INTENT"),
            ((desired, None, None), receipt, start, "STAGE_ORIGINAL_LOCK"),
            ((desired, before, None), receipt, done, "MOVE_CURRENT_LOCK_TO_REVERSE_BACKUP"),
            ((None, before, desired), receipt, done, "MOVE_ORIGINAL_LOCK_TO_CURRENT"),
            ((before, None, desired), receipt, done, "NO_FURTHER_ACTION_OBSERVED"),
        ]
        for snapshots, proof, rows, step in cases:
            with self.subTest(step=step):
                result = ms.plan_next_reverse_step(m.canonical(report), report["plan_sha256"],
                    before, incoming, snapshots, proof, rows)
                self.assertEqual(result["next_step"], step)
                self.assertIsNone(result["id"])
                self.assertEqual(result["file_recovery"], "NOT_VERIFIED")
                self.assertFalse(result["apply_authorized"])
                self.assertNotIn("unchanged-fixture", json.dumps(result))

    def test_reverse_step_prioritizes_active_and_refuses_multiple_active(self):
        report, before, incoming, desired = self.same_version_lock_inputs()
        receipt = lock.change_receipt(desired, before)
        def plan(boundaries):
            return ms.plan_next_reverse_step(m.canonical(report), report["plan_sha256"],
                before, incoming, (desired, before, None), receipt,
                self.reverse_step_observations(report, boundaries))
        result = plan({"alpha": "START", "beta": "FIRST_MOVE"})
        self.assertEqual((result["id"], result["next_step"]),
                         ("beta", "RECORD_REVERSE_OLD_MOVED"))
        with self.assertRaisesRegex(CatalogError, "METADATA_STEP_MULTIPLE_ACTIVE"):
            plan({"alpha": "PREPARED", "beta": "NEW_MOVED"})

    def test_reverse_step_refuses_wrong_digest_and_inconsistent_phase(self):
        report, before, incoming, desired = self.same_version_lock_inputs()
        receipt = lock.change_receipt(desired, before)
        rows = self.reverse_step_observations(report, {"alpha": "FIRST_MOVE", "beta": "START"})
        raw = m.canonical(report)
        with self.assertRaisesRegex(CatalogError, "METADATA_JOURNAL_PLAN"):
            ms.plan_next_reverse_step(raw, "f" * 64, before, incoming,
                (desired, before, None), receipt, rows)
        with self.assertRaisesRegex(CatalogError, "METADATA_REVERSE_BATCH_LOCK_NOT_PREPARED"):
            ms.plan_next_reverse_step(raw, report["plan_sha256"], before, incoming,
                (desired, None, None), None, rows)
        with self.assertRaisesRegex(CatalogError, "METADATA_REVERSE_BATCH_FILES_INCOMPLETE"):
            ms.plan_next_reverse_step(raw, report["plan_sha256"], before, incoming,
                (None, before, desired), receipt, rows)
        with self.assertRaisesRegex(CatalogError, "METADATA_REVERSE_BATCH_SELECTION"):
            ms.plan_next_reverse_step(raw, report["plan_sha256"], before, incoming,
                (desired, before, None), receipt, {"alpha": rows["alpha"]})

    def test_reverse_step_noop_never_plans_lock_move(self):
        report, before, incoming, _ = self.same_version_lock_inputs()
        # Explicit synthetic contract seam for exact byte-equal lock state.
        # This is not a proof of a historical NOOP migration on a real profile.
        with mock.patch.object(ms, "_same_version_lock_contract",
                               return_value=(report, {"alpha", "beta"}, before)):
            for boundary, expected in (("START", "RECORD_REVERSE_PREPARED"),
                                       ("DONE", "NO_FURTHER_ACTION_OBSERVED")):
                rows = self.reverse_step_observations(report, {"alpha": boundary, "beta": boundary})
                result = ms.plan_next_reverse_step(m.canonical(report), report["plan_sha256"],
                    before, incoming, (before, None, None), None, rows)
                self.assertEqual(result["lock_phase"], "NOOP")
                self.assertEqual(result["next_step"], expected)
                self.assertFalse(result["apply_authorized"])


    def observe_next_step(self, fixture):
        profile, stage, backup, logs, forward, reverse, report, before, incoming, _ = fixture
        return mt.observe_next_reverse_step(profile, stage, backup, logs, self.current,
            forward, reverse, m.canonical(report), report["plan_sha256"], before, incoming)

    def test_observed_next_step_actual_two_skill_sequence(self):
        fixture = self.coupled_fixture()
        profile, stage, backup, logs, forward, reverse, report, before, incoming, desired = fixture

        def check(step, skill=None):
            observed = self.observe_next_step(fixture)
            self.assertEqual(observed["status"], "METADATA_REVERSE_STEP_OBSERVED")
            self.assertEqual((observed["next_step"], observed["id"]), (step, skill))
            self.assertEqual(observed["evidence"], "READ_ONLY_CONSISTENCY_NOT_AUTHORITY")
            self.assertFalse(observed["write_action_performed"])
            self.assertFalse(observed["apply_authorized"])
            self.assertFalse(observed["snapshot_atomic"])
            self.assertTrue(observed["requires_fresh_observation"])
            self.assertNotIn(str(self.root), json.dumps(observed))
            self.assertNotIn("unchanged-fixture", json.dumps(observed))
            return observed

        check("RECORD_REVERSE_LOCK_INTENT")
        (reverse[2] / "lock-change.json").write_bytes(lock.change_receipt(desired, before))
        check("STAGE_ORIGINAL_LOCK")
        (reverse[0] / lock.NAME).write_bytes(before)
        for record in sorted(report["records"], key=lambda row: row["id"]):
            name = record["id"]
            root = logs / name / "reverse"
            check("RECORD_REVERSE_PREPARED", name)
            self.write_metadata_phase(root, report, record, "REVERSE", 0)
            check("MOVE_NEW_TO_STAGE", name)
            (profile / name).rename(stage / name)
            check("RECORD_REVERSE_OLD_MOVED", name)
            self.write_metadata_phase(root, report, record, "REVERSE", 1)
            check("MOVE_OLD_TO_PROFILE", name)
            (backup / name).rename(profile / name)
            check("RECORD_REVERSE_NEW_MOVED", name)
            self.write_metadata_phase(root, report, record, "REVERSE", 2)
            check("RECORD_REVERSE_VERIFIED", name)
            self.write_metadata_phase(root, report, record, "REVERSE", 3)
        check("MOVE_CURRENT_LOCK_TO_REVERSE_BACKUP")
        (self.current / lock.NAME).rename(reverse[1] / lock.NAME)
        check("MOVE_ORIGINAL_LOCK_TO_CURRENT")
        (reverse[0] / lock.NAME).rename(self.current / lock.NAME)
        self.assertTrue(check("NO_FURTHER_ACTION_OBSERVED")["observed_files_complete"])
        self.assertEqual((self.current / lock.NAME).read_bytes(), before)
        self.assertEqual((forward[1] / lock.NAME).read_bytes(), before)
        self.assertEqual((reverse[1] / lock.NAME).read_bytes(), desired)

    def test_observed_next_step_multiple_active_refused(self):
        fixture = self.coupled_fixture()
        logs, report = fixture[3], fixture[6]
        self.prepare_coupled_lock(fixture)
        for record in report["records"]:
            self.write_metadata_phase(logs / record["id"] / "reverse",
                                      report, record, "REVERSE", 0)
        self.assertEqual(self.observe_coupled(fixture)["lock_phase"], "PREPARED")
        with self.assertRaisesRegex(CatalogError, "METADATA_STEP_MULTIPLE_ACTIVE"):
            self.observe_next_step(fixture)

    def test_observed_next_step_refuses_drift_before_selection(self):
        fixture = self.coupled_fixture()
        target = fixture[0] / "alpha" / "SKILL.md"
        original = mt._reverse_lock_snapshot
        def changed(*args, **kwargs):
            result = original(*args, **kwargs)
            data = target.read_bytes()
            target.write_bytes(data)
            info = target.stat()
            os.utime(target, ns=(info.st_atime_ns, info.st_mtime_ns + 2_000_000_000))
            return result
        with mock.patch.object(mt, "_reverse_lock_snapshot", side_effect=changed), \
                mock.patch.object(mt, "_step_result", wraps=mt._step_result) as select:
            with self.assertRaisesRegex(CatalogError, "METADATA_COUPLED_CHANGED"):
                self.observe_next_step(fixture)
            select.assert_not_called()

    def test_observed_next_step_is_read_only_and_uses_two_passes(self):
        fixture = self.coupled_fixture()
        def snapshot():
            return {str(p.relative_to(self.root)): p.read_bytes()
                    for p in self.root.rglob("*") if p.is_file()}
        before = snapshot()
        with mock.patch.object(mt, "_reverse_lock_snapshot",
                               wraps=mt._reverse_lock_snapshot) as scan:
            got = self.observe_next_step(fixture)
            self.assertEqual(scan.call_count, 2)
        self.assertEqual(got["next_step"], "RECORD_REVERSE_LOCK_INTENT")
        self.assertEqual(snapshot(), before)
        self.assertEqual(got["reverse_receipt_sha256"], None)

    def test_observed_next_step_refuses_wrong_plan_digest_before_scan(self):
        fixture = self.coupled_fixture()
        profile, stage, backup, logs, forward, reverse, report, before, incoming, _ = fixture
        with mock.patch.object(mt, "_reverse_batch_snapshot",
                               wraps=mt._reverse_batch_snapshot) as scan:
            with self.assertRaisesRegex(CatalogError, "METADATA_JOURNAL_PLAN"):
                mt.observe_next_reverse_step(profile, stage, backup, logs, self.current,
                    forward, reverse, m.canonical(report), "f" * 64, before, incoming)
            scan.assert_not_called()


    def execute_fixture_boundary(self, fixture, expected_step, expected_id=None, *,
                                 after_mutation=None):
        """Test-only dispatch: exclusively owned roots created by setUp.

        No production entry point. Every invocation observes again, performs
        at most one mutation, and observes its successor. Never retry errors.
        """
        profile, stage, backup, logs, forward, reverse, report, before, incoming, desired = fixture
        for root in (profile, stage, backup, logs, self.current, *forward, *reverse):
            self.assertTrue(root.resolve().is_relative_to(self.root))
        observed = self.observe_next_step(fixture)
        self.assertEqual((observed["next_step"], observed["id"]), (expected_step, expected_id))
        step, name = observed["next_step"], observed["id"]
        if step == "NO_FURTHER_ACTION_OBSERVED":
            return observed
        if step == "RECORD_REVERSE_LOCK_INTENT":
            profile_batch_apply.write_receipt(reverse[2] / "lock-change.json",
                                              lock.change_receipt(desired, before))
        elif step == "STAGE_ORIGINAL_LOCK":
            profile_batch_apply.write_receipt(reverse[0] / lock.NAME, before)
        elif step == "MOVE_CURRENT_LOCK_TO_REVERSE_BACKUP":
            lock.move(self.current, reverse[1], desired)
        elif step == "MOVE_ORIGINAL_LOCK_TO_CURRENT":
            lock.move(reverse[0], self.current, before)
        else:
            record = next(row for row in report["records"] if row["id"] == name)
            v = record["installed"]["version"]
            if step == "MOVE_NEW_TO_STAGE":
                move_verified(profile, stage, name, (v, record["new_proof"]["stage_sha256"]))
            elif step == "MOVE_OLD_TO_PROFILE":
                move_verified(backup, profile, name, (v, record["old_proof"]["stage_sha256"]))
            else:
                phases = {"RECORD_REVERSE_PREPARED": "PREPARED",
                          "RECORD_REVERSE_OLD_MOVED": "OLD_MOVED",
                          "RECORD_REVERSE_NEW_MOVED": "NEW_MOVED",
                          "RECORD_REVERSE_VERIFIED": "VERIFIED"}
                phase = phases[step]
                expected = mj._expected(report, record, "REVERSE")
                journal_root = logs / name / "reverse"
                budget = Budget()
                def observe(root):
                    return mj._history(root, expected, budget=budget)
                prior = observe(journal_root)
                pj._append_checked(journal_root, {**expected, "phase": phase}, prior,
                    mj.DIRECTIONS["REVERSE"], observe,
                    lambda raw: mj._parse_record(raw, expected), m.canonical, budget)
        if after_mutation is not None:
            after_mutation()
        successor = self.observe_next_step(fixture)
        self.assertNotEqual((successor["next_step"], successor["id"]), (step, name))
        return successor

    def test_fixture_executor_all_boundaries_using_real_primitives(self):
        fixture = self.coupled_fixture()
        profile, stage, backup, logs, forward, reverse, report, before, incoming, desired = fixture
        preserved = {p: p.read_bytes() for p in logs.glob("*/forward/*.json")}
        preserved.update({forward[1] / lock.NAME: before,
                          forward[2] / "lock-change.json": lock.change_receipt(before, desired)})
        sequence = [("RECORD_REVERSE_LOCK_INTENT", None), ("STAGE_ORIGINAL_LOCK", None)]
        for name in sorted(row["id"] for row in report["records"]):
            sequence.extend((step, name) for step in (
                "RECORD_REVERSE_PREPARED", "MOVE_NEW_TO_STAGE", "RECORD_REVERSE_OLD_MOVED",
                "MOVE_OLD_TO_PROFILE", "RECORD_REVERSE_NEW_MOVED", "RECORD_REVERSE_VERIFIED"))
        sequence.extend([("MOVE_CURRENT_LOCK_TO_REVERSE_BACKUP", None),
                         ("MOVE_ORIGINAL_LOCK_TO_CURRENT", None),
                         ("NO_FURTHER_ACTION_OBSERVED", None)])
        for index, (step, name) in enumerate(sequence):
            # One dependent sequence: stop on the first failure, including a
            # postcheck after an already successful mutation. subTest would
            # continue execution after a failed assertion.
            result = self.execute_fixture_boundary(fixture, step, name)
            next_expected = sequence[min(index + 1, len(sequence) - 1)]
            self.assertEqual((result["next_step"], result["id"]), next_expected,
                             msg=(step, name))
            self.assertFalse(result["apply_authorized"], msg=(step, name))
            for path, raw in preserved.items():
                self.assertEqual(path.read_bytes(), raw, msg=(step, name))
        self.assertEqual((self.current / lock.NAME).read_bytes(), before)
        self.assertEqual((reverse[1] / lock.NAME).read_bytes(), desired)
        self.assertTrue(result["observed_files_complete"])

    def test_fixture_executor_stale_expected_step_does_not_mutate(self):
        fixture = self.coupled_fixture()
        def snapshot():
            return {p.relative_to(self.root): p.read_bytes()
                    for p in self.root.rglob("*") if p.is_file()}
        before = snapshot()
        with self.assertRaises(AssertionError):
            self.execute_fixture_boundary(fixture, "STAGE_ORIGINAL_LOCK")
        self.assertEqual(snapshot(), before)

    def test_fixture_executor_propagates_uncertain_journal_success(self):
        fixture = self.coupled_fixture()
        self.prepare_coupled_lock(fixture)
        name = "alpha"
        actual = pj._write_exclusive
        def uncertain(*args):
            actual(*args)
            raise OSError("fixture post-write failure")
        with mock.patch.object(pj, "_write_exclusive", side_effect=uncertain) as write:
            with self.assertRaises(OSError):
                self.execute_fixture_boundary(fixture, "RECORD_REVERSE_PREPARED", name)
            self.assertEqual(write.call_count, 1)
        self.assertEqual(self.observe_next_step(fixture)["next_step"], "MOVE_NEW_TO_STAGE")

    def test_fixture_executor_propagates_uncertain_move_success(self):
        fixture = self.coupled_fixture()
        self.prepare_coupled_lock(fixture)
        self.execute_fixture_boundary(fixture, "RECORD_REVERSE_PREPARED", "alpha")
        actual = move_verified
        def moved_then_failed(*args):
            actual(*args)
            raise OSError("fixture post-move failure")
        with mock.patch(__name__ + ".move_verified", side_effect=moved_then_failed) as move:
            with self.assertRaises(OSError):
                self.execute_fixture_boundary(fixture, "MOVE_NEW_TO_STAGE", "alpha")
            self.assertEqual(move.call_count, 1)
        self.assertEqual(self.observe_next_step(fixture)["next_step"], "RECORD_REVERSE_OLD_MOVED")


if __name__ == "__main__":
    unittest.main()
