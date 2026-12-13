"""Actual forced child termination at completed reverse mutation boundaries.

All roots are owned by MigrationTests.setUp; no production paths or CLI.
This tests process termination, not loss of power or interruption inside I/O.
"""
from contextlib import nullcontext
import json
import multiprocessing as mp
import os
import pathlib
import sys
import time
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "tools"))
# Import the module, not a TestCase into this namespace: avoid discovery twice.
import test_profile_migration as migration_tests
from catalog_index import CatalogError
from profile_plan import identity, metadata
from profile_journal import FILES
from profile_exclusion_fixture import _try_lock, NAME as EXCLUSION_NAME
import profile_lock as lock

TIMEOUT = 30
RELEASE_TIMEOUT = 5
RELEASE_PROBE_INTERVAL = 0.1


def _case(root, current):
    case = migration_tests.MigrationTests("test_fixture_executor_all_boundaries_using_real_primitives")
    # Only the parent owns the temporary directory and its cleanup.
    case.root, case.current = root, current
    return case


def _mutator(root, current, fixture, step, name, ready, hold):
    case = _case(root, current)

    def pause():
        ready.set()
        if not hold.wait(TIMEOUT * 2):
            raise RuntimeError("fixture child not terminated")
        raise RuntimeError("unexpected fixture release")

    case.execute_fixture_boundary(fixture, step, name, after_mutation=pause)


def _partial_mutator(root, current, fixture, step, name, ready, hold):
    """Inject a truncated prefix, then wait to be killed; not a torn-write proof."""
    case = _case(root, current)
    observed = case.observe_next_step(fixture)
    case.assertEqual((observed["next_step"], observed["id"]), (step, name))
    _, _, _, logs, _, reverse, *_ = fixture
    if step == "RECORD_REVERSE_LOCK_INTENT" and name is None:
        path = reverse[2] / "lock-change.json"
    elif step == "STAGE_ORIGINAL_LOCK" and name is None:
        path = reverse[0] / lock.NAME
    elif step in ("RECORD_REVERSE_PREPARED", "RECORD_REVERSE_OLD_MOVED") and name is not None:
        index = 0 if step == "RECORD_REVERSE_PREPARED" else 1
        path = logs / name / "reverse" / FILES[index]
    else:
        raise AssertionError("unsupported partial fixture boundary")
    case.assertTrue(path.parent.resolve().is_relative_to(root))
    # A real exclusive file creation and fsync of an intentionally incomplete
    # prefix. We do not claim to interrupt the actual writer inside its I/O.
    with path.open("xb") as stream:
        case.assertEqual(stream.write(b"{"), 1)
        stream.flush()
        os.fsync(stream.fileno())
    ready.set()
    hold.wait(TIMEOUT * 2)
    raise RuntimeError("partial fixture child not terminated")


def _locked_mutator(root, current, fixture, step, name, ready, hold):
    """Only cooperating test workers share this marker; no external exclusion."""
    with _try_lock(root) as acquired:
        if not acquired:
            raise AssertionError("fixture holder denied")

        def pause():
            ready.set()
            if not hold.wait(TIMEOUT * 2):
                raise RuntimeError("fixture holder timeout")

        _case(root, current).execute_fixture_boundary(
            fixture, step, name, after_mutation=pause)


def _locked_attempt(root, current, fixture, step, name, sender, after_exit=False):
    try:
        # Only after the verified holder exit, allow bounded lock acquisition
        # probes: Windows can release a dead process's byte locks asynchronously.
        # A denied live contender never waits. Never retry a dispatched step.
        deadline = time.monotonic() + (RELEASE_TIMEOUT if after_exit else 0)
        while True:
            with _try_lock(root) as acquired:
                if acquired:
                    result = _case(root, current).execute_fixture_boundary(fixture, step, name)
                    sender.send({"outcome": "ACQUIRED", "dispatched": True,
                                 "next_step": result["next_step"], "id": result["id"],
                                 "apply_authorized": result["apply_authorized"]})
                    return
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                sender.send({"outcome": "DENIED", "dispatched": False})
                return
            time.sleep(min(RELEASE_PROBE_INTERVAL, remaining))
            if time.monotonic() >= deadline:
                sender.send({"outcome": "DENIED", "dispatched": False})
                return
    finally:
        sender.close()


