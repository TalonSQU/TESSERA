"""Read-only historical migration journal observation.

Separate schema; never append, authorize, resume or restore a transaction.
Plan/lock bytes and expected digest are supplied evidence, not authentication.
"""
from __future__ import annotations

import os

from catalog_index import REPO, REPO_ID, decode, require
from profile_journal import PHASES, _scan
from profile_metadata_recovery import validate_same_version_record
from profile_migration import (_same_version_lock_contract, _mixed_historical_lock_contract,
                               _validate_upgrade_record, canonical, fingerprint)
from profile_plan import Budget, disjoint, identity, metadata, ordinary_root, valid_name
from profile_recovery import MAX_JOURNAL, digest

DIRECTIONS = {"FORWARD": (0, 1, 2, 3), "REVERSE": (0, 1, 2, 3),
              "CANCEL": (0, 3)}


def _expected(report, record, direction):
    name, v, old_bytes, new_bytes = validate_same_version_record(record)
    return {"schema_version": 1, "kind": "SAME_VERSION_METADATA_JOURNAL",
            "repository": REPO, "repository_id": REPO_ID,
            "plan_sha256": report["plan_sha256"], "id": name,
            "direction": direction, "version": v,
            "old_sha256": old_bytes, "new_sha256": new_bytes}


def _upgrade_expected(report, record, direction, expected_plan_sha256):
    """Expected identity for a historical upgrade journal, never a writer."""
    require(direction in DIRECTIONS, "UPGRADE_BIND_DIRECTION")
    name, copies = _validate_upgrade_record(record)
    require(isinstance(report, dict) and record in report.get("records", []),
            "UPGRADE_BIND_JOURNAL_SELECTION")
    plan_hash = digest(report.get("plan_sha256"))
    require(plan_hash == digest(expected_plan_sha256)
            and plan_hash == fingerprint({k: v for k, v in report.items() if k != "plan_sha256"}),
            "UPGRADE_BIND_PLAN_DIGEST")
    (ov, od, before), (nv, nd, after) = copies
    return {"schema_version": 1, "kind": "HISTORICAL_UPGRADE_JOURNAL",
            "repository": REPO, "repository_id": REPO_ID, "plan_sha256": plan_hash,
            "id": name, "direction": direction, "old_version": ov, "new_version": nv,
            "old_sha256": od, "new_sha256": nd,
            "scope_sha256": fingerprint({"old_file_paths": before, "new_file_paths": after})}


def _parse_record(raw, expected):
    obj = decode(raw, MAX_JOURNAL)
    require(isinstance(obj, dict), "METADATA_JOURNAL_RECORD")
    phase = obj.get("phase")
    require(isinstance(phase, str) and phase in PHASES, "METADATA_JOURNAL_PHASE")
    record = {**expected, "phase": phase}
    # Byte comparison also rejects extra fields, boolean integer aliases,
    # noncanonical JSON, and a direction/plan/skill/digest substitution.
    require(raw == canonical(record), "METADATA_JOURNAL_RECORD")
    return record


def _history(root, expected, *, budget=None):
    return _scan(root, lambda raw: _parse_record(raw, expected), canonical,
                 lambda _: DIRECTIONS[expected["direction"]], budget=budget)


def observe(forward_root, plan_raw, expected_plan_sha256, skill, before, incoming,
            *, reverse_root=None, cancel_root=None):
    """Observe one selected skill's supplied journal directories twice.

    Only all-same-version historical plans are supported, using the existing
    detached lock contract. The expected digest must come from the caller's
    independently retained plan reference; it does not prove authenticity.
    Secondary roots are mutually exclusive. No assertion about omitted roots,
    filesystem atomicity, ownership, durability or actual moves is made.
    """
    require(reverse_root is None or cancel_root is None, "METADATA_JOURNAL_DIRECTION")
    digest(expected_plan_sha256)
    report, names, _ = _same_version_lock_contract(plan_raw, before, incoming)
    require(report["plan_sha256"] == expected_plan_sha256, "METADATA_JOURNAL_PLAN")
    require(isinstance(skill, str) and skill in names, "METADATA_JOURNAL_SELECTION")
    record = next(row for row in report["records"] if row["id"] == skill)
    return _observe_selected(forward_root, reverse_root, cancel_root, report, record,
                             expected_plan_sha256, _expected, "METADATA_JOURNAL_OBSERVATION_ONLY")


