"""Offline object inventory validation; real history fixture runs in CI."""
import pathlib
import sys
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import check_gitleaks_history as h

A = "a" * 40
B = "b" * 40


class HistoryTests(unittest.TestCase):
    def test_limit_reasons_distinguish_size_and_total(self):
        with self.assertRaisesRegex(h.InstallCheckError, "HISTORY_BLOB_SIZE_LIMIT"):
            h.blob_metadata(f"{A} blob {h.MAX_FILE + 1}\n".encode(), {A})
        with mock.patch.object(h, "MAX_TOTAL", 4):
            with self.assertRaisesRegex(h.InstallCheckError, "HISTORY_TOTAL_BYTES_LIMIT"):
                h.blob_metadata(f"{A} blob 5\n".encode(), {A})

    def test_total_budget_boundary_without_allocating_blob_contents(self):
        count, remainder = divmod(h.MAX_TOTAL, h.MAX_FILE)
        sizes = [h.MAX_FILE] * count + ([remainder] if remainder else [])
        ids = [f"{i + 1:040x}" for i in range(len(sizes) + 1)]
        rows = [f"{oid} blob {size}\n" for oid, size in zip(ids, sizes)]
        self.assertEqual(sum(h.blob_metadata("".join(rows).encode(), set(ids[:-1]),
                                             max_blobs=h.SHARDED_MAX_BLOBS).values()), h.MAX_TOTAL)
        rows.append(f"{ids[-1]} blob 1\n")
        with self.assertRaisesRegex(h.InstallCheckError, "HISTORY_TOTAL_BYTES_LIMIT"):
            h.blob_metadata("".join(rows).encode(), set(ids), max_blobs=h.SHARDED_MAX_BLOBS)

    def test_inventory_accepts_growth_beyond_previous_budget(self):
        # Metadata only. Scanners must still inspect every accepted blob.
        size = h.MAX_FILE
        count = (160 * 1024 * 1024) // size + 1
        ids = [f"{i + 1:040x}" for i in range(count)]
        raw = "".join(f"{oid} blob {size}\n" for oid in ids).encode()
        self.assertGreater(sum(h.blob_metadata(raw, set(ids), max_blobs=h.SHARDED_MAX_BLOBS).values()),
                           160 * 1024 * 1024)

    def test_blob_and_commit(self):
        self.assertEqual(h.blob_metadata(f"{A} blob 5\n{B} commit 10\n".encode(), {A, B}), {A: 5})

    def test_inventory_blob_cap_exact_and_overflow(self):
        ids = [f"{i:040x}" for i in range(h.MAX_BLOBS + 1)]
        def raw(rows):
            return "".join(f"{oid} blob 1\n" for oid in rows).encode()
        self.assertEqual(len(h.blob_metadata(raw(ids[:-1]), set(ids[:-1]))), h.MAX_BLOBS)
        with self.assertRaisesRegex(h.InstallCheckError, "LIMIT"):
            h.blob_metadata(raw(ids), set(ids))

    def test_empty_blob(self):
        self.assertEqual(h.blob_metadata(f"{A} blob 0\n".encode(), {A}), {A: 0})

    def test_missing_object(self):
        with self.assertRaisesRegex(h.InstallCheckError, "MISSING"):
            h.blob_metadata(f"{A} missing\n".encode(), {A})

    def test_wrong_count(self):
        with self.assertRaisesRegex(h.InstallCheckError, "COUNT"):
            h.blob_metadata(f"{A} blob 5\n".encode(), {A, B})

    def test_duplicate(self):
        with self.assertRaisesRegex(h.InstallCheckError, "INVALID"):
            h.blob_metadata(f"{A} blob 5\n{A} blob 5\n".encode(), {A, B})

    def test_oversize(self):
        with self.assertRaisesRegex(h.InstallCheckError, "LIMIT"):
            h.blob_metadata(f"{A} blob {h.MAX_FILE + 1}\n".encode(), {A})

    def test_no_blobs(self):
        with self.assertRaisesRegex(h.InstallCheckError, "COVERAGE"):
            h.blob_metadata(f"{A} tree 1\n".encode(), {A})

    def review_with_clock(self, advance_at=None):
        clock = [0.0]
        calls = {"inventory": 0, "blob": 0, "scan": 0}

        def advance(stage):
            if advance_at == stage:
                clock[0] = float(h.MAX_SECONDS)

        def inventory(*args):
            calls["inventory"] += 1
            advance("inventory" if calls["inventory"] == 1 else "final_inventory")
            return {A: 1}

        def blob(*args):
            calls["blob"] += 1
            advance("blob")
            return [(A, 1, b"x")]

        def scan(*args):
            calls["scan"] += 1
            advance("scan")
            return {}, b"", b""

        with mock.patch.object(h.time, "monotonic", side_effect=lambda: clock[0]), \
                mock.patch.object(h, "inventory", side_effect=inventory), \
                mock.patch.object(h, "checked_blob_batch", side_effect=blob), \
                mock.patch.object(h, "scan", side_effect=scan):
            if advance_at:
                with self.assertRaisesRegex(h.InstallCheckError, "HISTORY_TIMEOUT"):
                    h.review(None, None, None, {})
                return calls
            result = h.review(None, None, None, {})
            self.assertEqual(result["distinct_blobs"], 1)
            self.assertEqual(result["bytes_scanned"], 1)
            self.assertEqual(result["findings"], 0)
            return calls

    def test_history_deadline_before_blob(self):
        self.assertEqual(self.review_with_clock("inventory"),
                         {"inventory": 1, "blob": 0, "scan": 0})

    def test_history_deadline_after_blob(self):
        self.assertEqual(self.review_with_clock("blob"),
                         {"inventory": 1, "blob": 1, "scan": 0})

    def test_history_deadline_after_last_scan(self):
        self.assertEqual(self.review_with_clock("scan"),
                         {"inventory": 1, "blob": 1, "scan": 1})

    def test_history_deadline_after_final_inventory(self):
        self.assertEqual(self.review_with_clock("final_inventory"),
                         {"inventory": 2, "blob": 1, "scan": 1})

    def test_history_full_coverage_within_deadline(self):
        self.assertEqual(self.review_with_clock(),
                         {"inventory": 2, "blob": 1, "scan": 1})

    def blob_frame(self, content, oid_length=40):
        oid = h.blob_oid(content, oid_length)
        return (oid, len(content)), f"{oid} blob {len(content)}\n".encode() + content + b"\n"

    def test_batch_empty_and_multiline_objects(self):
        a, raw_a = self.blob_frame(b"")
        b, raw_b = self.blob_frame(b"first\nsecond\n")
        self.assertEqual(h.parse_blob_batch(raw_a + raw_b, [a, b]),
                         [(a[0], a[1], b""), (b[0], b[1], b"first\nsecond\n")])

    def test_batch_sha256_identity(self):
        row, raw = self.blob_frame(b"fixture", 64)
        self.assertEqual(h.parse_blob_batch(raw, [row]), [(row[0], row[1], b"fixture")])

    def test_batch_malformed_or_truncated_rejected(self):
        row, raw = self.blob_frame(b"abc")
        for data, code in ((raw.replace(b"blob", b"tree", 1), "HEADER"),
                           (raw[:-1], "FRAME"), (raw + b"extra", "TRAILING"),
                           (raw.replace(b"abc\n", b"xyz\n"), "OID")):
            with self.subTest(code=code), self.assertRaisesRegex(h.InstallCheckError, code):
                h.parse_blob_batch(data, [row])

    def test_batch_duplicate_or_reordered_rejected(self):
        a, raw_a = self.blob_frame(b"abc")
        b, raw_b = self.blob_frame(b"xyz")
        with self.assertRaisesRegex(h.InstallCheckError, "INPUT"):
            h.parse_blob_batch(raw_a + raw_a, [a, a])
        with self.assertRaisesRegex(h.InstallCheckError, "HEADER"):
            h.parse_blob_batch(raw_b + raw_a, [a, b])

    def test_batch_binary_and_invalid_encoding_rejected(self):
        for content, code in ((b"a\0", "BINARY"), (b"\xff", "ENCODING")):
            row, raw = self.blob_frame(content)
            with self.subTest(code=code), self.assertRaisesRegex(h.InstallCheckError, code):
                h.parse_blob_batch(raw, [row])

    def test_batch_chunk_count_and_byte_bound(self):
        sizes = {f"{i:040x}": h.MAX_FILE for i in range(5)}
        self.assertEqual([len(b) for b in h.history_batches(sizes)], [2, 2, 1])
        empty = {f"{i:040x}": 0 for i in range(65)}
        self.assertEqual([len(b) for b in h.history_batches(empty)], [32, 32, 1])
        with self.assertRaisesRegex(h.InstallCheckError, "INPUT"):
            list(h.history_batches({A: h.MAX_FILE + 1}))

    def test_invalid_batch_refused_before_git(self):
        for batch in ([(A, 1), (A, 1)], [(A, h.MAX_FILE + 1)],
                      [(f"{i:040x}", h.MAX_FILE) for i in range(3)]):
            with self.subTest(batch_size=len(batch)), mock.patch.object(h, "git") as git:
                with self.assertRaisesRegex(h.InstallCheckError, "INPUT"):
                    h.checked_blob_batch(None, {}, batch)
                git.assert_not_called()

    def test_batch_real_git_matches_single_object_reads(self):
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            root = pathlib.Path(folder)
            env = h.fixture_env(root)
            h.git(root, env, "init", "-q")
            blobs = {}
            for content in (b"", b"abc\n", b"first\nsecond\n"):
                oid = h.git(root, env, "hash-object", "-w", "--stdin", data=content).strip().decode("ascii")
                blobs[oid] = len(content)
            batch = next(h.history_batches(blobs))
            actual = h.checked_blob_batch(root, env, batch)
            self.assertEqual(actual, [(oid, size, h.checked_blob(root, env, oid, size))
                                      for oid, size in batch])

    def test_batch_real_history_coverage_and_changed_inventory(self):
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            root = pathlib.Path(folder)
            env = h.fixture_env(root)
            h.git(root, env, "init", "-q", "-b", "main")
            for i in range(70):
                content = (b"fixture-marker\n" if i == 0 else b"") + f"entry {i}\n".encode()
                (root / f"{i:02}.txt").write_bytes(content)
            (root / "empty.txt").write_bytes(b"")
            h.git(root, env, "add", ".")
            h.git(root, env, "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                  "commit", "-qm", "initial")
            (root / "00.txt").write_bytes(b"clean\n")
            h.git(root, env, "add", ".")
            h.git(root, env, "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                  "commit", "-qm", "remove marker")
            blobs = h.inventory(root, env)
            expected = {oid: h.checked_blob(root, env, oid, size) for oid, size in blobs.items()}
            actual = {oid: content for batch in h.history_batches(blobs)
                      for oid, _, content in h.checked_blob_batch(root, env, batch)}
            self.assertEqual(actual, expected)

            def synthetic_scan(cli, temp, env, content):
                self.assertTrue(content)
                count = content.count(b"fixture-marker")
                return ({"synthetic-marker": count} if count else {}), b"", b""

            with mock.patch.object(h, "scan", side_effect=synthetic_scan):
                report = h.review(root, None, root, env)
                self.assertEqual(report["distinct_blobs"], 72)
                self.assertEqual(report["empty"], 1)
                self.assertEqual(report["scanned_nonempty"], 71)
                self.assertEqual(report["findings"], 1)
                self.assertEqual(report["bytes_scanned"], sum(blobs.values()))
                with mock.patch.object(h, "inventory", side_effect=[blobs, {}]):
                    with self.assertRaisesRegex(h.InstallCheckError, "REFS_CHANGED"):
                        h.review(root, None, root, env)

    def test_unexpected_object(self):
        with self.assertRaisesRegex(h.InstallCheckError, "INVALID"):
            h.blob_metadata(f"{B} blob 1\n".encode(), {A})


if __name__ == "__main__":
    unittest.main()
