"""Read-only same-version migration journal observation.

Separate schema; never append, authorize, resume or restore a transaction.
Plan/lock bytes and expected digest are supplied evidence, not authentication.
"""
from __future__ import annotations

from catalog_index import REPO, REPO_ID, decode, require
from profile_journal import PHASES, _scan
from profile_metadata_recovery import validate_same_version_record
from profile_migration import _same_version_lock_contract, canonical
from profile_plan import disjoint, identity, metadata, ordinary_root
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


def _history(root, expected):
    def parse(raw):
        obj = decode(raw, MAX_JOURNAL)
        require(isinstance(obj, dict), "METADATA_JOURNAL_RECORD")
        phase = obj.get("phase")
        require(isinstance(phase, str) and phase in PHASES, "METADATA_JOURNAL_PHASE")
        record = {**expected, "phase": phase}
        # Byte comparison also rejects extra fields, boolean integer aliases,
        # noncanonical JSON, and a direction/plan/skill/digest substitution.
        require(raw == canonical(record), "METADATA_JOURNAL_RECORD")
        return record

    return _scan(root, parse, canonical, lambda _: DIRECTIONS[expected["direction"]])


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
    roots = {"FORWARD": ordinary_root(forward_root)}
    if reverse_root is not None:
        roots["REVERSE"] = ordinary_root(reverse_root)
    if cancel_root is not None:
        roots["CANCEL"] = ordinary_root(cancel_root)
    disjoint(list(roots.values()))
    identities = {d: identity(metadata(p)) for d, p in roots.items()}
    expected = {d: _expected(report, record, d) for d in roots}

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
    return {"status": "METADATA_JOURNAL_OBSERVATION_ONLY", "id": skill,
            "plan_sha256": expected_plan_sha256, "forward_phase": forward_phase,
            "reverse_phase": histories["REVERSE"][-1]["phase"] if histories.get("REVERSE") else None,
            "cancel_phase": histories["CANCEL"][-1]["phase"] if histories.get("CANCEL") else None,
            "observed_directions": list(roots),
            "record_counts": {d: len(rows) for d, rows in histories.items()},
            "decision": "BLOCKED", "apply_authorized": False,
            "journal_authenticity": "NOT_VERIFIED", "lock_ownership": "NOT_VERIFIED",
            "exclusive_access": "NOT_VERIFIED", "snapshot_atomic": False,
            "durability": "NOT_VERIFIED", "file_recovery": "NOT_VERIFIED"}