def _fresh_locked_attempt(ctx, root, current, fixture, step, name=None, *, after_exit=False):
    receiver, sender = ctx.Pipe(duplex=False)
    child = ctx.Process(target=_locked_attempt,
                        args=(root, current, fixture, step, name, sender, after_exit))
    try:
        child.start()
        sender.close()
        if not receiver.poll(TIMEOUT):
            raise AssertionError("fixture contender timeout")
        result = receiver.recv()
        child.join(TIMEOUT)
        if child.exitcode != 0:
            raise AssertionError("fixture contender failed")
        return result
    finally:
        sender.close()
        receiver.close()
        if child.pid is not None:
            _stop(child)
        else:
            child.close()


def _observer(root, current, fixture, sender, refusal=False):
    try:
        try:
            result = _case(root, current).observe_next_step(fixture)
        except (CatalogError, json.JSONDecodeError) as exc:
            if not refusal:
                raise
            # Do not publish arbitrary decoder text or local paths.
            result = {"refusal": type(exc).__name__}
            if isinstance(exc, CatalogError):
                result["code"] = str(exc)
        sender.send(result)
    finally:
        sender.close()


def _stop(child):
    if child.is_alive():
        child.kill()
        child.join(TIMEOUT)
    if child.is_alive():
        raise AssertionError("fixture process still alive")
    child.close()


def _kill_after_mutation(ctx, root, current, fixture, step, name, *, partial=False, target=None):
    ready, hold = ctx.Event(), ctx.Event()
    if target is not None and partial:
        raise ValueError("choose one fixture mutator")
    target = target if target is not None else (_partial_mutator if partial else _mutator)
    child = ctx.Process(target=target,
                        args=(root, current, fixture, step, name, ready, hold))
    child.start()
    try:
        if not ready.wait(TIMEOUT) or not child.is_alive():
            raise AssertionError("fixture mutation boundary not reached")
        child.kill()
        child.join(TIMEOUT)
        if child.is_alive() or child.exitcode in (None, 0):
            raise AssertionError("fixture forced exit not observed")
        return child.exitcode
    finally:
        _stop(child)


def _fresh_observe(ctx, root, current, fixture, *, refusal=False, target=None):
    receiver, sender = ctx.Pipe(duplex=False)
    child = ctx.Process(target=_observer if target is None else target,
                        args=(root, current, fixture, sender, refusal))
    try:
        child.start()
        sender.close()
        if not receiver.poll(TIMEOUT):
            raise AssertionError("fixture observer timeout")
        result = receiver.recv()
        child.join(TIMEOUT)
        if child.exitcode != 0:
            raise AssertionError("fixture observer failed")
        return result
    finally:
        sender.close()
        receiver.close()
        if child.pid is not None:
            _stop(child)
        else:
            child.close()



