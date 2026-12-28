"""Batch application, resume and preflight failures in disposable roots."""
import os
import multiprocessing as mp
import pathlib
import shutil
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "tools"))
import profile_batch_apply as a
import profile_advance as forward
import profile_transaction as transaction
import profile_lock as lock
from profile_journal import append, scan
from profile_move import move_verified
from profile_transaction_fixture import fingerprint
from catalog_index import CatalogError, REPO

TIMEOUT = 30


def _interrupt_after_forward_lock_move(files, locks, plan, before, after, ready, hold):
    original = lock.move

    def move(source, destination, expected):
        original(source, destination, expected)
        if source == locks[0] and destination == locks[2]:
            ready.set()
            hold.wait(TIMEOUT * 2)
            raise RuntimeError("fixture worker was not terminated")

    with mock.patch.object(lock, "move", side_effect=move):
        transaction.apply(files, locks, plan, before, after)


def _interrupt_after_first_forward_swap(files, locks, plan, before, after, ready, hold):
    original = forward.move_verified

    def move(source, destination, name, expected):
        original(source, destination, name, expected)
        if source == files[1] and destination == files[0] and name == "alpha":
            ready.set()
            hold.wait(TIMEOUT * 2)
            raise RuntimeError("fixture worker was not terminated")

    with mock.patch.object(forward, "move_verified", side_effect=move):
        transaction.apply(files, locks, plan, before, after)


def _observe_forward_in_fresh_process(files, locks, plan, before, after, sender):
    try:
        sender.send(transaction.observe_forward_recovery(files, locks, plan, before, after))
    finally:
        sender.close()


def _stop_fixture_process(child):
    if child.is_alive():
        child.kill()
        child.join(TIMEOUT)
    if child.is_alive():
        raise RuntimeError("fixture child did not exit")
    child.close()


