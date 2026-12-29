"""Offline tests for the exact path rules and Git tree inventory."""
import pathlib
import sys
import unittest
import tempfile
from unittest.mock import patch

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import check_gitleaks_paths as p
import check_gitleaks_history as h

A = "a" * 40


class PathRuleTests(unittest.TestCase):
    def test_path_scan_rejects_extra_file(self):
        with tempfile.TemporaryDirectory() as folder:
            def unexpected(args, **kwargs):
                target = pathlib.Path(args[2])
                (target.parent / "unexpected.json").write_bytes(b"synthetic")
                return None
            with patch.object(p.subprocess, "run", side_effect=unexpected):
                with self.assertRaisesRegex(p.InstallCheckError, "SOURCE_MUTATED"):
                    p.scan_rule(pathlib.Path("gitleaks"), pathlib.Path(folder), {},
                                "kubernetes-secret-yaml", b"fixture")

    def test_path_scan_rejects_changed_input(self):
        with tempfile.TemporaryDirectory() as folder:
            def unexpected(args, **kwargs):
                pathlib.Path(args[2]).write_bytes(b"changed")
                return None
            with patch.object(p.subprocess, "run", side_effect=unexpected):
                with self.assertRaisesRegex(p.InstallCheckError, "SOURCE_MUTATED"):
                    p.scan_rule(pathlib.Path("gitleaks"), pathlib.Path(folder), {},
                                "kubernetes-secret-yaml", b"fixture")

    def test_rules(self):
        for file, rule in (("a.PHP", "freemius-secret-key"),
                           ("a.hcl", "hashicorp-tf-password"),
                           ("a.zip.yaml", "kubernetes-secret-yaml"),
                           ("pkg/NuGet.config", "nuget-config-password"),
                           ("a.PFX", "pkcs12-file")):
            with self.subTest(file=file):
                self.assertEqual(p.matching(file), [rule])

    def test_nonmatching(self):
        self.assertEqual(p.matching("README.md"), [])
        self.assertEqual(p.matching("sample.yml.txt"), [])

    def test_tree_pair(self):
        raw = f"100644 blob {A}\told.yml\0".encode()
        self.assertEqual(p.tree_pairs(raw, {A: 15}), {("kubernetes-secret-yaml", A)})

    def test_pair_deduplicated(self):
        raw = f"100644 blob {A}\ta.yml\0" + f"100755 blob {A}\tb.yaml\0"
        self.assertEqual(len(p.tree_pairs(raw.encode(), {A: 15})), 1)

    def test_symlink_blocked(self):
        with self.assertRaisesRegex(p.InstallCheckError, "UNSUPPORTED"):
            p.tree_pairs(f"120000 blob {A}\told.yml\0".encode(), {A: 15})


    def test_path_inventory_above_single_shard_limit(self):
        # The observed integration failure had 2566 distinct reachable blobs.
        ids = [f"{i:040x}" for i in range(h.MAX_BLOBS + 6)]
        raw = "".join(f"{oid} blob 1\n" for oid in ids).encode("ascii")
        with self.assertRaisesRegex(p.InstallCheckError, "HISTORY_BLOB_COUNT_LIMIT"):
            h.blob_metadata(raw, set(ids))

        def bounded(repo, env, *, max_blobs):
            self.assertEqual(max_blobs, h.SHARDED_MAX_BLOBS)
            return h.blob_metadata(raw, set(ids), max_blobs=max_blobs)

        with patch.object(p, "history_inventory", side_effect=bounded):
            observed = p.path_history_inventory(pathlib.Path("fixture"), {})
        self.assertEqual(set(observed), set(ids))
        self.assertEqual(len(observed), h.MAX_BLOBS + 6)

    def test_path_inventory_preserves_full_bound_and_pair_limits(self):
        ids = [f"{i:040x}" for i in range(h.SHARDED_MAX_BLOBS + 1)]
        raw = "".join(f"{oid} blob 1\n" for oid in ids).encode("ascii")

        def bounded(repo, env, *, max_blobs):
            return h.blob_metadata(raw, set(ids), max_blobs=max_blobs)

        with patch.object(p, "history_inventory", side_effect=bounded):
            with self.assertRaisesRegex(p.InstallCheckError, "HISTORY_BLOB_COUNT_LIMIT"):
                p.path_history_inventory(pathlib.Path("fixture"), {})
        commit = "b" * 40
        trees = "".join(f"100644 blob {oid}\t{i}.yml\0"
                        for i, oid in enumerate(ids[:2049])).encode("ascii")
        with patch.object(p, "git", side_effect=[(commit + "\n").encode(), trees]):
            with self.assertRaisesRegex(p.InstallCheckError, "PATH_PAIR_LIMIT"):
                p.historical_pairs(pathlib.Path("fixture"), {}, dict.fromkeys(ids, 1))


if __name__ == "__main__":
    unittest.main()
