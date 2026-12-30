"""Deterministic full-history shards; no change to default CI enforcement."""
import json
import contextlib
import io
import pathlib
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "tools"))
import check_gitleaks_history as h
import check_gitleaks_history_container as c
import check_gitleaks_history_shards as a


class HistoryShardTests(unittest.TestCase):
    def setUp(self):
        self.blobs = {f"{i:040x}": i for i in range(7)}
        self.head = "f" * 40
        self.refs = "c" * 64

    def receipt(self, index, shard_count=2):
        part, context = h.shard_context(self.blobs, index, self.head, self.refs, shard_count=shard_count)
        empty = sum(v == 0 for v in part.values())
        return {"execution": "PASS", "scope": "HISTORY_SHARD_DOCKER_ONLY",
                "shard": context, "by_rule": [{"rule": "synthetic-rule", "count": index + 1}],
                "version": h.VERSION, "distinct_blobs": len(part), "empty": empty,
                "scanned_nonempty": len(part) - empty, "bytes_scanned": sum(part.values()),
                "findings": index + 1, "verdict": "FINDINGS", "batches": 1,
                "container_workers": 1, **dict.fromkeys(a.CONTROLS, "PASS"),
                "path_specific_rules": "NOT_RUN", "unreachable_objects": "NOT_SCANNED",
                "remote_unfetched_refs": "NOT_SCANNED", "elapsed_seconds": 1.0,
                "host_elapsed_seconds": 2.0}

    def baseline(self, result):
        history = {key: result[key] for key in (*a.COUNTS, "findings", "verdict",
                                                "by_rule", "snapshot_sha256")}
        history["elapsed_seconds"] = 4
        host = {"execution": "PASS", "version": h.VERSION,
                "scope": "DISTINCT_REACHABLE_UTF8_BLOBS_LOCAL_REFS_AND_HEAD",
                "removed_marker_fixture": "PASS", "history": history}
        isolated = {key: result[key] for key in (*a.COUNTS, "findings", "verdict", *a.CONTROLS)}
        isolated.update(execution="PASS", version=h.VERSION, elapsed_seconds=5,
                        scope="DISTINCT_REACHABLE_UTF8_BLOBS_DOCKER")
        return host, isolated

    def test_witness_diagnostics_do_not_expose_receipt_values(self):
        receipts = [self.receipt(0), self.receipt(1)]
        receipts[0]["shard"]["refs_sha256"] = "private-value"
        receipts[0]["shard"]["unexpected-private-key"] = "private-value"
        output = io.StringIO()
        with contextlib.redirect_stderr(output):
            with self.assertRaisesRegex(Exception, "HISTORY_SHARD_WITNESS"):
                a.aggregate(self.blobs, self.head, self.refs, receipts)
        self.assertIn("refs_sha256", output.getvalue())
        self.assertIn("unexpected_fields", output.getvalue())
        self.assertNotIn("private", output.getvalue())

    def test_pilot_full_baseline_and_shard_measurements(self):
        result = a.aggregate(self.blobs, self.head, self.refs, [self.receipt(0), self.receipt(1)])
        host, isolated = self.baseline(result)
        compare = a.compare_baseline(result, host, isolated)
        self.assertEqual(compare["baseline_parity"], "PASS")
        self.assertEqual(compare["baseline_combined_seconds"], 9)
        self.assertEqual(result["max_combined_shard_seconds"], 3)
        self.assertEqual(result["sum_combined_shard_seconds"], 6)

    def test_pilot_rejects_mixed_snapshot_and_rule_totals(self):
        result = a.aggregate(self.blobs, self.head, self.refs, [self.receipt(0), self.receipt(1)])
        host, isolated = self.baseline(result)
        for key, value in (("snapshot_sha256", "0" * 64), ("by_rule", []),
                           ("distinct_blobs", 1), ("elapsed_seconds", h.MAX_SECONDS)):
            bad = {**host, "history": {**host["history"], key: value}}
            with self.subTest(key=key), self.assertRaises(h.InstallCheckError):
                a.compare_baseline(result, bad, isolated)
        with self.assertRaises(h.InstallCheckError):
            a.compare_baseline(result, host, {**isolated, "scope": "HISTORY_SHARD_DOCKER_ONLY"})

    def test_pilot_rejects_incomplete_baseline_inputs(self):
        with self.assertRaisesRegex(h.InstallCheckError, "BASELINE_INPUT"):
            a.accept(pathlib.Path("unused"), [None, None], self.head,
                     baseline_host=pathlib.Path("unused"))

    def test_partition_covers_all_and_balances_count(self):
        p, q = (h.partition(self.blobs, i) for i in range(h.SHARD_COUNT))
        self.assertFalse(set(p) & set(q))
        self.assertEqual({**p, **q}, self.blobs)
        self.assertEqual(abs(len(p) - len(q)), 1)
        self.assertEqual(p, h.partition(dict(reversed(list(self.blobs.items()))), 0))

    def test_four_shards_cover_full_inventory_and_reject_mixed_receipts(self):
        parts = [h.partition(self.blobs, i, shard_count=4) for i in range(4)]
        self.assertEqual(sum(map(len, parts)), len(self.blobs))
        self.assertEqual({k: v for part in parts for k, v in part.items()}, self.blobs)
        receipts = [self.receipt(i, 4) for i in range(4)]
        result = a.aggregate(self.blobs, self.head, self.refs, receipts, shard_count=4)
        self.assertEqual((result["shards"], result["distinct_blobs"]), (4, len(self.blobs)))
        for bad in (receipts[:-1], [*receipts[:3], receipts[0]],
                    [*receipts[:3], self.receipt(1, 2)]):
            with self.assertRaises(h.InstallCheckError):
                a.aggregate(self.blobs, self.head, self.refs, bad, shard_count=4)
        with self.assertRaises(h.InstallCheckError):
            a.aggregate(self.blobs, self.head, self.refs, receipts)

    def test_four_shards_cover_bounded_global_capacity(self):
        full = {f"{i:040x}": 1 for i in range(h.SHARDED_MAX_BLOBS)}
        self.assertEqual([len(h.partition(full, i, shard_count=4)) for i in range(4)],
                         [h.SHARDED_MAX_BLOBS // 4] * 4)
        with self.assertRaises(h.InstallCheckError):
            h.partition({**full, "f" * 40: 1}, 0, shard_count=4)
        for count in (True, 0, 3, 5):
            with self.assertRaises(h.InstallCheckError):
                h.partition(self.blobs, 0, shard_count=count)

    def test_partition_capacity_and_unchanged_default_limit(self):
        blobs = {f"{i:040x}": 1 for i in range(h.SHARDED_MAX_BLOBS)}
        raw = "".join(f"{oid} blob {size}\n" for oid, size in blobs.items()).encode()
        with self.assertRaisesRegex(h.InstallCheckError, "LIMIT"):
            h.blob_metadata(raw, set(blobs))
        full = h.blob_metadata(raw, set(blobs), max_blobs=h.SHARDED_MAX_BLOBS)
        self.assertEqual(full, blobs)
        legacy = dict(list(full.items())[:h.SHARD_COUNT * h.MAX_BLOBS])
        self.assertTrue(all(len(h.partition(legacy, i)) == h.MAX_BLOBS
                            for i in range(h.SHARD_COUNT)))
        with self.assertRaisesRegex(h.InstallCheckError, "SHARD_COUNT"):
            h.partition(full, 0, shard_count=h.SHARD_COUNT)
        extra = {**blobs, "f" * 40: 1}
        with self.assertRaisesRegex(h.InstallCheckError, "SHARD_COUNT"):
            h.partition(extra, 0)
        with self.assertRaisesRegex(h.InstallCheckError, "BLOB_BUDGET"):
            h.blob_metadata(raw, set(blobs), max_blobs=h.SHARDED_MAX_BLOBS + 1)

    def test_partition_global_byte_limit_and_invalid_inputs(self):
        big = {f"{i:040x}": h.MAX_FILE for i in range(h.MAX_TOTAL // h.MAX_FILE + 1)}
        with self.assertRaisesRegex(h.InstallCheckError, "SHARD_BYTES"):
            h.partition(big, 0)
        for index in (-1, 2, True):
            with self.assertRaisesRegex(h.InstallCheckError, "SHARD_INDEX"):
                h.partition(self.blobs, index)
        for bad in ({"invalid": 2, "a" * 40: 1},
                    {"a" * 40: True, "b" * 40: 1},
                    {"a" * 40: 1}):
            with self.assertRaises(h.InstallCheckError):
                h.partition(bad, 0)

    def test_aggregate_requires_both_and_sums_counts(self):
        result = a.aggregate(self.blobs, self.head, self.refs, [self.receipt(1), self.receipt(0)])
        self.assertEqual(result["distinct_blobs"], len(self.blobs))
        self.assertEqual(result["empty"], 1)
        self.assertEqual(result["bytes_scanned"], sum(self.blobs.values()))
        self.assertEqual(result["findings"], 3)
        self.assertEqual(result["verdict"], "FINDINGS")
        self.assertEqual(result["snapshot_sha256"], h.history_snapshot(self.blobs))
        self.assertEqual(result["shards"], 2)

    def test_aggregate_missing_duplicate_or_default_scope_refused(self):
        for reports in ([self.receipt(0)], [self.receipt(0), self.receipt(0)],
                        [self.receipt(0), {**self.receipt(1),
                                          "scope": "DISTINCT_REACHABLE_UTF8_BLOBS_DOCKER"}]):
            with self.assertRaises(h.InstallCheckError):
                a.aggregate(self.blobs, self.head, self.refs, reports)

    def test_aggregate_mixed_inventory_head_and_bad_counts_refused(self):
        for key, value in (("head", "e" * 40), ("full_snapshot_sha256", "0" * 64),
                           ("shard_snapshot_sha256", "0" * 64), ("refs_sha256", "0" * 64),
                           ("schema_version", 1), ("count", True)):
            bad = self.receipt(1)
            bad["shard"][key] = value
            with self.subTest(key=key), self.assertRaisesRegex(h.InstallCheckError, "WITNESS"):
                a.aggregate(self.blobs, self.head, self.refs, [self.receipt(0), bad])
        for key, value in (("distinct_blobs", 0), ("bytes_scanned", 0), ("empty", True),
                           ("host_parity", "FAIL"), ("findings", 0), ("batches", 2),
                           ("elapsed_seconds", float("nan")), ("elapsed_seconds", 10 ** 400),
                           ("elapsed_seconds", c.DEADLINE)):
            bad = {**self.receipt(1), key: value}
            with self.subTest(key=key), self.assertRaises(h.InstallCheckError):
                a.aggregate(self.blobs, self.head, self.refs, [self.receipt(0), bad])

    def test_aggregate_rejects_duplicate_rules_and_unknown_fields(self):
        for bad in ({**self.receipt(1), "by_rule": self.receipt(1)["by_rule"] * 2},
                    {**self.receipt(1), "private": "fixture"}):
            with self.assertRaises(h.InstallCheckError):
                a.aggregate(self.blobs, self.head, self.refs, [self.receipt(0), bad])

    def test_report_reader_rejects_duplicate_key_and_wrong_prefix(self):
        with tempfile.TemporaryDirectory() as folder:
            path = pathlib.Path(folder) / "report"
            path.write_bytes(a.PREFIX + json.dumps(self.receipt(0)).encode() + b"\n")
            self.assertEqual(a.read_report(path), self.receipt(0))
            for data in (a.PREFIX + b'{"a":1,"a":2}\n',
                         b"GITLEAKS_HISTORY_CONTAINER_PASS: {}\n",
                         a.PREFIX + b"{}\n{}\n"):
                path.write_bytes(data)
                with self.assertRaises(h.InstallCheckError):
                    a.read_report(path)

    def test_host_shard_report_cannot_be_used_for_other_shard_or_default(self):
        part, context = h.shard_context(self.blobs, 0, self.head, self.refs)
        host = {"execution": "PASS", "version": h.VERSION, "scope": "HISTORY_SHARD_HOST_ONLY",
                "removed_marker_fixture": "PASS",
                "history": {"shard": context, "snapshot_sha256": h.history_snapshot(part)}}
        with tempfile.TemporaryDirectory() as folder:
            path = pathlib.Path(folder) / "host"
            path.write_bytes(b"GITLEAKS_HISTORY_SHARD_HOST_PASS: " +
                             json.dumps(host).encode() + b"\n")
            self.assertEqual(c.read_host(path, part, context), host["history"])
            with self.assertRaises(h.InstallCheckError):
                c.read_host(path, part)
            other, other_context = h.shard_context(self.blobs, 1, self.head, self.refs)
            with self.assertRaises(h.InstallCheckError):
                c.read_host(path, other, other_context)

    def test_actual_git_shard_reviews_equal_full_host_scan(self):
        with tempfile.TemporaryDirectory() as folder:
            root = pathlib.Path(folder)
            env = h.fixture_env(root)
            h.git(root, env, "init", "-q", "-b", "main")
            for i in range(9):
                (root / f"{i}.txt").write_bytes(f"fixture {i}\n".encode())
            h.git(root, env, "add", ".")
            h.git(root, env, "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                  "commit", "-qm", "fixture")
            def scan(cli, temp, env, data):
                return ({"synthetic-rule": 1} if b"fixture 3" in data else {}), b"", b""
            with mock.patch.object(h, "scan", side_effect=scan):
                full = h.review(root, None, root, env)
                shards = [h.review(root, None, root, env, shard_index=i) for i in range(2)]
            for key in (*a.COUNTS, "findings"):
                self.assertEqual(sum(r[key] for r in shards), full[key])
            self.assertTrue(all(r["shard"]["full_snapshot_sha256"] == full["snapshot_sha256"]
                                for r in shards))

    def test_accept_real_git_reobserves_complete_inventory_and_exact_head(self):
        with tempfile.TemporaryDirectory() as folder:
            root = pathlib.Path(folder)
            env = h.fixture_env(root)
            h.git(root, env, "init", "-q", "-b", "main")
            for i in range(5):
                (root / f"{i}.txt").write_bytes(f"fixture {i}\n".encode())
            h.git(root, env, "add", ".")
            h.git(root, env, "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                  "commit", "-qm", "fixture")
            self.head, self.blobs, self.refs = h.capture_sharded_inventory(root, env)
            paths = [root / f"report-{i}" for i in range(h.SHARD_COUNT)]
            for i, path in enumerate(paths):
                path.write_bytes(a.PREFIX + json.dumps(self.receipt(i)).encode() + b"\n")
            result = a.accept(root, paths, self.head)
            self.assertEqual(result["distinct_blobs"], len(self.blobs))
            self.assertEqual(result["refs_sha256"], self.refs)
            h.git(root, env, "branch", "same-content")
            self.assertEqual(h.inventory(root, env), self.blobs)
            with self.assertRaisesRegex(h.InstallCheckError, "SHARD_WITNESS"):
                a.accept(root, paths, self.head)
            h.git(root, env, "branch", "-D", "same-content")
            self.assertEqual(a.accept(root, paths, self.head), result)
            with self.assertRaisesRegex(h.InstallCheckError, "SHARD_HEAD"):
                a.accept(root, paths, "0" * 40)
            (root / "new.txt").write_bytes(b"fixture extra")
            h.git(root, env, "add", "new.txt")
            h.git(root, env, "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                  "commit", "-qm", "changed")
            changed = h.git(root, env, "rev-parse", "HEAD").strip().decode("ascii")
            with self.assertRaisesRegex(h.InstallCheckError, "SHARD_WITNESS"):
                a.accept(root, paths, changed)

    def test_accept_refuses_inventory_change_after_aggregation(self):
        with tempfile.TemporaryDirectory() as folder:
            root = pathlib.Path(folder)
            with mock.patch.object(a, "capture_sharded_inventory", side_effect=[
                    (self.head, self.blobs, self.refs), (self.head, {}, self.refs)]), \
                    mock.patch.object(a, "read_report", side_effect=[self.receipt(0), self.receipt(1)]):
                with self.assertRaisesRegex(h.InstallCheckError, "SHARD_REFS_CHANGED"):
                    a.accept(root, [root / "r0", root / "r1"], self.head)

    def test_host_shard_strict_context_types(self):
        part, context = h.shard_context(self.blobs, 0, self.head, self.refs)
        host = {"execution": "PASS", "version": h.VERSION, "scope": "HISTORY_SHARD_HOST_ONLY",
                "removed_marker_fixture": "PASS",
                "history": {"shard": {**context, "index": False},
                            "snapshot_sha256": h.history_snapshot(part)}}
        with tempfile.TemporaryDirectory() as folder:
            path = pathlib.Path(folder) / "host"
            path.write_bytes(b"GITLEAKS_HISTORY_SHARD_HOST_PASS: " +
                             json.dumps(host).encode() + b"\n")
            with self.assertRaisesRegex(h.InstallCheckError, "SNAPSHOT"):
                c.read_host(path, part, context)

    def test_shard_review_refuses_full_inventory_change(self):
        part, context = h.shard_context(self.blobs, 0, self.head, self.refs)
        with mock.patch.object(h, "scoped_inventory", side_effect=[
                (part, context), (part, {**context, "refs_sha256": "0" * 64})]), \
                mock.patch.object(h, "checked_blob_batch",
                                  side_effect=lambda r, e, batch: [(oid, n, b"x" * n) for oid, n in batch]), \
                mock.patch.object(h, "scan", return_value=({}, b"", b"")):
            with self.assertRaisesRegex(h.InstallCheckError, "REFS_CHANGED"):
                h.review(None, None, None, {}, shard_index=0)


if __name__ == "__main__":
    unittest.main()