@unittest.skipUnless(os.name == "nt" or sys.platform == "linux", "unsupported platform")
class BatchApplyTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = pathlib.Path(temp.name).resolve()
        self.profile, self.stage, self.backup, self.log = [root / n for n in ("profile", "stage", "backup", "log")]
        for p in (self.profile, self.stage, self.backup, self.log):
            p.mkdir()
        self.records, self.skipped, self.pins = [], [], []
        for name in ("alpha", "beta", "gamma"):
            new = self.make(self.stage, name, "0.0.2")
            old = (None, None)
            if name == "alpha":
                old = self.make(self.profile, name, "0.0.1")
            if name == "gamma":
                shutil.copytree(self.stage / name, self.profile / name)
                self.skipped.append({"id": name, "version": new[0], "sha256": new[1]})
            else:
                self.records.append({"schema_version": 1, "repository": REPO, "id": name,
                    "operation": "update" if old[0] else "install", "phase": "PREPARED",
                    "old_version": old[0], "old_sha256": old[1],
                    "new_version": new[0], "new_sha256": new[1]})
                for k in a.LOGS:
                    (self.log / name / k).mkdir(parents=True)
            self.pins.append({"id": name, "version": new[0], "stage_sha256": new[1],
                              "raw_sha256": "a"*64, "tree": "b"*40,
                              "commit": "c"*40, "tag_object": "d"*40,
                              "ref": "refs/tags/" + name + "/v" + new[0]})
        self.plan = {"status": "BATCH_PREFLIGHT_OBSERVED", "apply_authorized": False,
                     "operation": "update", "selection": "ALL", "selected_count": 3,
                     "records": self.records, "skipped": self.skipped, "pins": self.pins}
        other = self.profile / "other"
        other.mkdir()
        (other / "marker").write_bytes(b"untouched")

    def make(self, root, name, ver):
        p = root / name
        p.mkdir()
        (p / "VERSION").write_bytes((ver + "\n").encode())
        (p / "SKILL.md").write_bytes(ver.encode())
        return fingerprint(p)

    def execute(self):
        return a.execute(self.profile, self.stage, self.backup, self.log, self.plan)

    def transaction_inputs(self):
        files = (self.profile, self.stage, self.backup, self.log)
        locks = tuple(self.profile.parent / name for name in
                      ("current-lock", "staged-lock", "backup-lock", "lock-journal"))
        for path in locks:
            path.mkdir()
        self.assertEqual(len({p.stat().st_dev for p in (*files, *locks)}), 1)

        def entry(pin):
            return {"source": REPO, "sourceType": "github",
                    "sourceUrl": "https://github.com/" + REPO + ".git",
                    "skillPath": "skills/" + pin["id"] + "/SKILL.md",
                    "skillFolderHash": pin["tree"], "pinnedRef": pin["ref"],
                    "installedAt": "fixture", "updatedAt": "fixture"}

        pins = {p["id"]: p for p in self.pins}
        old_alpha = {**pins["alpha"], "tree": "e" * 40, "ref": "refs/tags/alpha/v0.0.1"}
        before = lock.encoded({"version": 3, "skills": {
            "alpha": entry(old_alpha), "gamma": entry(pins["gamma"])}})
        after = lock.encoded({"version": 3, "skills": {n: entry(p) for n, p in pins.items()}})
        (locks[0] / lock.NAME).write_bytes(before)
        return files, locks, before, after

    def test_forward_lock_move_process_kill_and_explicit_resume(self):
        files, locks, before, after = self.transaction_inputs()
        ctx = mp.get_context("spawn")
        ready, hold = ctx.Event(), ctx.Event()
        child = ctx.Process(target=_interrupt_after_forward_lock_move,
                            args=(files, locks, self.plan, before, after, ready, hold))
        child.start()
        try:
            self.assertTrue(ready.wait(TIMEOUT) and child.is_alive())
            child.kill()
            child.join(TIMEOUT)
            self.assertFalse(child.is_alive())
            self.assertNotEqual(child.exitcode, 0)
        finally:
            _stop_fixture_process(child)

        self.assertIsNone(lock.observed(locks[0]))
        self.assertEqual(lock.observed(locks[1]), after)
        self.assertEqual(lock.observed(locks[2]), before)
        def snapshot_files():
            return {p: (p.read_bytes(), p.stat().st_ino) for root in files
                    for p in root.rglob("*") if p.is_file()}
        saved = snapshot_files()
        receiver, sender = ctx.Pipe(duplex=False)
        observer = ctx.Process(target=_observe_forward_in_fresh_process,
                               args=(files, locks, self.plan, before, after, sender))
        observer.start()
        sender.close()
        try:
            self.assertTrue(receiver.poll(TIMEOUT))
            observed = receiver.recv()
            observer.join(TIMEOUT)
            self.assertEqual(observer.exitcode, 0)
        finally:
            receiver.close()
            _stop_fixture_process(observer)
        self.assertEqual(observed["lock_phase"], "MOVED")
        self.assertFalse(observed["apply_authorized"])
        self.assertFalse(observed["snapshot_atomic"])
        self.assertEqual(snapshot_files(), saved)
        with mock.patch.object(a, "advance", wraps=a.advance) as advance:
            result = transaction.apply(files, locks, self.plan, before, after)
        advance.assert_not_called()
        self.assertEqual(result["lockfile"], "LOCK_APPLIED")
        self.assertEqual(lock.observed(locks[0]), after)
        self.assertIsNone(lock.observed(locks[1]))
        self.assertEqual(lock.observed(locks[2]), before)
        self.assertEqual(snapshot_files(), saved)
        self.assertEqual((self.profile / "other" / "marker").read_bytes(), b"untouched")

    def test_forward_file_swap_process_kill_and_explicit_resume(self):
        files, locks, before, after = self.transaction_inputs()
        ctx = mp.get_context("spawn")
        ready, hold = ctx.Event(), ctx.Event()
        child = ctx.Process(target=_interrupt_after_first_forward_swap,
                            args=(files, locks, self.plan, before, after, ready, hold))
        child.start()
        try:
            self.assertTrue(ready.wait(TIMEOUT) and child.is_alive())
            child.kill()
            child.join(TIMEOUT)
            self.assertFalse(child.is_alive())
            self.assertNotEqual(child.exitcode, 0)
        finally:
            _stop_fixture_process(child)

        self.assertEqual(lock.observed(locks[0]), before)
        self.assertEqual(lock.observed(locks[1]), after)
        self.assertEqual(scan(self.log / "alpha" / "forward")[-1]["phase"], "OLD_MOVED")
        self.assertEqual((self.profile / "alpha" / "VERSION").read_bytes(), b"0.0.2\n")
        self.assertEqual((self.backup / "alpha" / "VERSION").read_bytes(), b"0.0.1\n")
        self.assertFalse((self.profile / "beta").exists())
        saved = [(p, p.stat().st_ino) for p in (self.profile / "alpha", self.backup / "alpha")]
        receiver, sender = ctx.Pipe(duplex=False)
        observer = ctx.Process(target=_observe_forward_in_fresh_process,
                               args=(files, locks, self.plan, before, after, sender))
        observer.start()
        sender.close()
        try:
            self.assertTrue(receiver.poll(TIMEOUT))
            observed = receiver.recv()
            observer.join(TIMEOUT)
            self.assertEqual(observer.exitcode, 0)
        finally:
            receiver.close()
            _stop_fixture_process(observer)
        self.assertEqual(observed["lock_phase"], "PREPARED")
        self.assertEqual(observed["pending"], ["alpha", "beta"])
        self.assertEqual([(r["journal_phase"], r["state"]) for r in observed["observations"]],
                         [("OLD_MOVED", "NEW_PRESENT_OLD_RETAINED"), ("ABSENT", "NOT_STARTED")])
        self.assertFalse(observed["apply_authorized"])
        self.assertFalse(observed["snapshot_atomic"])
        with mock.patch.object(forward, "move_verified", wraps=forward.move_verified) as move:
            result = transaction.apply(files, locks, self.plan, before, after)
        self.assertEqual([call.args[2] for call in move.call_args_list], ["beta"])
        self.assertEqual(result["lockfile"], "LOCK_APPLIED")
        self.assertEqual(lock.observed(locks[0]), after)
        self.assertEqual(lock.observed(locks[2]), before)
        self.assertEqual([(p, p.stat().st_ino) for p, _ in saved], saved)
        self.assertEqual((self.profile / "other" / "marker").read_bytes(), b"untouched")

    def check_initial(self):
        self.assertFalse((self.log / a.RECEIPT).exists())
        self.assertFalse((self.profile / "beta").exists())
        self.assertEqual((self.profile / "alpha" / "VERSION").read_bytes(), b"0.0.1\n")

    def test_mixed_batch_and_repeat(self):
        result = self.execute()
        self.assertEqual(result["completed"], ["alpha", "beta"])
        self.assertEqual(result["skipped"], ["gamma"])
        self.assertFalse(result["atomic_batch"])
        self.assertEqual((self.backup / "alpha" / "VERSION").read_bytes(), b"0.0.1\n")
        self.assertEqual((self.profile / "other" / "marker").read_bytes(), b"untouched")
        with mock.patch.object(a, "advance") as advance:
            self.execute()
            advance.assert_not_called()

    def test_later_conflict_blocks_every_write(self):
        (self.stage / "beta" / "SKILL.md").write_bytes(b"changed")
        with self.assertRaisesRegex(CatalogError, "BATCH_LAYOUT"):
            self.execute()
        self.check_initial()

    def test_skip_changed_blocks_every_write(self):
        (self.profile / "gamma" / "SKILL.md").write_bytes(b"changed")
        with self.assertRaisesRegex(CatalogError, "BATCH_SKIPPED_CHANGED"):
            self.execute()
        self.check_initial()

    def test_resume_after_second_skill_interrupted(self):
        real = a.advance
        def fail(*args):
            record = args[-1]
            if record["id"] == "beta":
                append(args[3], record)
                move_verified(self.stage, self.profile, "beta",
                              (record["new_version"], record["new_sha256"]))
                raise OSError("fixture interruption")
            return real(*args)
        with mock.patch.object(a, "advance", side_effect=fail):
            with self.assertRaises(OSError):
                self.execute()
        self.assertEqual(scan(self.log / "alpha" / "forward")[-1]["phase"], "VERIFIED")
        with mock.patch.object(a, "advance", wraps=real) as resume:
            self.execute()
            self.assertEqual([x.args[-1]["id"] for x in resume.call_args_list], ["beta"])

    def test_receipt_mismatch_blocks(self):
        self.execute()
        self.plan["pins"][0]["commit"] = "e"*40
        with self.assertRaisesRegex(CatalogError, "BATCH_RECEIPT_MISMATCH"):
            self.execute()

    def test_existing_journal_without_receipt_blocks(self):
        append(self.log / "alpha" / "forward", self.records[0])
        with self.assertRaisesRegex(CatalogError, "BATCH_MISSING_RECEIPT"):
            self.execute()
        self.check_initial()

    def test_out_of_order_history_blocks(self):
        _, raw = a.manifest(self.plan)
        a.write_receipt(self.log / a.RECEIPT, raw)
        append(self.log / "beta" / "forward", self.records[1])
        with self.assertRaisesRegex(CatalogError, "BATCH_ORDER"):
            self.execute()
        self.assertFalse((self.profile / "beta").exists())

    def test_receipt_partial_blocks(self):
        (self.log / a.RECEIPT).write_bytes(b"{")
        with self.assertRaisesRegex(CatalogError, "BATCH_RECEIPT_MISMATCH"):
            self.execute()
        self.assertEqual((self.log / a.RECEIPT).read_bytes(), b"{")

    def test_duplicate_record_blocks(self):
        self.records.append(dict(self.records[0]))
        with self.assertRaisesRegex(CatalogError, "BATCH_NAME"):
            self.execute()
        self.check_initial()

    def test_wrong_pin_blocks(self):
        self.plan["pins"][0]["stage_sha256"] = "e"*64
        with self.assertRaisesRegex(CatalogError, "BATCH_PIN"):
            self.execute()
        self.check_initial()


    def recovery_fixture(self):
        roots = tuple(self.log.parent / n for n in ("lock-current", "lock-stage", "lock-backup", "lock-journal"))
        for path in roots:
            path.mkdir()
        before = lock.encoded({"version": 3, "skills": {}, "dismissed": {"old": True}})
        after = lock.encoded({"version": 3, "skills": {}, "dismissed": {"new": True}})
        (roots[0] / lock.NAME).write_bytes(before)
        return roots, before, after

    def observe_recovery(self, roots, before, after):
        return transaction.observe_forward_recovery(
            (self.profile, self.stage, self.backup, self.log),
            roots, self.plan, before, after)

    def test_forward_recovery_initial_is_read_only(self):
        roots, before, after = self.recovery_fixture()
        with mock.patch.object(a, "advance") as advance, mock.patch.object(a, "write_receipt") as write, mock.patch.object(lock, "swap") as swap:
            result = self.observe_recovery(roots, before, after)
            advance.assert_not_called()
            write.assert_not_called()
            swap.assert_not_called()
        self.assertEqual(result["lock_phase"], "PREPARE")
        self.assertEqual(result["pending"], ["alpha", "beta"])
        self.assertEqual(result["receipt"], "ABSENT")
        self.assertEqual([r["state"] for r in result["observations"]], ["NOT_STARTED", "NOT_STARTED"])
        self.assertEqual(result["decision"], "BLOCKED")
        self.assertFalse(result["apply_authorized"])
        self.check_initial()

    def test_forward_recovery_completed_files_before_lock_move(self):
        roots, before, after = self.recovery_fixture()
        lock.swap(*roots, before, after, prepare=True)
        self.execute()
        result = self.observe_recovery(roots, before, after)
        self.assertEqual(result["lock_phase"], "PREPARED")
        self.assertEqual(result["completed"], ["alpha", "beta"])
        self.assertEqual(result["pending"], [])
        self.assertEqual(lock.observed(roots[0]), before)
        self.assertEqual(lock.observed(roots[1]), after)

    def test_forward_recovery_rejects_files_before_lock_preparation(self):
        roots, before, after = self.recovery_fixture()
        self.execute()
        with self.assertRaisesRegex(CatalogError, "TRANSACTION_FILES_BEFORE_LOCK"):
            self.observe_recovery(roots, before, after)

    def test_forward_recovery_rejects_moved_lock_with_pending_files(self):
        roots, before, after = self.recovery_fixture()
        lock.swap(*roots, before, after, prepare=True)
        lock.move(roots[0], roots[2], before)
        with self.assertRaisesRegex(CatalogError, "TRANSACTION_FILES_INCOMPLETE"):
            self.observe_recovery(roots, before, after)

    def test_forward_recovery_rejects_changed_second_observation(self):
        roots, before, after = self.recovery_fixture()
        real = transaction.observe_batch

        def changed(*args):
            result = real(*args)
            changed.calls += 1
            if changed.calls == 2:
                return {**result, "observations": [{**result["observations"][0],
                        "journal_phase": "PREPARED"}, *result["observations"][1:]]}
            return result
        changed.calls = 0
        with mock.patch.object(transaction, "observe_batch", side_effect=changed):
            with self.assertRaisesRegex(CatalogError, "TRANSACTION_RECOVERY_CHANGED"):
                self.observe_recovery(roots, before, after)


    def test_forward_recovery_observes_completed_lock_without_writes(self):
        roots, before, after = self.recovery_fixture()
        lock.swap(*roots, before, after, prepare=True)
        self.execute()
        lock.swap(*roots, before, after)
        with mock.patch.object(a, "advance") as advance, mock.patch.object(lock, "swap") as swap:
            result = self.observe_recovery(roots, before, after)
            advance.assert_not_called()
            swap.assert_not_called()
        self.assertEqual(result["lock_phase"], "APPLIED")
        self.assertEqual(result["pending"], [])
        self.assertEqual(lock.observed(roots[0]), after)
        self.assertEqual(lock.observed(roots[2]), before)
        self.assertFalse(result["apply_authorized"])

    def test_forward_recovery_refuses_noop_lock_for_actionable_batch(self):
        roots, before, after = self.recovery_fixture()
        with self.assertRaisesRegex(CatalogError, "TRANSACTION_LOCK_PLAN_ACTION_MISMATCH"):
            self.observe_recovery(roots, before, before)
        self.check_initial()

    def test_forward_recovery_observes_all_skipped_noop(self):
        roots, before, after = self.recovery_fixture()
        # Narrow the supplied manifest to the one already identical skill.
        for record in self.records:
            shutil.rmtree(self.log / record["id"])
        self.plan.update(records=[], pins=[self.pins[-1]], selected_count=1,
                         selection="EXPLICIT")
        result = self.observe_recovery(roots, before, before)
        self.assertEqual(result["lock_phase"], "NOOP")
        self.assertEqual(result["skipped"], ["gamma"])
        self.assertEqual(result["pending"], [])
        self.assertEqual(result["receipt"], "ABSENT")
        self.assertFalse(result["apply_authorized"])
        with self.assertRaisesRegex(CatalogError, "TRANSACTION_LOCK_PLAN_ACTION_MISMATCH"):
            self.observe_recovery(roots, before, after)

    def test_forward_recovery_rejects_historical_plan_status(self):
        roots, before, after = self.recovery_fixture()
        self.plan["status"] = "HISTORICAL_MIGRATION_PLAN_ONLY"
        with self.assertRaisesRegex(CatalogError, "BATCH_INPUT"):
            self.observe_recovery(roots, before, after)
        self.check_initial()


if __name__ == "__main__":
    unittest.main()
