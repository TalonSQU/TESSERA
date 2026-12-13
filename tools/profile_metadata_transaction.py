"""Coupled read-only observation of a historical reverse batch.

Only the explicit Codex profile layout is supported. Never writes or restores
files, acquires a lock, or establishes root ownership or journal authenticity.
"""
from __future__ import annotations

from catalog_index import require
import profile_lock as lock
from profile_metadata_journal import _reverse_batch_snapshot, _exact_names, _expected, _upgrade_expected
from profile_metadata_lock import _reverse_lock_snapshot, _root_paths, _entry, RECEIPT
from profile_metadata_steps import _step_result
from profile_migration import (_same_version_lock_contract, _mixed_historical_lock_contract,
                               _validate_upgrade_record, _reverse_batch_result)
from profile_plan import Budget, aliases, identity, inventory, metadata, ordinary_root
from profile_recovery import _expected_shape, _observe_layout, _inventory_layout, _snapshot_layout, digest
from profile_transaction import roots_guard


def _check_path(path, expected, budget):
    budget.check()
    try:
        actual = identity(metadata(path))
    except FileNotFoundError:
        require(expected is None, "METADATA_COUPLED_CHANGED")
        return
    require(expected is not None and actual == expected, "METADATA_COUPLED_CHANGED")


def _recheck_files(roots, name, evidence, budget):
    _, identities, entries = evidence
    for root, expected, rows in zip(roots, identities, entries):
        require(identity(metadata(ordinary_root(root))) == expected
                and not aliases(root, {name}, budget), "METADATA_COUPLED_CHANGED")
        target = root / name
        if rows is None:
            _check_path(target, None, budget)
        else:
            # Re-inventory without reading contents: an added entry must not
            # disappear merely because it was not in the earlier path list.
            current = inventory(target, budget)
            require(tuple((key, identity(info)) for key, info in sorted(current.items()))
                    == rows, "METADATA_COUPLED_CHANGED")


def _recheck_journals(log_root, evidence, budget):
    histories, identities = evidence
    for root, expected in identities.items():
        budget.check()
        require(identity(metadata(ordinary_root(root))) == expected,
                "METADATA_COUPLED_CHANGED")
    _exact_names(log_root, set(histories), budget)
    for name, directions in histories.items():
        parent = log_root / name
        _exact_names(parent, {d.lower() for d in directions}, budget)
        for direction, (_, _, entries) in directions.items():
            root = parent / direction.lower()
            _exact_names(root, {filename for filename, _ in entries}, budget)
            for filename, expected in entries:
                _check_path(root / filename, expected, budget)


def _recheck_lock(paths, evidence, budget):
    _, _, _, roots, entries = evidence
    filenames = (lock.NAME, lock.NAME, lock.NAME, RECEIPT,
                 lock.NAME, lock.NAME, RECEIPT)
    for i, (path, name, expected, entry) in enumerate(zip(paths, filenames, roots, entries)):
        budget.check()
        require(identity(metadata(ordinary_root(path))) == expected,
                "METADATA_COUPLED_CHANGED")
        info = _entry(path, name, i != 0, expected, budget)
        require((None if info is None else identity(info)) == entry,
                "METADATA_COUPLED_CHANGED")


def _unique_objects(file_roots, lock_paths, journals, files, locks, budget):
    """Reject distinct observed paths sharing a device/inode identity.

    Repeated references to the same declared root are allowed. This is a
    consistency check on observed identities, not mount or ownership proof.
    """
    seen = {}
    paths = {}

    def add(path, info):
        budget.check()
        if info is None:
            return
        obj = info[:2]
        require(path not in paths or paths[path] == info, "METADATA_COUPLED_CHANGED")
        require(obj not in seen or seen[obj] == path, "METADATA_COUPLED_OBJECT_ALIAS")
        paths[path] = info
        seen[obj] = path

    histories, journal_roots = journals
    for path, info in journal_roots.items():
        add(path, info)
    for name, directions in histories.items():
        for direction, (_, _, entries) in directions.items():
            for filename, info in entries:
                add(file_roots[3] / name / direction.lower() / filename, info)
    for name, (_, roots, entries) in files.items():
        for root, root_info, rows in zip(file_roots[:3], roots, entries):
            add(root, root_info)
            if rows is not None:
                for relative, info in rows:
                    add(root / name / relative, info)
    _, _, _, lock_roots, lock_entries = locks
    filenames = (lock.NAME, lock.NAME, lock.NAME, RECEIPT,
                 lock.NAME, lock.NAME, RECEIPT)
    for root, root_info, filename, info in zip(lock_paths, lock_roots, filenames, lock_entries):
        add(root, root_info)
        add(root / filename, info)


