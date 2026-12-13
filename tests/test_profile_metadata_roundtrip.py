"""Round-trip acceptance of historical migration fixtures, never a CLI.

The forward sequence is an independent test oracle, not a recovery planner.
Actual bytes are created by MigrationTests, whose remote proofs are fixtures.
No paths supplied by the user; no production writes or power-loss claim.
"""
import hashlib
import json
import os
import pathlib
import sys
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "tools"))
import test_profile_migration as migration_tests
import profile_migration as m
import profile_metadata_journal as mj
import profile_metadata_transaction as mt
import profile_recovery as recovery
import profile_journal as pj
import profile_lock as lock
from profile_batch_apply import write_receipt
from profile_metadata_recovery import classify_forward, validate_same_version_record, _classify_pairs
from profile_move import move_verified
from profile_plan import Budget, identity, metadata
from profile_recovery import _observe_layout, classify_layout
from profile_transaction import roots_guard

FILE_SEQUENCE = ("RECORD_PREPARED", "MOVE_OLD", "RECORD_OLD_MOVED",
                 "MOVE_NEW", "RECORD_NEW_MOVED", "RECORD_VERIFIED")
HISTORY_LENGTH = (0, 1, 1, 2, 2, 3, 4)
STATES = ("NOT_STARTED", "NOT_STARTED", "OLD_IN_BACKUP", "OLD_IN_BACKUP",
          "NEW_PRESENT_OLD_RETAINED", "NEW_PRESENT_OLD_RETAINED",
          "NEW_PRESENT_OLD_RETAINED")
LOCK_SEQUENCE = ("RECORD_LOCK_INTENT", "STAGE_DESIRED_LOCK",
                 "MOVE_CURRENT_LOCK", "MOVE_DESIRED_LOCK")
RECEIPT = "lock-change.json"