def observe_upgrade(forward_root, plan_raw, expected_plan_sha256, skill, before, incoming,
                    *, reverse_root=None, cancel_root=None):
    """Observe one upgrade journal within a detached historical/mixed plan.

    The caller must independently retain the expected plan digest. Neither
    that digest nor matching journal bytes establish provenance, ownership,
    exclusivity, file recovery or apply authority.
    """
    require(reverse_root is None or cancel_root is None, "METADATA_JOURNAL_DIRECTION")
    report, names, _ = _mixed_historical_lock_contract(plan_raw, expected_plan_sha256,
                                                       before, incoming)
    require(isinstance(skill, str) and skill in names, "METADATA_JOURNAL_SELECTION")
    record = next(row for row in report["records"] if row["id"] == skill)
    _validate_upgrade_record(record)
    def expected(report, record, direction):
        return _upgrade_expected(report, record, direction, expected_plan_sha256)
    return _observe_selected(forward_root, reverse_root, cancel_root, report, record,
                             expected_plan_sha256, expected, "UPGRADE_JOURNAL_OBSERVATION_ONLY")


def _observe_selected(forward_root, reverse_root, cancel_root, report, record,
                      expected_plan_sha256, expected_builder, status):
    skill = record["id"]
    roots = {"FORWARD": ordinary_root(forward_root)}
    if reverse_root is not None:
        roots["REVERSE"] = ordinary_root(reverse_root)
    if cancel_root is not None:
        roots["CANCEL"] = ordinary_root(cancel_root)
    disjoint(list(roots.values()))
    identities = {d: identity(metadata(p)) for d, p in roots.items()}
    expected = {d: expected_builder(report, record, d) for d in roots}

    def scan_all():
        return {d: _history(p, expected[d]) for d, p in roots.items()}

    snapshots = scan_all()
    histories = {direction: observation[0] for direction, observation in snapshots.items()}
    forward = histories["FORWARD"]
    require(bool(forward), "METADATA_JOURNAL_FORWARD_REQUIRED")
    forward_phase = forward[-1]["phase"]
    if "REVERSE" in histories:
        require(forward_phase == "VERIFIED", "METADATA_JOURNAL_REVERSE_BOUNDARY")
    if "CANCEL" in histories:
        require(forward_phase in ("PREPARED", "OLD_MOVED"), "METADATA_JOURNAL_CANCEL_BOUNDARY")
    # Compare identities as well as canonical bytes across complete observations.
    require(scan_all() == snapshots, "METADATA_JOURNAL_CHANGED")
    require({d: identity(metadata(ordinary_root(p))) for d, p in roots.items()} == identities,
            "METADATA_JOURNAL_CHANGED")
    disjoint(list(roots.values()))
    return {"status": status, "id": skill,
            "plan_sha256": expected_plan_sha256, "forward_phase": forward_phase,
            "reverse_phase": histories["REVERSE"][-1]["phase"] if histories.get("REVERSE") else None,
            "cancel_phase": histories["CANCEL"][-1]["phase"] if histories.get("CANCEL") else None,
            "observed_directions": list(roots),
            "record_counts": {d: len(rows) for d, rows in histories.items()},
            "decision": "BLOCKED", "apply_authorized": False,
            "journal_authenticity": "NOT_VERIFIED", "lock_ownership": "NOT_VERIFIED",
            "exclusive_access": "NOT_VERIFIED", "snapshot_atomic": False,
            "durability": "NOT_VERIFIED", "file_recovery": "NOT_VERIFIED"}


def _exact_names(root, expected, budget):
    """Check only the names in a bounded dedicated journal directory."""
    seen = set()
    with os.scandir(root) as entries:
        for entry in entries:
            budget.check()
            require(entry.name in expected and entry.name not in seen,
                    "METADATA_BATCH_JOURNAL_ENTRIES")
            seen.add(entry.name)
    require(seen == expected, "METADATA_BATCH_JOURNAL_ENTRIES")