def observe_reverse_batch(profile, stage, backup, logs, current, forward_roots,
                          reverse_roots, plan_raw, expected_plan_sha256, before, incoming):
    """Compare two complete bounded observations, then reuse the phase model.

    The expected plan digest must be independently retained; this function
    checks consistency, not authentication. All transaction roots are
    explicit, with profile directly at current/skills. No local paths, raw
    lock bytes or private file contents are returned.
    """
    result, _ = _observe_reverse_batch(profile, stage, backup, logs, current,
                                       forward_roots, reverse_roots, plan_raw,
                                       expected_plan_sha256, before, incoming)
    return result


def observe_next_reverse_step(profile, stage, backup, logs, current, forward_roots,
                              reverse_roots, plan_raw, expected_plan_sha256, before, incoming):
    """Derive one advisory step from fresh actual observations, never a command.

    The same full-batch observer checks all components; callers cannot supply
    arbitrary phase labels. No writes, authorization or exclusive ownership.
    """
    observed, receipt_present = _observe_reverse_batch(
        profile, stage, backup, logs, current, forward_roots, reverse_roots,
        plan_raw, expected_plan_sha256, before, incoming)
    return _observed_step(observed, receipt_present, "METADATA_REVERSE_STEP_OBSERVED")


def observe_mixed_reverse_batch(profile, stage, backup, logs, current, forward_roots,
                                reverse_roots, plan_raw, expected_plan_sha256, before, incoming):
    """Observe a complete historical batch containing at least one upgrade."""
    result, _ = _observe_reverse_batch(profile, stage, backup, logs, current,
                                       forward_roots, reverse_roots, plan_raw,
                                       expected_plan_sha256, before, incoming, mixed=True)
    return result


def observe_next_mixed_reverse_step(profile, stage, backup, logs, current, forward_roots,
                                    reverse_roots, plan_raw, expected_plan_sha256, before, incoming):
    """Derive one advisory boundary from fresh complete mixed observations."""
    observed, receipt_present = _observe_reverse_batch(
        profile, stage, backup, logs, current, forward_roots, reverse_roots,
        plan_raw, expected_plan_sha256, before, incoming, mixed=True)
    return _observed_step(observed, receipt_present, "UPGRADE_REVERSE_STEP_OBSERVED")


def _observed_step(observed, receipt_present, status):
    step = _step_result(observed, receipt_present)
    return {**step, "status": status,
            "evidence": "READ_ONLY_CONSISTENCY_NOT_AUTHORITY",
            "observed_files_complete": observed["observed_files_complete"],
            "observed_lock_sha256": observed["observed_lock_sha256"],
            "reverse_receipt_sha256": observed["reverse_receipt_sha256"],
            "bytes_read": observed["bytes_read"]}


