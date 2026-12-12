"""Read-only observation of forward-retained and reverse lockfile evidence.

Only supplied all-same-version plans are supported. No write, resume, rollback
or authority; caller must independently verify provenance and root ownership.
"""
from __future__ import annotations

import os
import stat

from catalog_index import require
import profile_lock as lock
from profile_migration import _same_version_lock_contract, _lock_recovery_result
from profile_plan import Budget, aliases, disjoint, identity, metadata, ordinary_root, read_file
from profile_recovery import digest

RECEIPT = "lock-change.json"


def _root_paths(current, forward_roots, reverse_roots):
    require(all(isinstance(roots, (list, tuple)) and len(roots) == 3
                for roots in (forward_roots, reverse_roots)), "METADATA_LOCK_ROOTS")
    return [ordinary_root(p) for p in (current, *forward_roots, *reverse_roots)]


def _entry(root, name, dedicated, root_identity, budget):
    """Check exact name and bounded identity before reading any file bytes."""
    if dedicated:
        seen = set()
        with os.scandir(root) as entries:
            for entry in entries:
                budget.check()
                require(entry.name == name and entry.name not in seen,
                        "METADATA_LOCK_DIRECTORY_ENTRIES")
                seen.add(entry.name)
        present = bool(seen)
    else:
        require(not aliases(root, {name}, budget), "LOCK_FILE_ALIAS")
        present = None
    try:
        info = metadata(root / name)
    except FileNotFoundError:
        require(present is not True, "METADATA_LOCK_CHANGED")
        return None
    require(present is not False and stat.S_ISREG(info.st_mode)
            and info.st_nlink == 1 and info.st_dev == root_identity[0]
            and 0 < info.st_size <= (1024 if name == RECEIPT else lock.LIMIT),
            "METADATA_LOCK_ENTRY")
    return info


def _reverse_lock_snapshot(current, forward_roots, reverse_roots, before, desired, budget):
    """Return bounded byte and identity evidence for a complete reverse lock.

    The current directory may contain unrelated profile entries; each of the
    six transaction directories is dedicated. Forward stage and backup remain
    distinct from reverse stage and backup; both receipts have separate roots.
    This observes consistency, not a historically authenticated forward move.
    """
    budget.check()
    paths = _root_paths(current, forward_roots, reverse_roots)
    disjoint(paths)
    roots = tuple(identity(metadata(p)) for p in paths)
    require(len({info[0] for info in roots}) == 1, "METADATA_LOCK_VOLUME")
    filenames = (lock.NAME, lock.NAME, lock.NAME, RECEIPT,
                 lock.NAME, lock.NAME, RECEIPT)
    # Check every permitted entry before opening even the current lockfile.
    infos = tuple(_entry(p, name, i != 0, roots[i], budget)
                  for i, (p, name) in enumerate(zip(paths, filenames)))
    data = []
    for path, name, info in zip(paths, filenames, infos):
        if info is None:
            data.append(None)
            continue
        raw = read_file(path / name, info, budget)
        if name == lock.NAME:
            lock.parse(raw)
        data.append(raw)
    live, fstage, fbackup, freceipt, rstage, rbackup, rreceipt = data
    require((fstage, fbackup, freceipt) ==
            ((None, None, None) if before == desired else
             (None, before, lock.change_receipt(before, desired))),
            "METADATA_LOCK_FORWARD_EVIDENCE")
    for i, (path, name, info) in enumerate(zip(paths, filenames, infos)):
        budget.check()
        require(identity(metadata(ordinary_root(path))) == roots[i],
                "METADATA_LOCK_CHANGED")
        current_info = _entry(path, name, i != 0, roots[i], budget)
        require((None if current_info is None else identity(current_info)) ==
                (None if info is None else identity(info)), "METADATA_LOCK_CHANGED")
    disjoint(paths)
    budget.check()
    return ((live, rstage, rbackup), rreceipt, tuple(data), roots,
            tuple(None if info is None else identity(info) for info in infos))


def observe_reverse_lock(current, forward_roots, reverse_roots,
                         plan_raw, expected_plan_sha256, before, incoming):
    """Observe actual lockfile bytes and both journal directions twice.

    No raw bytes or absolute paths are returned; no historical authority,
    file recovery, exclusive ownership, atomicity or durability is inferred.
    """
    digest(expected_plan_sha256)
    report, names, desired = _same_version_lock_contract(plan_raw, before, incoming)
    require(report["plan_sha256"] == expected_plan_sha256, "METADATA_JOURNAL_PLAN")
    budget = Budget()
    first = _reverse_lock_snapshot(current, forward_roots, reverse_roots, before, desired, budget)
    snapshots, receipt, data, _, _ = first
    result = _lock_recovery_result(report, names, before, desired, snapshots, receipt)
    require(_reverse_lock_snapshot(current, forward_roots, reverse_roots,
                                   before, desired, budget) == first,
            "METADATA_LOCK_CHANGED")
    return {**result, "status": "METADATA_REVERSE_LOCK_OBSERVED",
            "evidence": "READ_ONLY_CONSISTENCY_NOT_AUTHORITY",
            "forward_lock_evidence": "OBSERVED_CONSISTENT",
            "forward_receipt_sha256": lock.dig(data[3]),
            "observed_lock_sha256": [lock.dig(raw) for raw in snapshots],
            "bytes_read": budget.read}