class ForwardRoundTripTests(unittest.TestCase):
    mixed = False

    def setUp(self):
        case = migration_tests.MigrationTests(
            "test_same_version_lock_restore_model_from_actual_fixture_plan")
        self.addCleanup(case.doCleanups)
        case.setUp()
        self.case = case
        if self.mixed:
            report, before, incoming, desired = case.mixed_upgrade_lock_inputs()
            checked, names, expected = m._mixed_historical_lock_contract(
                m.canonical(report), report["plan_sha256"], before, incoming)
        else:
            report, before, incoming, desired = case.same_version_lock_inputs()
            checked, names, expected = m._same_version_lock_contract(
                m.canonical(report), before, incoming)
        self.assertEqual(checked, report)
        self.assertEqual(expected, desired)
        self.assertNotEqual(before, desired)
        self.records = {row["id"]: row for row in report["records"]}
        self.assertEqual(set(self.records), names)
        self.names = sorted(names)
        self.assertEqual(self.names, ["alpha", "beta", "gamma"] if self.mixed else ["alpha", "beta"])

        profile, stage, backup, logs = (case.current / "skills",
            case.incoming / "skills", case.root / "file-backup", case.root / "journals")
        backup.mkdir()
        logs.mkdir()
        forward = tuple(case.root / ("forward-lock-" + role)
                        for role in ("stage", "backup", "journal"))
        reverse = tuple(case.root / ("reverse-lock-" + role)
                        for role in ("stage", "backup", "journal"))
        for path in forward + reverse:
            path.mkdir()
        for name in self.names:
            for direction in mj.DIRECTIONS:
                (logs / name / direction.lower()).mkdir(parents=True)
        self.fixture = (profile, stage, backup, logs, forward, reverse,
                        report, before, incoming, desired)
        self.stable = roots_guard((profile, stage, backup, logs),
                                  (case.current, *forward, *reverse))
        neighbor = profile / "fixture-neighbor"
        neighbor.mkdir()
        self.marker = neighbor / "marker"
        self.marker.write_bytes(b"untouched")
        self.marker_evidence = self.evidence(self.marker)
        self.incoming_evidence = self.evidence(case.incoming / lock.NAME)
        self.originals = {name: self.tree_evidence(profile / name) for name in self.names}
        self.staged = {name: self.tree_evidence(stage / name) for name in self.names}
        self.sequence = [(step, None) for step in LOCK_SEQUENCE[:2]]
        for name in self.names:
            self.sequence.extend((step, name) for step in FILE_SEQUENCE)
        self.sequence.extend((step, None) for step in LOCK_SEQUENCE[2:])
        self.assertEqual(len(self.sequence), 4 + 6 * len(self.names))
        self.index = 0

    @staticmethod
    def evidence(path):
        return path.read_bytes(), identity(metadata(path))

    def tree_evidence(self, root):
        # Record object IDs separately from timestamps that a rename can change.
        return (identity(metadata(root))[:2],
                {path.relative_to(root).as_posix():
                 (path.read_bytes(), identity(metadata(path))[:2])
                 for path in root.rglob("*") if path.is_file()})

    def record_pairs(self, record):
        if record["kind"] == "UPGRADE_REVIEW":
            _, copies = m._validate_upgrade_record(record)
            return copies[0][:2], copies[1][:2], {"expected_copies": copies}
        _, version, old, new = validate_same_version_record(record)
        return (version, old), (version, new), {"expected_files": record["replacement_file_paths"]}

    def expected_journal(self, report, record, direction):
        # Independent literal schema; do not generate positive expected bytes
        # from the observer's own expected-record helper.
        old, new = record["old_proof"], record["new_proof"]
        result = {"schema_version": 1, "repository": report["repository"],
                  "repository_id": report["repository_id"], "plan_sha256": report["plan_sha256"],
                  "id": record["id"], "direction": direction,
                  "old_sha256": old["stage_sha256"], "new_sha256": new["stage_sha256"]}
        if record["kind"] == "UPGRADE_REVIEW":
            raw = (json.dumps({"old_file_paths": record["old_file_paths"],
                               "new_file_paths": record["new_file_paths"]},
                              sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
            return {**result, "kind": "HISTORICAL_UPGRADE_JOURNAL",
                    "old_version": old["version"], "new_version": new["version"],
                    "scope_sha256": hashlib.sha256(raw).hexdigest()}
        return {**result, "kind": "SAME_VERSION_METADATA_JOURNAL", "version": old["version"]}

    def assert_forward_boundary(self):
        """Compare every selected layout/record to a prewritten serial oracle."""
        profile, stage, backup, logs, forward, reverse, report, before, _, desired = self.fixture
        self.stable()
        completed = self.sequence[:self.index]
        lock_count = sum(name is None for _, name in completed)
        file_counts = {name: sum(item == name for _, item in completed)
                       for name in self.names}
        lock_rows = (
            (before, None, None, None),
            (before, None, None, lock.change_receipt(before, desired)),
            (before, desired, None, lock.change_receipt(before, desired)),
            (None, desired, before, lock.change_receipt(before, desired)),
            (desired, None, before, lock.change_receipt(before, desired)),
        )
        expected_lock = lock_rows[lock_count]
        budget = Budget()
        for path, raw, filename in zip(forward, expected_lock[1:],
                                        (lock.NAME, lock.NAME, RECEIPT)):
            mj._exact_names(path, {filename} if raw is not None else set(), budget)
        for path in reverse:
            mj._exact_names(path, set(), budget)
        actual_lock = tuple(lock.observed(path) for path in
                            (self.case.current, forward[0], forward[1]))
        receipt = lock.receipt_bytes(forward[2] / RECEIPT)
        self.assertEqual((*actual_lock, receipt), expected_lock)
        self.assertEqual(lock.classify_change(before, desired, actual_lock, receipt),
                         ("PREPARE", "PREPARE", "PREPARED", "MOVED", "APPLIED")[lock_count])
        mj._exact_names(logs, set(self.names), budget)
        histories = {}
        for name in self.names:
            record = self.records[name]
            count = file_counts[name]
            mj._exact_names(logs / name, {d.lower() for d in mj.DIRECTIONS}, budget)
            for direction in mj.DIRECTIONS:
                expected_record = self.expected_journal(report, record, direction)
                history = mj._history(logs / name / direction.lower(), expected_record,
                                      budget=budget)
                phases = [row["phase"] for row in history[0]]
                self.assertEqual(phases, list(pj.PHASES[:HISTORY_LENGTH[count]])
                                 if direction == "FORWARD" else [], msg=(name, direction))
                if direction == "FORWARD":
                    histories[name] = history
            first, second, scope = self.record_pairs(record)
            self.assertEqual(record["path_scope"], "SKILL_RELATIVE")
            values, _, _ = _observe_layout(profile, stage, backup, name, budget, **scope)
            expected_layout = ((first, second, None) if count <= 1 else
                               (None, second, first) if count <= 3 else
                               (second, None, first))
            self.assertEqual(values, expected_layout, msg=(name, count))
            phase = histories[name][0][-1]["phase"] if histories[name][0] else "PREPARED"
            state = (classify_layout("update", phase, _classify_pairs(first, second, values))
                     if record["kind"] == "UPGRADE_REVIEW"
                     else classify_forward(record, phase, values)["state"])
            self.assertEqual(state, STATES[count], msg=(name, count))
        self.assertEqual(self.evidence(self.marker), self.marker_evidence)
        self.assertEqual(self.evidence(self.case.incoming / lock.NAME), self.incoming_evidence)
        self.stable()
        return histories

    def execute_forward(self):
        """Perform just the next oracle action. Exceptions terminate this test."""
        self.assertLess(self.index, len(self.sequence))
        histories = self.assert_forward_boundary()
        profile, stage, backup, logs, forward, _, report, before, _, desired = self.fixture
        step, name = self.sequence[self.index]
        if step == "RECORD_LOCK_INTENT":
            write_receipt(forward[2] / RECEIPT, lock.change_receipt(before, desired))
        elif step == "STAGE_DESIRED_LOCK":
            write_receipt(forward[0] / lock.NAME, desired)
        elif step == "MOVE_CURRENT_LOCK":
            lock.move(self.case.current, forward[1], before)
        elif step == "MOVE_DESIRED_LOCK":
            lock.move(forward[0], self.case.current, desired)
        else:
            record = self.records[name]
            old, new, _ = self.record_pairs(record)
            if step == "MOVE_OLD":
                move_verified(profile, backup, name, old)
            elif step == "MOVE_NEW":
                move_verified(stage, profile, name, new)
            else:
                phases = {"RECORD_PREPARED": "PREPARED", "RECORD_OLD_MOVED": "OLD_MOVED",
                          "RECORD_NEW_MOVED": "NEW_MOVED", "RECORD_VERIFIED": "VERIFIED"}
                expected = self.expected_journal(report, record, "FORWARD")
                root = logs / name / "forward"
                budget = Budget()

                def observe(path):
                    return mj._history(path, expected, budget=budget)

                pj._append_checked(root, {**expected, "phase": phases[step]},
                    histories[name], mj.DIRECTIONS["FORWARD"], observe,
                    lambda raw: mj._parse_record(raw, expected), m.canonical, budget)
        self.index += 1
        self.assert_forward_boundary()

    def test_actual_forward_then_reverse_round_trip(self):
        profile, stage, backup, logs, forward, reverse, _, before, _, desired = self.fixture
        self.assert_forward_boundary()
        for _ in self.sequence:
            self.execute_forward()
        self.assertEqual(self.index, 4 + 6 * len(self.names))
        self.assertEqual((self.case.current / lock.NAME).read_bytes(), desired)
        for name in self.names:
            self.assertEqual(self.tree_evidence(profile / name), self.staged[name])
            self.assertEqual(self.tree_evidence(backup / name), self.originals[name])
        preserved = {path: self.evidence(path) for path in
                     (*logs.glob("*/forward/*.json"), forward[1] / lock.NAME,
                      forward[2] / RECEIPT)}
        self.assertEqual(len(preserved), 2 + 4 * len(self.names))
        reverse_sequence = [("RECORD_REVERSE_LOCK_INTENT", None), ("STAGE_ORIGINAL_LOCK", None)]
        for name in self.names:
            reverse_sequence.extend((step, name) for step in (
                "RECORD_REVERSE_PREPARED", "MOVE_NEW_TO_STAGE", "RECORD_REVERSE_OLD_MOVED",
                "MOVE_OLD_TO_PROFILE", "RECORD_REVERSE_NEW_MOVED", "RECORD_REVERSE_VERIFIED"))
        reverse_sequence.extend([("MOVE_CURRENT_LOCK_TO_REVERSE_BACKUP", None),
                                 ("MOVE_ORIGINAL_LOCK_TO_CURRENT", None),
                                 ("NO_FURTHER_ACTION_OBSERVED", None)])
        self.assertEqual(len(reverse_sequence) - 1, 4 + 6 * len(self.names))
        for index, (step, name) in enumerate(reverse_sequence):
            result = (self.execute_mixed_reverse_boundary(step, name) if self.mixed else
                      self.case.execute_fixture_boundary(self.fixture, step, name))
            expected = reverse_sequence[min(index + 1, len(reverse_sequence) - 1)]
            self.assertEqual((result["next_step"], result["id"]), expected)
            self.assertFalse(result["apply_authorized"])
            self.assertEqual({p: self.evidence(p) for p in preserved}, preserved)
            self.assertEqual(self.evidence(self.marker), self.marker_evidence)
            self.assertEqual(self.evidence(self.case.incoming / lock.NAME), self.incoming_evidence)
        self.assertTrue(result["observed_files_complete"])
        self.assertEqual((self.case.current / lock.NAME).read_bytes(), before)
        self.assertEqual((reverse[1] / lock.NAME).read_bytes(), desired)
        for name in self.names:
            self.assertEqual(self.tree_evidence(profile / name), self.originals[name])
            self.assertEqual(self.tree_evidence(stage / name), self.staged[name])
            self.assertFalse((backup / name).exists())

    def test_forward_refuses_other_selected_skill_drift_before_journal_write(self):
        _, stage, _, logs, *_ = self.fixture
        self.execute_forward()
        self.execute_forward()
        self.assertEqual(self.sequence[self.index], ("RECORD_PREPARED", "alpha"))
        (stage / "beta" / "fixture.txt").write_bytes(b"changed")
        saved = {p: self.evidence(p) for p in self.case.root.rglob("*") if p.is_file()}
        with self.assertRaises(AssertionError):
            self.execute_forward()
        self.assertEqual(self.index, 2)
        self.assertEqual(list((logs / "alpha" / "forward").iterdir()), [])
        self.assertEqual({p: self.evidence(p) for p in saved}, saved)
        self.assertEqual({p for p in self.case.root.rglob("*") if p.is_file()}, set(saved))


class MixedRoundTripTests(ForwardRoundTripTests):
    mixed = True

    def observe_mixed(self, *, step=False):
        profile, stage, backup, logs, forward, reverse, report, before, incoming, _ = self.fixture
        observer = mt.observe_next_mixed_reverse_step if step else mt.observe_mixed_reverse_batch
        return observer(profile, stage, backup, logs, self.case.current, forward, reverse,
                        m.canonical(report), report["plan_sha256"], before, incoming)

    def execute_mixed_reverse_boundary(self, step, name, *, after_mutation=None):
        """Test-only dispatch of one freshly observed boundary, never production apply."""
        observed = self.observe_mixed(step=True)
        self.assertEqual((observed["next_step"], observed["id"]), (step, name))
        self.assertEqual(observed["status"], "UPGRADE_REVERSE_STEP_OBSERVED")
        self.assertFalse(observed["apply_authorized"])
        self.assertFalse(observed["write_action_performed"])
        profile, stage, backup, logs, _, reverse, report, before, _, desired = self.fixture
        if step == "NO_FURTHER_ACTION_OBSERVED":
            return observed
        if step == "RECORD_REVERSE_LOCK_INTENT":
            write_receipt(reverse[2] / RECEIPT, lock.change_receipt(desired, before))
        elif step == "STAGE_ORIGINAL_LOCK":
            write_receipt(reverse[0] / lock.NAME, before)
        elif step == "MOVE_CURRENT_LOCK_TO_REVERSE_BACKUP":
            lock.move(self.case.current, reverse[1], desired)
        elif step == "MOVE_ORIGINAL_LOCK_TO_CURRENT":
            lock.move(reverse[0], self.case.current, before)
        else:
            record = self.records[name]
            old, new, _ = self.record_pairs(record)
            if step == "MOVE_NEW_TO_STAGE":
                move_verified(profile, stage, name, new)
            elif step == "MOVE_OLD_TO_PROFILE":
                move_verified(backup, profile, name, old)
            else:
                phases = {"RECORD_REVERSE_PREPARED": "PREPARED",
                          "RECORD_REVERSE_OLD_MOVED": "OLD_MOVED",
                          "RECORD_REVERSE_NEW_MOVED": "NEW_MOVED",
                          "RECORD_REVERSE_VERIFIED": "VERIFIED"}
                self.assertIn(step, phases)
                expected = self.expected_journal(report, record, "REVERSE")
                root = logs / name / "reverse"
                budget = Budget()
                def observe(path):
                    return mj._history(path, expected, budget=budget)
                prior = observe(root)
                pj._append_checked(root, {**expected, "phase": phases[step]}, prior,
                    mj.DIRECTIONS["REVERSE"], observe,
                    lambda raw: mj._parse_record(raw, expected), m.canonical, budget)
        if after_mutation is not None:
            after_mutation()
        return self.observe_mixed(step=True)

    def completed_forward(self):
        for _ in self.sequence:
            self.execute_forward()

    def test_mixed_later_skill_extra_blocks_before_any_skill_snapshot(self):
        self.completed_forward()
        (self.fixture[0] / "gamma" / "unexpected.txt").write_bytes(b"fixture")
        with mock.patch.object(recovery, "snapshot", wraps=recovery.snapshot) as read:
            with self.assertRaisesRegex(migration_tests.CatalogError, "RECOVERY_INVENTORY_CHANGED"):
                self.observe_mixed()
            read.assert_not_called()

    def test_mixed_wrong_copy_bytes_with_correct_shape_refused(self):
        self.completed_forward()
        (self.fixture[0] / "gamma" / "SKILL.md").write_bytes(b"changed")
        with self.assertRaisesRegex(migration_tests.CatalogError, "RECOVERY_COPY_MISMATCH"):
            self.observe_mixed()

    def test_mixed_early_lock_move_refused(self):
        self.completed_forward()
        self.execute_mixed_reverse_boundary("RECORD_REVERSE_LOCK_INTENT", None)
        self.execute_mixed_reverse_boundary("STAGE_ORIGINAL_LOCK", None)
        (self.case.current / lock.NAME).rename(self.fixture[5][1] / lock.NAME)
        with self.assertRaisesRegex(migration_tests.CatalogError, "METADATA_REVERSE_BATCH_FILES_INCOMPLETE"):
            self.observe_mixed()

    def test_mixed_drift_after_lock_scan_refuses_step(self):
        self.completed_forward()
        target = self.fixture[0] / "gamma" / "SKILL.md"
        original = mt._reverse_lock_snapshot
        def changed(*args, **kwargs):
            result = original(*args, **kwargs)
            target.write_bytes(target.read_bytes())
            info = target.stat()
            os.utime(target, ns=(info.st_atime_ns, info.st_mtime_ns + 2_000_000_000))
            return result
        with mock.patch.object(mt, "_reverse_lock_snapshot", side_effect=changed), \
                mock.patch.object(mt, "_step_result", wraps=mt._step_result) as select:
            with self.assertRaisesRegex(migration_tests.CatalogError, "METADATA_COUPLED_CHANGED"):
                self.observe_mixed(step=True)
            select.assert_not_called()

    def test_mixed_multiple_active_refuses_step(self):
        self.completed_forward()
        self.execute_mixed_reverse_boundary("RECORD_REVERSE_LOCK_INTENT", None)
        self.execute_mixed_reverse_boundary("STAGE_ORIGINAL_LOCK", None)
        report = self.fixture[6]
        for name in ("alpha", "gamma"):
            expected = self.expected_journal(report, self.records[name], "REVERSE")
            (self.fixture[3] / name / "reverse" / pj.FILES[0]).write_bytes(
                m.canonical({**expected, "phase": "PREPARED"}))
        self.assertEqual(self.observe_mixed()["lock_phase"], "PREPARED")
        with self.assertRaisesRegex(migration_tests.CatalogError, "METADATA_STEP_MULTIPLE_ACTIVE"):
            self.observe_mixed(step=True)


if __name__ == "__main__":
    unittest.main()