def _observe_reverse_batch(profile, stage, backup, logs, current, forward_roots,
                           reverse_roots, plan_raw, expected_plan_sha256, before, incoming,
                           *, mixed=False):
    """Internal shared observation; retain only a private receipt-presence bit."""
    digest(expected_plan_sha256)
    if mixed:
        report, names, desired = _mixed_historical_lock_contract(
            plan_raw, expected_plan_sha256, before, incoming)
    else:
        report, names, desired = _same_version_lock_contract(plan_raw, before, incoming)
        require(report["plan_sha256"] == expected_plan_sha256, "METADATA_JOURNAL_PLAN")
    scopes = {}
    for record in report["records"]:
        if mixed and record["kind"] == "UPGRADE_REVIEW":
            _, copies = _validate_upgrade_record(record)
            scopes[record["id"]] = {"expected_copies": copies}
        else:
            paths = record.get("replacement_file_paths")
            require(record.get("path_scope") == "SKILL_RELATIVE", "METADATA_COUPLED_SCOPE")
            _expected_shape(paths)
            require(paths == sorted(paths), "METADATA_COUPLED_SCOPE")
            scopes[record["id"]] = {"expected_files": paths}

    file_roots = tuple(ordinary_root(p) for p in (profile, stage, backup, logs))
    lock_paths = _root_paths(current, forward_roots, reverse_roots)
    require(file_roots[0] == lock_paths[0] / "skills", "METADATA_COUPLED_PROFILE_ROOT")
    stable = roots_guard(file_roots, tuple(lock_paths))
    budget = Budget()
    all_roots = (*file_roots, *lock_paths)
    initial = tuple(identity(metadata(p)) for p in all_roots)

    def verify_roots():
        stable()
        require(tuple(identity(metadata(ordinary_root(p))) for p in all_roots) == initial
                and not aliases(current, {"skills"}, budget), "METADATA_COUPLED_CHANGED")

    def expected_builder(report, record, direction):
        if record["kind"] == "UPGRADE_REVIEW":
            return _upgrade_expected(report, record, direction, expected_plan_sha256)
        return _expected(report, record, direction)

    def observe():
        verify_roots()
        if mixed:
            # Whole selected batch shape preflight before any skill byte snapshot.
            inventories = {name: _inventory_layout(profile, stage, backup, name, budget,
                                                     **scopes[name]) for name in sorted(names)}
            journals = _reverse_batch_snapshot(logs, report, names, budget,
                                                expected_builder=expected_builder)
            files = {name: _snapshot_layout(inventories[name], budget) for name in sorted(names)}
        else:
            journals = _reverse_batch_snapshot(logs, report, names, budget)
            files = {name: _observe_layout(profile, stage, backup, name, budget,
                                           **scopes[name]) for name in sorted(names)}
        locks = _reverse_lock_snapshot(current, forward_roots, reverse_roots,
                                       before, desired, budget)
        _unique_objects(file_roots, lock_paths, journals, files, locks, budget)
        # Recheck earlier observations after the last component is read.
        _recheck_journals(logs, journals, budget)
        for name, evidence in files.items():
            _recheck_files(file_roots[:3], name, evidence, budget)
        _recheck_lock(lock_paths, locks, budget)
        verify_roots()
        budget.check()
        return journals, files, locks

    first = observe()
    require(observe() == first, "METADATA_COUPLED_CHANGED")
    journals, files, locks = first
    histories, _ = journals
    snapshots, receipt, data, _, _ = locks
    observations = {}
    for name, evidence in files.items():
        reverse = histories[name]["REVERSE"][0]
        observations[name] = {"forward_phase": "VERIFIED",
                              "reverse_phase": reverse[-1]["phase"] if reverse else None,
                              "snapshots": evidence[0]}
    result = _reverse_batch_result(report, names, before, desired, snapshots,
                                   receipt, observations, mixed=mixed)
    observed = {**result, "status": ("UPGRADE_REVERSE_BATCH_OBSERVED" if mixed else
                                    "METADATA_REVERSE_BATCH_OBSERVED"),
            "evidence": "READ_ONLY_CONSISTENCY_NOT_AUTHORITY",
            "forward_lock_evidence": "OBSERVED_CONSISTENT",
            "forward_journal_preservation": "OBSERVED_CONSISTENT_NOT_AUTHENTICATED",
            "observed_files_complete": result["supplied_files_complete"],
            "forward_receipt_sha256": lock.dig(data[3]),
            "observed_lock_sha256": [lock.dig(raw) for raw in snapshots],
                "bytes_read": budget.read}
    return observed, receipt is not None
