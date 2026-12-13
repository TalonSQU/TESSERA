#!/usr/bin/env python3
"""Read-only recovery classification for a single skill transaction.

A supplied journal is evidence, not authority. Never moves or deletes files.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import stat
import sys

from catalog_index import CatalogError, NAME, REPO, decode, require, version
from profile_plan import (Budget, MAX_ENTRIES, aliases, disjoint, identity, inventory,
                          metadata, ordinary_root, read_file, recheck_tree, snapshot,
                          valid_name)

DIGEST = re.compile(r"[0-9a-f]{64}\Z")
PHASES = {"PREPARED", "OLD_MOVED", "NEW_MOVED", "VERIFIED"}
MAX_JOURNAL = 16 * 1024


def digest(value):
    require(isinstance(value, str) and DIGEST.fullmatch(value), "RECOVERY_DIGEST")
    return value


def journal(raw):
    obj = decode(raw, MAX_JOURNAL)
    require(isinstance(obj, dict) and set(obj) == {
        "schema_version", "repository", "id", "operation", "phase",
        "old_version", "new_version", "old_sha256", "new_sha256"
    } and type(obj["schema_version"]) is int and obj["schema_version"] == 1
        and obj["repository"] == REPO, "RECOVERY_JOURNAL")
    name = obj["id"]
    require(isinstance(name, str) and len(name) <= 64 and NAME.fullmatch(name)
            and obj["operation"] in ("install", "update", "rollback", "cancel-install", "cancel-update")
            and isinstance(obj["phase"], str) and obj["phase"] in PHASES, "RECOVERY_JOURNAL")
    version(obj["new_version"])
    digest(obj["new_sha256"])
    if obj["operation"].startswith("cancel-"):
        require(obj["phase"] in ("PREPARED", "VERIFIED"), "RECOVERY_JOURNAL")
    if obj["operation"] in ("install", "cancel-install"):
        require(obj["old_version"] is None and obj["old_sha256"] is None
                and obj["phase"] != "OLD_MOVED", "RECOVERY_JOURNAL")
    else:
        old, new = version(obj["old_version"]), version(obj["new_version"])
        require((old > new if obj["operation"] == "rollback" else old < new)
                and digest(obj["old_sha256"]) != obj["new_sha256"], "RECOVERY_JOURNAL")
    return obj


def classify_layout(operation, phase, layout):
    # Journal may lag a completed rename by one step, never by two.
    if operation == "cancel-install":
        rules = {
            ("NEW", "ABSENT", "ABSENT"): ({"PREPARED"}, "CANCEL_READY"),
            ("ABSENT", "NEW", "ABSENT"): ({"PREPARED", "VERIFIED"}, "CANCELLED"),
        }
    elif operation == "cancel-update":
        rules = {
            ("ABSENT", "NEW", "OLD"): ({"PREPARED"}, "CANCEL_READY"),
            ("OLD", "NEW", "ABSENT"): ({"PREPARED", "VERIFIED"}, "CANCELLED"),
        }
    elif operation == "install":
        rules = {
            ("ABSENT", "NEW", "ABSENT"): ({"PREPARED"}, "NOT_STARTED"),
            ("NEW", "ABSENT", "ABSENT"): ({"PREPARED", "NEW_MOVED", "VERIFIED"}, "NEW_PRESENT"),
        }
    else:
        rules = {
            ("OLD", "NEW", "ABSENT"): ({"PREPARED"}, "NOT_STARTED"),
            ("ABSENT", "NEW", "OLD"): ({"PREPARED", "OLD_MOVED"}, "OLD_IN_BACKUP"),
            ("NEW", "ABSENT", "OLD"): ({"OLD_MOVED", "NEW_MOVED", "VERIFIED"}, "NEW_PRESENT_OLD_RETAINED"),
        }
    allowed, state = rules.get(tuple(layout), (set(), "AMBIGUOUS"))
    return state if phase in allowed else "AMBIGUOUS"


def _expected_shape(files):
    """Derive exact regular-file and directory scope from a public file list.

    The caller must independently verify provenance. No path is opened from
    the list; it is compared to bounded inventory before any content reads.
    Empty/unexpected directories, aliases and unlisted files fail closed.
    """
    require(isinstance(files, list) and 2 <= len(files) < MAX_ENTRIES
            and all(isinstance(name, str) and 0 < len(name) <= 1024
                    and all(valid_name(part) for part in name.split("/"))
                    for name in files), "RECOVERY_EXPECTED_FILES")
    require(len(set(files)) == len(files) and {"VERSION", "SKILL.md"} <= set(files),
            "RECOVERY_EXPECTED_FILES")
    result = {"": stat.S_IFDIR}
    for name in files:
        require(name not in result, "RECOVERY_EXPECTED_FILES")
        result[name] = stat.S_IFREG
        parts = name.split("/")
        for i in range(1, len(parts)):
            parent = "/".join(parts[:i])
            require(result.get(parent, stat.S_IFDIR) == stat.S_IFDIR,
                    "RECOVERY_EXPECTED_FILES")
            result[parent] = stat.S_IFDIR
            require(len(result) <= MAX_ENTRIES, "RECOVERY_EXPECTED_FILES")
    require(len(result) <= MAX_ENTRIES and len({name.casefold() for name in result}) == len(result),
            "RECOVERY_EXPECTED_FILES")
    return result


def _inventory_layout(profile, stage, backup, name, budget, *, expected_files=None, expected_copies=None):
    """Inventory all three positions without reading skill contents."""

    require(isinstance(name, str) and len(name) <= 64 and NAME.fullmatch(name),
            "RECOVERY_ID")
    require(expected_files is None or expected_copies is None, "RECOVERY_SCOPE_CONFLICT")
    expected = None if expected_files is None else _expected_shape(expected_files)
    copies = None
    if expected_copies is not None:
        require(isinstance(expected_copies, (tuple, list)) and len(expected_copies) == 2
                and all(isinstance(item, (tuple, list)) and len(item) == 3
                        for item in expected_copies), "RECOVERY_COPY_SCOPE")
        (ov, od, old_files), (nv, nd, new_files) = expected_copies
        require(version(ov) < version(nv) and digest(od) != digest(nd), "RECOVERY_COPY_SCOPE")
        copies = {(ov, od): _expected_shape(old_files), (nv, nd): _expected_shape(new_files)}
    if expected is not None or copies is not None:
        require(valid_name(name), "RECOVERY_ID")
    roots = [ordinary_root(p) for p in (profile, stage, backup)]
    disjoint(roots)
    identities = tuple(identity(metadata(p)) for p in roots)
    require(len({info[0] for info in identities}) == 1, "RECOVERY_CROSS_DEVICE")
    require(not any(aliases(p, {name}, budget) for p in roots), "RECOVERY_ALIAS")
    observed = []
    for root, root_identity in zip(roots, identities):
        budget.check()
        path = root / name
        try:
            metadata(path)
        except FileNotFoundError:
            observed.append((path, None))
            continue
        rows = inventory(path, budget)
        require(rows[""].st_dev == root_identity[0], "RECOVERY_CROSS_DEVICE_TARGET")
        actual_shape = {key: stat.S_IFMT(info.st_mode) for key, info in rows.items()}
        if expected is not None:
            require(actual_shape == expected, "RECOVERY_INVENTORY_CHANGED")
        if copies is not None:
            require(actual_shape in copies.values(), "RECOVERY_INVENTORY_CHANGED")
        observed.append((path, rows))
    return roots, identities, name, observed, copies


def _check_inventory_layout(evidence, budget):
    roots, identities, name, observed, _ = evidence
    for root in roots:
        ordinary_root(root)
    require(tuple(identity(metadata(p)) for p in roots) == identities
            and not any(aliases(p, {name}, budget) for p in roots), "RECOVERY_ROOT_CHANGED")
    for path, rows in observed:
        if rows is not None:
            recheck_tree(path, rows, budget)
        else:
            budget.check()
            try:
                metadata(path)
            except FileNotFoundError:
                continue
            raise CatalogError("RECOVERY_TARGET_APPEARED")


def _snapshot_layout(evidence, budget):
    """Read only previously inventoried skill contents, with bounded rechecks."""
    _, identities, _, observed, copies = evidence
    _check_inventory_layout(evidence, budget)
    snapshots, entries = [], []
    for path, rows in observed:
        if rows is None:
            snapshots.append(None)
            entries.append(None)
            continue
        current = snapshot(path, rows, budget)
        if copies is not None:
            require(current in copies and copies[current] ==
                    {key: stat.S_IFMT(info.st_mode) for key, info in rows.items()},
                    "RECOVERY_COPY_MISMATCH")
        snapshots.append(current)
        entries.append(tuple((key, identity(info)) for key, info in sorted(rows.items())))
    _check_inventory_layout(evidence, budget)
    return tuple(snapshots), identities, tuple(entries)


def _observe_layout(profile, stage, backup, name, budget, *, expected_files=None, expected_copies=None):
    """Private read-only layout evidence; not an atomic snapshot or authority."""
    return _snapshot_layout(_inventory_layout(profile, stage, backup, name, budget,
                            expected_files=expected_files, expected_copies=expected_copies), budget)


def inspect(profile, stage, backup, raw, *, budget=None):
    record = journal(raw)
    budget = Budget() if budget is None else budget
    name = record["id"]
    snapshots, _, _ = _observe_layout(profile, stage, backup, name, budget)
    layout = ["ABSENT" if current is None else
              "NEW" if current == (record["new_version"], record["new_sha256"]) else
              "OLD" if current == (record["old_version"], record["old_sha256"]) else
              "OTHER" for current in snapshots]
    state = classify_layout(record["operation"], record["phase"], layout)
    return {"status": "OBSERVATION_ONLY" if state != "AMBIGUOUS" else "BLOCKED",
            "id": name, "phase": record["phase"], "layout": dict(zip(
                ("profile", "stage", "backup"), layout)), "state": state,
            "bytes_read": budget.read, "apply_authorized": False,
            "journal_authenticity": "NOT_VERIFIED", "exclusive_access": "NOT_VERIFIED",
            "snapshot_atomic": False, "durability": "NOT_VERIFIED"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("profile", "stage", "backup", "journal"):
        parser.add_argument("--" + name, required=True, type=pathlib.Path)
    args = parser.parse_args()
    try:
        path = args.journal
        ordinary_root(path.parent)
        info = metadata(path)
        require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1
                and 0 < info.st_size <= MAX_JOURNAL, "RECOVERY_JOURNAL")
        disjoint([ordinary_root(p) for p in (args.profile, args.stage, args.backup, path.parent)])
        result = inspect(args.profile, args.stage, args.backup, read_file(path, info))
    except (OSError, ValueError, TypeError, KeyError) as exc:
        print("BLOCKED: " + (str(exc) if isinstance(exc, CatalogError) else "RECOVERY_RUNTIME"),
              file=sys.stderr)
        return 2
    print(json.dumps(result, sort_keys=True))
    return 1 if result["status"] == "BLOCKED" else 0


if __name__ == "__main__":
    sys.exit(main())
