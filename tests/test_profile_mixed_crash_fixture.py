"""Process interruption of the checked historical mixed reverse fixture.

Only parent-owned temporary roots. No production profile or power-loss claim.
Each mutation is attempted once; a fresh spawn observer follows verified exit.
"""
from __future__ import annotations

import json
import multiprocessing as mp
import os
import unittest
from types import SimpleNamespace

import test_profile_metadata_crash_fixture as crash
import test_profile_metadata_roundtrip as roundtrip
from catalog_index import CatalogError
import profile_lock as lock
from profile_journal import FILES


def _case(root, current, fixture):
    # Child reconstructs only the test dispatcher context; parent owns cleanup.
    case = roundtrip.MixedRoundTripTests("test_actual_forward_then_reverse_round_trip")
    case.case = SimpleNamespace(root=root, current=current)
    case.fixture = fixture
    case.records = {row["id"]: row for row in fixture[6]["records"]}
    return case


def _mutator(root, current, fixture, step, name, ready, hold):
    def pause():
        ready.set()
        hold.wait(crash.TIMEOUT * 2)
        raise AssertionError("fixture child must be terminated at boundary")
    _case(root, current, fixture).execute_mixed_reverse_boundary(
        step, name, after_mutation=pause)


def _observer(root, current, fixture, sender, refusal=False):
    try:
        try:
            result = _case(root, current, fixture).observe_mixed(step=True)
        except (CatalogError, json.JSONDecodeError) as exc:
            if not refusal:
                raise
            result = {"refusal": type(exc).__name__}
            if isinstance(exc, CatalogError):
                result["code"] = str(exc)
        sender.send(result)
    finally:
        sender.close()


def _partial(root, current, fixture, step, name, ready, hold):
    case = _case(root, current, fixture)
    got = case.observe_mixed(step=True)
    case.assertEqual((got["next_step"], got["id"]), (step, name))
    case.assertEqual(step, "RECORD_REVERSE_PREPARED")
    case.assertEqual(case.records[name]["kind"], "UPGRADE_REVIEW")
    target = fixture[3] / name / "reverse" / FILES[0]
    case.assertTrue(target.parent.resolve().is_relative_to(root))
    # Deliberately incomplete record, not an actual torn-write simulation.
    with target.open("xb") as stream:
        case.assertEqual(stream.write(b"{"), 1)
        stream.flush()
        os.fsync(stream.fileno())
    ready.set()
    hold.wait(crash.TIMEOUT * 2)
    raise AssertionError("fixture child must be terminated at boundary")


def _sequence(names):
    sequence = [("RECORD_REVERSE_LOCK_INTENT", None), ("STAGE_ORIGINAL_LOCK", None)]
    for name in sorted(names):
        sequence.extend((step, name) for step in (
            "RECORD_REVERSE_PREPARED", "MOVE_NEW_TO_STAGE", "RECORD_REVERSE_OLD_MOVED",
            "MOVE_OLD_TO_PROFILE", "RECORD_REVERSE_NEW_MOVED", "RECORD_REVERSE_VERIFIED"))
    sequence.extend([("MOVE_CURRENT_LOCK_TO_REVERSE_BACKUP", None),
                     ("MOVE_ORIGINAL_LOCK_TO_CURRENT", None),
                     ("NO_FURTHER_ACTION_OBSERVED", None)])
    return sequence


class MixedCrashFixtureTests(unittest.TestCase):
    def prepared(self):
        case = roundtrip.MixedRoundTripTests("test_actual_forward_then_reverse_round_trip")
        self.addCleanup(case.doCleanups)
        case.setUp()
        case.completed_forward()
        return case

    def test_mixed_reverse_kill_after_each_mutation(self):
        case = self.prepared()
        profile, stage, backup, logs, forward, reverse, _, before, _, desired = case.fixture
        preserved = {path: case.evidence(path) for path in (
            *logs.glob("*/forward/*.json"), forward[1] / lock.NAME,
            forward[2] / roundtrip.RECEIPT, case.marker, case.case.incoming / lock.NAME)}
        self.assertEqual(len(preserved), 16)
        ctx = mp.get_context("spawn")
        seq = _sequence(case.names)
        self.assertEqual(len(seq) - 1, 22)
        args = (ctx, case.case.root, case.case.current, case.fixture)
        got = crash._fresh_observe(*args, target=_observer)
        self.assertEqual((got["next_step"], got["id"]), seq[0])
        for (step, name), expected in zip(seq, seq[1:]):
            # No mutation is retried. A failed boundary terminates the test.
            code = crash._kill_after_mutation(*args, step, name, target=_mutator)
            self.assertNotEqual(code, 0)
            got = crash._fresh_observe(*args, target=_observer)
            self.assertEqual((got["next_step"], got["id"]), expected)
            self.assertEqual(got["status"], "UPGRADE_REVERSE_STEP_OBSERVED")
            self.assertFalse(got["apply_authorized"])
            self.assertFalse(got["write_action_performed"])
            self.assertFalse(got["snapshot_atomic"])
            self.assertEqual({p: case.evidence(p) for p in preserved}, preserved)
            case.stable()
        self.assertTrue(got["observed_files_complete"])
        self.assertEqual((case.case.current / lock.NAME).read_bytes(), before)
        self.assertEqual((reverse[1] / lock.NAME).read_bytes(), desired)
        for name in case.names:
            self.assertEqual(case.tree_evidence(profile / name), case.originals[name])
            self.assertEqual(case.tree_evidence(stage / name), case.staged[name])
            self.assertFalse((backup / name).exists())

    def test_mixed_truncated_upgrade_journal_blocks_without_repair(self):
        case = self.prepared()
        case.execute_mixed_reverse_boundary("RECORD_REVERSE_LOCK_INTENT", None)
        case.execute_mixed_reverse_boundary("STAGE_ORIGINAL_LOCK", None)
        name = case.names[0]
        target = case.fixture[3] / name / "reverse" / FILES[0]
        def snapshot():
            return {p: case.evidence(p) for p in case.case.root.rglob("*") if p.is_file()}
        before = snapshot()
        self.assertNotIn(target, before)
        args = (mp.get_context("spawn"), case.case.root, case.case.current, case.fixture)
        code = crash._kill_after_mutation(*args, "RECORD_REVERSE_PREPARED", name, target=_partial)
        self.assertNotEqual(code, 0)
        after = snapshot()
        self.assertEqual(set(after), set(before) | {target})
        self.assertEqual({p: v for p, v in after.items() if p != target}, before)
        self.assertEqual(after[target][0], b"{")
        self.assertEqual(crash._fresh_observe(*args, refusal=True, target=_observer),
                         {"refusal": "JSONDecodeError"})
        self.assertEqual(snapshot(), after)
