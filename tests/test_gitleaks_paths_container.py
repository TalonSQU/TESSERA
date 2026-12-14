import collections
import io
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "tools"))
import gitleaks_frame as f
import check_gitleaks_paths_container as c
import check_gitleaks_paths as p
import check_gitleaks_container as transport


class PathsContainerTests(unittest.TestCase):
    def test_all_categories(self):
        records = [(n, b"x") for n in range(10)]
        stream = io.BytesIO()
        digest = f.encode(records, stream, mode="paths")
        self.assertEqual(f.decode(io.BytesIO(stream.getvalue()), mode="paths"), (records, digest))
        with self.assertRaises(ValueError):
            f.decode(io.BytesIO(stream.getvalue()))

    def test_empty_paths(self):
        stream = io.BytesIO()
        digest = f.encode([], stream, mode="paths")
        self.assertEqual(f.decode(io.BytesIO(stream.getvalue()), mode="paths"), ([], digest))
        self.assertEqual(list(c.batches([])), [[]])

    def test_bad_categories(self):
        for n in (-1, 10, True):
            with self.assertRaises(ValueError):
                f.encode([(n, b"x")], io.BytesIO(), mode="paths")

    def test_distinct_fixed_entrypoint(self):
        args = transport.args_for("fixture", pathlib.PurePosixPath("/tmp/stage"), mode="paths")
        self.assertIn("check_gitleaks_paths_container", args[-1])
        self.assertIn("--network=none", args)
        with self.assertRaises(RuntimeError):
            transport.args_for("fixture", pathlib.PurePosixPath("/tmp/stage"), mode="unknown")

    def test_staged_import_closure(self):
        # Exercise only the actual staged modules in a fresh isolated interpreter,
        # not imports from the host checkout. No Docker or scanner execution here.
        source = pathlib.Path(transport.__file__).resolve().parent
        for mode, entry in (("content", "check_gitleaks_container"),
                            ("paths", "check_gitleaks_paths_container")):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as folder:
                root = pathlib.Path(folder)
                for module in transport.modules_for(mode):
                    shutil.copyfile(source / module, root / module)
                code = ("import sys, importlib; sys.path.insert(0, sys.argv[1]); "
                        "importlib.import_module(sys.argv[2])")
                args = [sys.executable, "-I", "-B", "-c", code, str(root), entry]
                result = subprocess.run(args, cwd=root, capture_output=True, timeout=30)
                self.assertEqual(result.returncode, 0)
                if mode == "paths":
                    (root / "history_ref_witness.py").unlink()
                    result = subprocess.run(args, cwd=root, capture_output=True, timeout=30)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn(b"history_ref_witness", result.stderr)
        self.assertNotIn("history_ref_witness.py", transport.modules_for("content"))

    def test_batch_limits(self):
        with mock.patch.object(c, "BATCH_COUNT", 3), mock.patch.object(c, "BATCH_BYTES", 4):
            self.assertEqual([len(x) for x in c.batches([(0, b"xx")] * 7)], [2, 2, 2, 1])
        with mock.patch.object(c, "MAX_TARGETS", 1), self.assertRaises(RuntimeError):
            list(c.batches([(0, b"x")] * 2))

    def test_report(self):
        report = {"digest": "d", "version": c.VERSION, "negative_fixtures": 5,
                  "fixture_top_level_entries_unchanged": "PASS",
                  "results": c.rows(collections.Counter({2: 1}), collections.Counter({2: 1}))}
        coverage, counts = c.validate(report, [(2, b"x")], "d")
        self.assertEqual(coverage[2], counts[2])
        self.assertEqual(len(report["results"]), 10)
        for change in ({"digest": "wrong"}, {"results": report["results"][:-1]},
                       {"results": report["results"][::-1]}, {"negative_fixtures": 0}):
            with self.assertRaises(RuntimeError):
                c.validate({**report, **change}, [(2, b"x")], "d")
        report["results"][0]["findings"] = 1
        with self.assertRaises(RuntimeError):
            c.validate(report, [(2, b"x")], "d")

    def test_short_write(self):
        class Short(io.BytesIO):
            def write(self, data):
                return max(0, len(data) - 1)
        with self.assertRaisesRegex(ValueError, "SHORT_WRITE"):
            f.encode([(0, b"x")], Short(), mode="paths")

    def test_snapshot_changes(self):
        a = c.path_snapshot({"x": b"a"}, {"oid": 1}, {("rule", "oid")}, 1)
        self.assertNotEqual(a, c.path_snapshot({"x": b"b"}, {"oid": 1}, {("rule", "oid")}, 1))
        self.assertNotEqual(a, c.path_snapshot({"x": b"a"}, {"oid": 1}, set(), 1))


    def test_path_inventory_shared_with_host(self):
        self.assertIs(c.path_history_inventory, p.path_history_inventory)


if __name__ == "__main__":
    unittest.main()
