"""UP02-P03 CLI preview: real temporary metadata, mocked public GitHub API."""
import contextlib
import hashlib
import io
import json
import pathlib
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "tools"))
import tessera as t
import catalog_index as ci
import profile_lock as lock
from profile_update_inspect import inspect


class CliPreviewTests(unittest.TestCase):
    def test_default_user_scope_resolves_paths_only_for_preview(self):
        with mock.patch.object(t.pathlib.Path, "home", return_value=self.root.parent), \
             mock.patch.object(t.shutil, "which", return_value=str(self.root.parent / "gh.exe")), \
             mock.patch.object(t, "gh_transport", return_value=object()) as transport, \
             mock.patch.object(t, "preview", return_value={"apply_authorized": False}) as preview, \
             contextlib.redirect_stdout(io.StringIO()):
            code = t.main(["update", "--scope", "codex-user", "--all", "--dry-run"])
        self.assertEqual(code, 0)
        self.assertEqual(transport.call_args.args[0], self.root.parent / "gh.exe")
        self.assertEqual(preview.call_args.args[1], self.root)

    def test_default_apply_refuses_before_discovery(self):
        with mock.patch.object(t.shutil, "which") as discover, \
             mock.patch.object(t.pathlib.Path, "home") as home, \
             contextlib.redirect_stderr(io.StringIO()) as stderr:
            code = t.main(["update", "--scope", "codex-user", "--all", "--apply"])
        self.assertEqual(code, 2)
        self.assertIn("CLI_APPLY_NOT_IMPLEMENTED", stderr.getvalue())
        discover.assert_not_called()
        home.assert_not_called()

    def test_default_gh_from_repository_is_rejected(self):
        executable = pathlib.Path(t.__file__).resolve().parents[1] / "gh.exe"
        with mock.patch.object(t.shutil, "which", return_value=str(executable)), \
             mock.patch.object(t, "gh_transport") as transport, \
             contextlib.redirect_stderr(io.StringIO()) as stderr:
            code = t.main(["update", "--scope", "codex-user", "--all", "--dry-run"])
        self.assertEqual(code, 2)
        self.assertIn("CLI_GH_UNTRUSTED_LOCATION", stderr.getvalue())
        transport.assert_not_called()

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = pathlib.Path(tmp.name).resolve() / ".agents"
        self.skills = self.root / "skills"
        self.skills.mkdir(parents=True)
        self.release = {"id": 7, "tag_name": "v0.1.1", "draft": False,
                        "prerelease": False, "immutable": True,
                        "published_at": "2026-01-01T00:00:00Z"}
        self.rows = [{"id": name, "path": "skills/" + name, "version": "0.0.2",
                      "ref": "refs/tags/" + name + "/v0.0.2",
                      "tag_object": str(i) * 40, "commit": "b" * 40, "tree": "c" * 40}
                     for i, name in enumerate(("alpha", "beta"), 1)]
        self.refs = {"refs/tags/v0.1.1": ("a" * 40, "d" * 40),
                     **{r["ref"]: (r["tag_object"], r["commit"]) for r in self.rows}}
        self.calls = []

    def get(self, path):
        self.calls.append(path)
        if path == "":
            return {"id": int(ci.REPO_ID), "full_name": ci.REPO}
        if path in ("releases/latest", "releases/tags/v0.1.1"):
            return dict(self.release)
        for ref, (tag, commit) in self.refs.items():
            if path == "git/ref/" + ref.removeprefix("refs/"):
                return {"ref": ref, "object": {"type": "tag", "sha": tag}}
            if path == "git/tags/" + tag:
                return {"sha": tag, "tag": ref.removeprefix("refs/tags/"), "message": "fixture",
                        "object": {"type": "commit", "sha": commit}}
        self.fail("unexpected endpoint")

    def resolve(self, get, requested, *, skills, all_skills, operation):
        self.assertEqual(requested, "0.1.1")
        rows = [r for r in self.rows if all_skills or r["id"] in skills]
        return {"status": "RESOLVED", "repository": ci.REPO, "operation": operation,
                "catalog_ref": "refs/tags/v0.1.1", "catalog_tag_object": "a" * 40,
                "catalog_commit": "d" * 40, "selection": "ALL" if all_skills else "EXPLICIT",
                "catalog_skill_count": 2, "selected_count": len(rows),
                "unselected_count": 2 - len(rows), "skills": rows,
                "install_authorized": False}

    def preview(self, **kw):
        opts = {"scope": "codex-user", "operation": "update", "skills": ("alpha",)}
        opts.update(kw)
        with mock.patch.object(t, "resolve", side_effect=self.resolve):
            return t.preview(self.get, self.root, **opts)

    def installed(self, *, mismatch=False):
        folder = self.skills / "alpha"
        folder.mkdir()
        (folder / "VERSION").write_bytes(b"0.0.2\n")
        ref = self.rows[0]["ref"]
        header = ("---\nname: alpha\ndescription: Fixture\nmetadata:\n"
                  "    github-repo: https://github.com/" + ci.REPO + "\n"
                  "    github-path: skills/alpha\n    github-ref: " + ref + "\n"
                  "    github-tree-sha: " + "c" * 40 + "\n    github-pinned: " + ref
                  + "\n---\nBody\n")
        (folder / "SKILL.md").write_bytes(header.encode())
        entry = {"source": ci.REPO, "sourceType": "github",
                 "sourceUrl": "https://github.com/" + ci.REPO + ".git",
                 "skillPath": "skills/alpha/SKILL.md",
                 "skillFolderHash": ("e" if mismatch else "c") * 40,
                 "pinnedRef": ref, "installedAt": "old", "updatedAt": "old"}
        (self.root / lock.NAME).write_bytes(lock.encoded({"version": 3, "skills": {
            "alpha": entry, "neighbor": {"opaque": "private-fixture"}}}))

    def test_latest_release_not_latest_source_tag(self):
        result = self.preview()
        self.assertEqual(result["status"], "DRY_RUN_METADATA_ONLY")
        self.assertEqual(result["release"]["tag"], "v0.1.1")
        self.assertEqual(result["decisions"][0]["decision"], "INSTALL_CANDIDATE")
        self.assertEqual(result["decision"], "BLOCKED")
        self.assertFalse(result["apply_authorized"])
        self.assertFalse(result["snapshot_atomic"])
        self.assertNotIn("git/matching-refs/tags/v", self.calls)
        self.assertEqual(self.calls.count("releases/latest"), 2)
        self.assertEqual(result["observation_sha256"], hashlib.sha256(t.encoded(
            {k: v for k, v in result.items() if k != "observation_sha256"})).hexdigest())
        self.assertEqual(list(self.skills.iterdir()), [])
        self.assertFalse((self.root / lock.NAME).exists())

    def test_explicit_release_and_all_selection(self):
        result = self.preview(skills=(), all_skills=True, catalog_version="0.1.1")
        self.assertEqual(result["selected_count"], 2)
        self.assertEqual(self.calls.count("releases/tags/v0.1.1"), 2)
        self.assertNotIn("releases/latest", self.calls)

    def test_install_existing_never_skip_or_replace(self):
        self.installed()
        before = (self.root / lock.NAME).read_bytes()
        result = self.preview(operation="install")
        row = result["decisions"][0]
        self.assertEqual(row["decision"], "BLOCKED")
        self.assertEqual(row["operation_guard"], "EXISTING_COPY_NO_REPLACEMENT")
        self.assertEqual(row["reason"], "EXACT_TREE_BYTES_NOT_VERIFIED")
        self.assertNotIn("private-fixture", json.dumps(result))
        self.assertNotIn(str(self.root), json.dumps(result))
        self.assertEqual((self.root / lock.NAME).read_bytes(), before)

    def test_unknown_lock_conflict_stays_blocked(self):
        self.installed(mismatch=True)
        row = self.preview()["decisions"][0]
        self.assertEqual(row["reason"], "UPDATE_LOCK_MISMATCH")
        self.assertEqual(row["lock_diagnostics"]["fields"]["skillFolderHash"], "DIFFERS")

    def test_install_opt_in_does_not_change_default_inspector(self):
        obj = self.resolve(None, "0.1.1", skills=("alpha",), all_skills=False, operation="install")
        with self.assertRaisesRegex(ci.CatalogError, "UPDATE_OPERATION"):
            inspect(self.root, t.encoded(obj))

    def test_draft_mutable_prerelease_block(self):
        for key, value in (("draft", True), ("immutable", False), ("prerelease", True)):
            with self.subTest(key=key):
                before = dict(self.release)
                self.release[key] = value
                with self.assertRaisesRegex(ci.CatalogError, "CLI_RELEASE_METADATA"):
                    self.preview()
                self.release = before

    def test_moving_release_blocks(self):
        original = self.get
        def changed(path):
            result = original(path)
            if path == "releases/latest" and self.calls.count(path) == 2:
                result["id"] = 8
            return result
        with mock.patch.object(self, "get", side_effect=changed):
            with self.assertRaisesRegex(ci.CatalogError, "CLI_RELEASE_CHANGED"):
                self.preview()

    def test_moving_pin_blocks(self):
        self.refs[self.rows[0]["ref"]] = ("e" * 40, "b" * 40)
        with self.assertRaisesRegex(ci.CatalogError, "CLI_TARGET_CHANGED"):
            self.preview()

    def test_empty_or_duplicate_selection_before_network(self):
        for options in ({"skills": ()}, {"skills": ("alpha", "alpha")},
                        {"skills": ("alpha",), "all_skills": True}):
            with self.subTest(options=options):
                with self.assertRaises(ci.CatalogError):
                    self.preview(**options)
        self.assertEqual(self.calls, [])

    def test_missing_profile_not_created(self):
        self.skills.rmdir()
        with self.assertRaises(OSError):
            self.preview()
        self.assertFalse(self.skills.exists())
        self.assertEqual(self.calls, [])

    def test_apply_refuses_before_transport(self):
        stderr = io.StringIO()
        with mock.patch.object(t, "gh_transport") as transport, contextlib.redirect_stderr(stderr):
            code = t.main(["update", "--scope", "codex-user", "--agents-root", str(self.root),
                           "--gh", str(self.root / "not-executed"), "--all", "--apply"])
            transport.assert_not_called()
        self.assertEqual(code, 2)
        self.assertEqual(stderr.getvalue(), "BLOCKED: CLI_APPLY_NOT_IMPLEMENTED\n")

    def test_cli_default_is_dry_run(self):
        stdout = io.StringIO()
        with mock.patch.object(t, "gh_transport", return_value=self.get), \
                mock.patch.object(t, "resolve", side_effect=self.resolve), contextlib.redirect_stdout(stdout):
            code = t.main(["update", "--scope", "codex-user", "--agents-root", str(self.root),
                           "--gh", str(self.root / "fixture"), "--skill", "alpha"])
        self.assertEqual(code, 0)
        self.assertFalse(json.loads(stdout.getvalue())["apply_authorized"])

    def test_release_transport_is_explicit_and_get_only(self):
        gh = pathlib.Path(sys.executable).absolute()
        with mock.patch.object(ci.subprocess, "run", return_value=subprocess.CompletedProcess(
                [], 0, stdout=b"HTTP/2 200\r\n\r\n{}", stderr=b"")) as run:
            with self.assertRaisesRegex(ci.CatalogError, "CATALOG_ENDPOINT"):
                ci.gh_transport(gh)("releases/latest")
            run.assert_not_called()
            transport = ci.gh_transport(gh, releases=True)
            transport("releases/latest")
            transport("releases/tags/v0.1.1")
            for path in ("releases", "releases/1", "releases/tags/v0.1.1?x=y", "releases/tags/main"):
                with self.assertRaisesRegex(ci.CatalogError, "CATALOG_ENDPOINT"):
                    transport(path)
            self.assertEqual(run.call_count, 2)
            for call in run.call_args_list:
                self.assertIn("GET", call.args[0])

    def test_argument_error_redacted(self):
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr), self.assertRaises(SystemExit) as exc:
            t.main(["private-fixture-value"])
        self.assertEqual(exc.exception.code, 2)
        self.assertNotIn("private-fixture-value", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