class ReleaseProbeTests(unittest.TestCase):
    """Deterministic timing/dispatch tests; native locking is a separate test."""
    def run_attempt(self, outcomes, *, after_exit, elapsed_on_sleep=None, failure=None):
        sender = mock.Mock()
        case = mock.Mock()
        case.execute_fixture_boundary.return_value = {
            "next_step": "RECORD_REVERSE_PREPARED", "id": "alpha",
            "apply_authorized": False}
        if failure is not None:
            case.execute_fixture_boundary.side_effect = failure
        ticks = [0.0]

        def sleep(seconds):
            ticks[0] += seconds if elapsed_on_sleep is None else elapsed_on_sleep

        with (
            mock.patch(__name__ + "._try_lock",
                       side_effect=[nullcontext(x) for x in outcomes]) as attempt,
            mock.patch(__name__ + "._case", return_value=case) as construct,
            mock.patch.object(time, "monotonic", side_effect=lambda: ticks[0]),
            mock.patch.object(time, "sleep", side_effect=sleep) as pause,
        ):
            if failure is not None:
                with self.assertRaises(OSError):
                    _locked_attempt(None, None, None, "STAGE_ORIGINAL_LOCK", None,
                                    sender, after_exit=after_exit)
            else:
                _locked_attempt(None, None, None, "STAGE_ORIGINAL_LOCK", None,
                                sender, after_exit=after_exit)
        sender.close.assert_called_once_with()
        return sender, case, attempt, construct, pause

    def test_live_contender_denies_immediately(self):
        sender, case, attempt, construct, pause = self.run_attempt([False], after_exit=False)
        attempt.assert_called_once()
        construct.assert_not_called()
        case.execute_fixture_boundary.assert_not_called()
        pause.assert_not_called()
        sender.send.assert_called_once_with({"outcome": "DENIED", "dispatched": False})

    def test_delayed_release_dispatches_once_after_acquisition(self):
        sender, case, attempt, construct, pause = self.run_attempt(
            [False, False, True], after_exit=True)
        self.assertEqual(attempt.call_count, 3)
        self.assertEqual(pause.call_count, 2)
        construct.assert_called_once()
        case.execute_fixture_boundary.assert_called_once_with(None, "STAGE_ORIGINAL_LOCK", None)
        sender.send.assert_called_once_with({"outcome": "ACQUIRED", "dispatched": True,
                                           "next_step": "RECORD_REVERSE_PREPARED",
                                           "id": "alpha", "apply_authorized": False})

    def test_deadline_prevents_late_probe(self):
        sender, case, attempt, construct, pause = self.run_attempt(
            [False], after_exit=True, elapsed_on_sleep=RELEASE_TIMEOUT)
        attempt.assert_called_once()
        pause.assert_called_once()
        construct.assert_not_called()
        case.execute_fixture_boundary.assert_not_called()
        sender.send.assert_called_once_with({"outcome": "DENIED", "dispatched": False})

    def test_uncertain_dispatched_operation_is_never_retried(self):
        sender, case, attempt, construct, pause = self.run_attempt(
            [False, True], after_exit=True, failure=OSError("fixture post-write failure"))
        self.assertEqual(attempt.call_count, 2)
        construct.assert_called_once()
        case.execute_fixture_boundary.assert_called_once()
        pause.assert_called_once()
        sender.send.assert_not_called()


