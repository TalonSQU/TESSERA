"""Real Git regressions for exact refs and frozen object-root parity."""
from __future__ import annotations

import pathlib
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "tools"))
import check_gitleaks_history as h
from history_ref_witness import capture


class WitnessTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = pathlib.Path(self.temp.name) / "repo"
        self.root.mkdir()
        self.env = h.fixture_env(self.root.parent)
        self.env.update({"GIT_NO_LAZY_FETCH": "1",
                         "GIT_AUTHOR_NAME": "Fixture", "GIT_AUTHOR_EMAIL": "fixture@example.invalid",
                         "GIT_COMMITTER_NAME": "Fixture", "GIT_COMMITTER_EMAIL": "fixture@example.invalid"})
        self.g("init", "-q", "-b", "main")
        for i in range(3):
            (self.root / f"{i}.txt").write_text(f"fixture {i}\n", encoding="utf-8")
        self.g("add", ".")
        self.g("commit", "-qm", "initial")

    def g(self, *args):
        return h.git(self.root, self.env, *args)

    def witness(self, runner=h.git, repo=None, max_objects=h.MAX_OBJECTS):
        return capture(repo or self.root, self.env, git=runner, require=h.require, oid=h.OID,
                       max_objects=max_objects, max_blobs=h.SHARDED_MAX_BLOBS,
                       blob_metadata=h.blob_metadata)

    def test_exact_repeat(self):
        a = self.witness()
        self.assertEqual(a, self.witness())
        self.assertEqual(len(a[1]), 3)
        self.assertEqual(a, h.capture_sharded_inventory(self.root, self.env))

    def test_added_removed_branch_same_blobs(self):
        first = self.witness()
        self.g("branch", "duplicate")
        second = self.witness()
        self.assertEqual(first[:2], second[:2])
        self.assertNotEqual(first[2], second[2])
        self.g("branch", "-D", "duplicate")
        self.assertEqual(first, self.witness())

    def test_annotated_tag_rewrite_same_blobs(self):
        self.g("tag", "-a", "v1", "-m", "original")
        first = self.witness()
        self.g("tag", "-f", "-a", "v1", "-m", "changed")
        second = self.witness()
        self.assertEqual(first[:2], second[:2])
        self.assertNotEqual(first[2], second[2])

    def test_same_blob_branch_commit_change(self):
        self.g("branch", "other")
        first = self.witness()
        self.g("switch", "-q", "other")
        self.g("commit", "--allow-empty", "-qm", "other empty")
        self.g("switch", "-q", "main")
        second = self.witness()
        self.assertEqual(first[:2], second[:2])
        self.assertNotEqual(first[2], second[2])

    def test_symbolic_ref_target_changes_with_equal_oid(self):
        self.g("branch", "other")
        self.g("symbolic-ref", "refs/heads/alias", "refs/heads/main")
        first = self.witness()
        self.g("symbolic-ref", "refs/heads/alias", "refs/heads/other")
        second = self.witness()
        self.assertEqual(first[:2], second[:2])
        self.assertNotEqual(first[2], second[2])

    def test_detached_head(self):
        self.g("checkout", "-q", "--detach")
        self.g("commit", "--allow-empty", "-qm", "detached")
        self.assertEqual(self.witness()[0], self.g("rev-parse", "HEAD").decode().strip())

    def test_direct_blob_ref(self):
        blob = self.g("rev-parse", "HEAD:0.txt").decode().strip()
        self.g("update-ref", "refs/tags/blob", blob)
        self.assertIn(blob, self.witness()[1])

    def test_additional_worktree_rejected(self):
        self.g("worktree", "add", "--detach", str(self.root.parent / "extra"))
        with self.assertRaisesRegex(h.InstallCheckError, "WORKTREE_SCOPE"):
            self.witness()

    def test_shallow_rejected(self):
        dest = self.root.parent / "shallow"
        self.g("clone", "-q", "--depth", "1", self.root.as_uri(), str(dest))
        with self.assertRaisesRegex(h.InstallCheckError, "SHALLOW"):
            self.witness(repo=dest)

    def test_ref_drift_during_capture(self):
        def runner(repo, env, *args, data=None):
            result = h.git(repo, env, *args, data=data)
            if args[0] == "cat-file":
                self.g("branch", "drift")
            return result
        with self.assertRaisesRegex(h.InstallCheckError, "REFS_CHANGED"):
            self.witness(runner)

    def test_frozen_live_object_parity(self):
        def runner(repo, env, *args, data=None):
            result = h.git(repo, env, *args, data=data)
            if args[0] == "rev-list" and "--all" in args:
                return b"\n".join(result.splitlines()[1:]) + b"\n"
            return result
        with self.assertRaisesRegex(h.InstallCheckError, "OBJECT_PARITY"):
            self.witness(runner)

    def test_ref_limit(self):
        self.g("branch", "other")
        with self.assertRaisesRegex(h.InstallCheckError, "REF_LIMIT"):
            self.witness(max_objects=1)

    def test_missing_object_ref_fails(self):
        bad = self.root / ".git" / "refs" / "tags" / "missing"
        bad.write_text("f" * 40 + "\n", encoding="ascii")
        with self.assertRaises((h.InstallCheckError, subprocess.CalledProcessError)):
            self.witness()

    def test_invalid_ref_record_rejected(self):
        def runner(repo, env, *args, data=None):
            if args[0] == "for-each-ref":
                return b"bad\n"
            return h.git(repo, env, *args, data=data)
        with self.assertRaisesRegex(h.InstallCheckError, "REF_FORMAT"):
            self.witness(runner)

    def test_independent_clones(self):
        origin = self.root.parent / "origin.git"
        self.g("clone", "-q", "--bare", str(self.root), str(origin))
        a, b = self.root.parent / "a", self.root.parent / "b"
        for dest in (a, b):
            self.g("clone", "-q", str(origin), str(dest))
        first, second = self.witness(repo=a), self.witness(repo=b)
        self.assertEqual(first, second)
        h.git(a, self.env, "branch", "local-only")
        changed = self.witness(repo=a)
        self.assertEqual(changed[:2], second[:2])
        self.assertNotEqual(changed[2], second[2])


if __name__ == "__main__":
    unittest.main()
