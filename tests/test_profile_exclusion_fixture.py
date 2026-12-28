"""Native Windows cooperative exclusion, never a production profile test."""
import os
import multiprocessing as mp
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "tools"))
from catalog_index import CatalogError
from profile_exclusion_fixture import (NAME, TIMEOUT, _finish, _fresh_probe, _holder,
                                       run_exclusion_fixture)
from profile_transaction import roots_guard


def _replace_fixture_stage(root):
    # This worker deliberately ignores the cooperative marker in a private fixture.
    root = pathlib.Path(root).resolve(strict=True)
    stage = root / "stage"
    stage.rename(root / "retained-stage")
    stage.mkdir()


@unittest.skipUnless(os.name == "nt", "requires native Windows")
class ExclusionFixtureTests(unittest.TestCase):
    def assert_observed(self, result, exit_kind):
        self.assertEqual(result["status"], "COOPERATIVE_EXCLUSION_FIXTURE_OBSERVED")
        self.assertEqual(result["contender"], "DENIED")
        self.assertEqual(result["repeat_contender"], "DENIED")
        self.assertEqual(result["independent_scope"], "ACQUIRED")
        self.assertEqual(result["after_exit"], "ACQUIRED")
        self.assertEqual(result["exit_kind"], exit_kind)
        self.assertTrue(result["marker_preserved"])
        self.assertEqual(result["noncooperating_write"], "OBSERVED")
        self.assertEqual(result["profile_exclusive_access"], "NOT_VERIFIED")
        self.assertFalse(result["apply_authorized"])

    def test_native_normal_release(self):
        self.assert_observed(run_exclusion_fixture(), "NORMAL")

    def test_native_forced_exit_release(self):
        self.assert_observed(run_exclusion_fixture(terminate=True), "PROCESS_KILLED")

    def test_native_same_volume_root_replacement_while_holder_lives(self):
        with tempfile.TemporaryDirectory(prefix="tessera-root-exclusion-") as folder:
            root = pathlib.Path(folder).resolve()
            files = tuple(root / name for name in ("profile", "stage", "backup", "logs"))
            locks = tuple(root / name for name in ("current", "lock-stage", "lock-backup", "lock-logs"))
            for path in files + locks:
                path.mkdir()
            (root / NAME).write_bytes(b"L")
            (files[1] / "marker").write_bytes(b"retained fixture")
            self.assertEqual(len({p.stat().st_dev for p in (root, *files, *locks)}), 1)
            stable = roots_guard(files, locks)
            stable()

            ctx = mp.get_context("spawn")
            ready, release = ctx.Event(), ctx.Event()
            holder = ctx.Process(target=_holder, args=(str(root), ready, release))
            holder.start()
            try:
                self.assertTrue(ready.wait(TIMEOUT) and holder.is_alive())
                self.assertEqual(_fresh_probe(ctx, root), "DENIED")
                replacement = ctx.Process(target=_replace_fixture_stage, args=(str(root),))
                replacement.start()
                try:
                    replacement.join(TIMEOUT)
                    self.assertEqual(replacement.exitcode, 0)
                finally:
                    _finish(replacement)
                self.assertTrue(holder.is_alive())
                self.assertEqual(_fresh_probe(ctx, root), "DENIED")
                with self.assertRaisesRegex(CatalogError, "TRANSACTION_ROOT_CHANGED"):
                    stable()
                self.assertEqual((root / "retained-stage" / "marker").read_bytes(), b"retained fixture")
                holder.kill()
                holder.join(TIMEOUT)
                self.assertFalse(holder.is_alive())
                self.assertNotEqual(holder.exitcode, 0)
                self.assertEqual(_fresh_probe(ctx, root), "ACQUIRED")
            finally:
                _finish(holder)
            self.assertEqual((root / NAME).read_bytes(), b"L")


if __name__ == "__main__":
    unittest.main()