def _reverse_batch_snapshot(log_root, report, names, budget, *, expected_builder=None):
    """Observe every explicit journal in the dedicated full-batch log tree.

    The caller has already checked the plan and lock byte contract. Directory
    layout is fixed: <root>/<selected-id>/{forward,reverse,cancel}. All three
    leaves must exist, even if a reverse/cancel history is empty. The outer
    batch caller must compare this evidence across complete observations and
    establish disjointness with any other recovery roots.
    """
    expected_builder = _expected if expected_builder is None else expected_builder
    budget.check()
    require(bool(names) and all(valid_name(name) for name in names),
            "METADATA_BATCH_JOURNAL_SELECTION")
    log_root = ordinary_root(log_root)
    root_identity = identity(metadata(log_root))
    identities = {log_root: root_identity}
    objects = {root_identity[:2]}
    expected_dirs = {log_root: set(names)}

    def remember(path):
        ordinary_root(path)
        info = identity(metadata(path))
        require(info[0] == root_identity[0] and info[:2] not in objects,
                "METADATA_BATCH_JOURNAL_ROOT")
        objects.add(info[:2])
        identities[path] = info

    _exact_names(log_root, expected_dirs[log_root], budget)
    directions = {d.lower() for d in DIRECTIONS}
    # Validate every container and leaf before reading any journal bytes.
    for name in sorted(names):
        parent = log_root / name
        remember(parent)
        expected_dirs[parent] = directions
        _exact_names(parent, directions, budget)
        for direction in DIRECTIONS:
            remember(parent / direction.lower())
    histories = {}
    for record in report["records"]:
        name = record["id"]
        observed = {}
        for direction in DIRECTIONS:
            budget.check()
            root = log_root / name / direction.lower()
            item = _history(root, expected_builder(report, record, direction), budget=budget)
            require(item[1] == identities[root], "METADATA_BATCH_JOURNAL_CHANGED")
            observed[direction] = item
        forward = observed["FORWARD"][0]
        require(bool(forward) and forward[-1]["phase"] == "VERIFIED",
                "METADATA_BATCH_JOURNAL_FORWARD")
        require(not observed["CANCEL"][0], "METADATA_BATCH_JOURNAL_CANCEL")
        histories[name] = observed
    for path, expected in identities.items():
        budget.check()
        require(identity(metadata(ordinary_root(path))) == expected,
                "METADATA_BATCH_JOURNAL_CHANGED")
    for path, expected in expected_dirs.items():
        _exact_names(path, expected, budget)
    for name, observed in histories.items():
        for direction, (_, _, entries) in observed.items():
            root = log_root / name / direction.lower()
            for filename, expected in entries:
                budget.check()
                require(identity(metadata(root / filename)) == expected,
                        "METADATA_BATCH_JOURNAL_CHANGED")
    budget.check()
    return histories, identities


def observe_reverse_batch(log_root, plan_raw, expected_plan_sha256, before, incoming):
    """Read-only journal observation for a complete reverse batch, no file moves."""
    digest(expected_plan_sha256)
    report, names, _ = _same_version_lock_contract(plan_raw, before, incoming)
    require(report["plan_sha256"] == expected_plan_sha256, "METADATA_JOURNAL_PLAN")
    budget = Budget()
    first = _reverse_batch_snapshot(log_root, report, names, budget)
    require(_reverse_batch_snapshot(log_root, report, names, budget) == first,
            "METADATA_BATCH_JOURNAL_CHANGED")
    histories, _ = first
    rows = []
    for name in sorted(names):
        observed = histories[name]
        reverse = observed["REVERSE"][0]
        rows.append({"id": name, "forward_phase": "VERIFIED",
                     "reverse_phase": reverse[-1]["phase"] if reverse else None,
                     "cancel_phase": None,
                     "record_counts": {d: len(v[0]) for d, v in observed.items()}})
    return {"status": "METADATA_REVERSE_BATCH_JOURNALS_OBSERVED",
            "plan_sha256": expected_plan_sha256, "selected_count": len(names),
            "journals": rows, "bytes_read": budget.read,
            "decision": "BLOCKED", "apply_authorized": False,
            "journal_authenticity": "NOT_VERIFIED", "lock_ownership": "NOT_VERIFIED",
            "file_recovery": "NOT_VERIFIED", "exclusive_access": "NOT_VERIFIED",
            "snapshot_atomic": False, "durability": "NOT_VERIFIED"}