@unittest.skipUnless(os.name == "nt" or sys.platform == "linux", "unsupported platform")
class MetadataCrashFixtureTests(unittest.TestCase):
    def test_reverse_batch_kill_after_each_mutation(self):
        case = _case(None, None)
        case.setUp()
        self.addCleanup(case.doCleanups)
        fixture = case.coupled_fixture()
        profile, stage, backup, logs, forward, reverse, report, before, _, desired = fixture
        neighbor = profile / "fixture-neighbor"
        neighbor.mkdir()
        marker = neighbor / "marker"
        marker.write_bytes(b"unselected fixture")
        preserved = {path: (path.read_bytes(), identity(metadata(path)))
                     for path in (*logs.glob("*/forward/*.json"),
                                  forward[1] / lock.NAME, forward[2] / "lock-change.json",
                                  marker)}
        sequence = [("RECORD_REVERSE_LOCK_INTENT", None), ("STAGE_ORIGINAL_LOCK", None)]
        for name in sorted(row["id"] for row in report["records"]):
            sequence.extend((step, name) for step in (
                "RECORD_REVERSE_PREPARED", "MOVE_NEW_TO_STAGE", "RECORD_REVERSE_OLD_MOVED",
                "MOVE_OLD_TO_PROFILE", "RECORD_REVERSE_NEW_MOVED", "RECORD_REVERSE_VERIFIED"))
        sequence.extend([("MOVE_CURRENT_LOCK_TO_REVERSE_BACKUP", None),
                         ("MOVE_ORIGINAL_LOCK_TO_CURRENT", None),
                         ("NO_FURTHER_ACTION_OBSERVED", None)])
        ctx = mp.get_context("spawn")
        self.assertEqual(len(sequence) - 1, 16)
        initial = _fresh_observe(ctx, case.root, case.current, fixture)
        self.assertEqual((initial["next_step"], initial["id"]), sequence[0])
        for (step, name), expected in zip(sequence, sequence[1:]):
            # Fail on the first uncertain boundary; do not silently continue.
            exit_code = _kill_after_mutation(ctx, case.root, case.current, fixture, step, name)
            self.assertNotEqual(exit_code, 0)
            result = _fresh_observe(ctx, case.root, case.current, fixture)
            self.assertEqual((result["next_step"], result["id"]), expected,
                             msg=step)
            self.assertFalse(result["apply_authorized"])
            self.assertFalse(result["snapshot_atomic"])
            for path, saved in preserved.items():
                self.assertEqual((path.read_bytes(), identity(metadata(path))), saved)
        self.assertTrue(result["observed_files_complete"])
        self.assertEqual((case.current / lock.NAME).read_bytes(), before)
        self.assertEqual((reverse[1] / lock.NAME).read_bytes(), desired)


    def test_partial_record_after_process_kill_blocks_without_repair(self):
        cases = (
            ("RECORD_REVERSE_LOCK_INTENT", None, "CatalogError", "TRANSACTION_LOCK_RECEIPT"),
            ("STAGE_ORIGINAL_LOCK", None, "JSONDecodeError", None),
            ("RECORD_REVERSE_PREPARED", "alpha", "JSONDecodeError", None),
            ("RECORD_REVERSE_OLD_MOVED", "alpha", "JSONDecodeError", None),
        )
        ctx = mp.get_context("spawn")
        for step, name, refusal, code in cases:
            with self.subTest(step=step):
                case = _case(None, None)
                case.setUp()
                try:
                    fixture = case.coupled_fixture()
                    profile, stage, backup, logs, forward, reverse, _, before, _, desired = fixture
                    if step == "STAGE_ORIGINAL_LOCK":
                        case.execute_fixture_boundary(fixture, "RECORD_REVERSE_LOCK_INTENT")
                    elif name is not None:
                        case.prepare_coupled_lock(fixture)
                        if step == "RECORD_REVERSE_OLD_MOVED":
                            case.execute_fixture_boundary(fixture, "RECORD_REVERSE_PREPARED", name)
                            case.execute_fixture_boundary(fixture, "MOVE_NEW_TO_STAGE", name)
                    if step == "RECORD_REVERSE_LOCK_INTENT":
                        target = reverse[2] / "lock-change.json"
                    elif step == "STAGE_ORIGINAL_LOCK":
                        target = reverse[0] / lock.NAME
                    else:
                        index = 0 if step == "RECORD_REVERSE_PREPARED" else 1
                        target = logs / name / "reverse" / FILES[index]

                    def snapshot():
                        return {path: (path.read_bytes(), identity(metadata(path)))
                                for path in case.root.rglob("*") if path.is_file()}

                    saved = snapshot()
                    self.assertNotIn(target, saved)
                    exit_code = _kill_after_mutation(ctx, case.root, case.current,
                                                     fixture, step, name, partial=True)
                    self.assertNotEqual(exit_code, 0)
                    after = snapshot()
                    self.assertEqual(set(after), set(saved) | {target})
                    self.assertEqual({p: v for p, v in after.items() if p != target}, saved)
                    self.assertEqual(after[target][0], b"{")
                    result = _fresh_observe(ctx, case.root, case.current, fixture, refusal=True)
                    expected = {"refusal": refusal}
                    if code is not None:
                        expected["code"] = code
                    self.assertEqual(result, expected)
                    self.assertEqual(snapshot(), after)
                    self.assertEqual((forward[1] / lock.NAME).read_bytes(), before)
                    self.assertEqual((case.current / lock.NAME).read_bytes(), desired)
                finally:
                    self.assertTrue(case.doCleanups())


    @unittest.skipUnless(os.name == "nt", "requires native Windows")
    def test_cooperating_executor_exclusion_and_fresh_recovery(self):
        for terminate in (False, True):
            with self.subTest(terminate=terminate):
                case = _case(None, None)
                case.setUp()
                try:
                    fixture = case.coupled_fixture()
                    profile, _, _, logs, forward, reverse, _, before, _, desired = fixture
                    marker = case.root / EXCLUSION_NAME
                    marker.write_bytes(b"L")
                    marker_identity = identity(metadata(marker))
                    ctx = mp.get_context("spawn")
                    ready, hold = ctx.Event(), ctx.Event()
                    child = ctx.Process(target=_locked_mutator, args=(
                        case.root, case.current, fixture, "RECORD_REVERSE_LOCK_INTENT",
                        None, ready, hold))

                    def snapshot():
                        # The Windows byte lock can deny reading the marker.
                        return {path: (path.read_bytes(), identity(metadata(path)))
                                for path in case.root.rglob("*")
                                if path != marker and path.is_file()}

                    child.start()
                    try:
                        self.assertTrue(ready.wait(TIMEOUT) and child.is_alive())
                        saved = snapshot()
                        self.assertEqual((reverse[2] / "lock-change.json").read_bytes(),
                                         lock.change_receipt(desired, before))
                        self.assertFalse((reverse[0] / lock.NAME).exists())
                        for _ in range(2):
                            denied = _fresh_locked_attempt(ctx, case.root, case.current,
                                                           fixture, "STAGE_ORIGINAL_LOCK")
                            self.assertEqual(denied, {"outcome": "DENIED", "dispatched": False})
                            self.assertTrue(child.is_alive())
                            self.assertEqual(snapshot(), saved)
                        if terminate:
                            child.kill()
                        else:
                            hold.set()
                        child.join(TIMEOUT)
                        self.assertFalse(child.is_alive())
                        self.assertIsNotNone(child.exitcode)
                        if terminate:
                            self.assertNotEqual(child.exitcode, 0)
                        else:
                            self.assertEqual(child.exitcode, 0)
                    finally:
                        _stop(child)
                    # Explicitly obtain a new observation, not an automatic retry
                    # of the preceding operation, then test a new locked worker.
                    observed = _fresh_observe(ctx, case.root, case.current, fixture)
                    self.assertEqual((observed["next_step"], observed["id"]),
                                     ("STAGE_ORIGINAL_LOCK", None))
                    acquired = _fresh_locked_attempt(ctx, case.root, case.current,
                                                     fixture, "STAGE_ORIGINAL_LOCK",
                                                     after_exit=True)
                    self.assertEqual(acquired, {"outcome": "ACQUIRED", "dispatched": True,
                                                "next_step": "RECORD_REVERSE_PREPARED",
                                                "id": "alpha", "apply_authorized": False})
                    after = snapshot()
                    target = reverse[0] / lock.NAME
                    self.assertEqual(set(after), set(saved) | {target})
                    self.assertEqual({p: v for p, v in after.items() if p != target}, saved)
                    self.assertEqual(after[target][0], before)
                    self.assertEqual(marker.read_bytes(), b"L")
                    self.assertEqual(identity(metadata(marker)), marker_identity)
                finally:
                    self.assertTrue(case.doCleanups())


if __name__ == "__main__":
    unittest.main()
