#!/usr/bin/env python3
"""UP02-P01: read-only metadata inventory, not migration or apply authorization."""
from __future__ import annotations

import argparse
import json
import pathlib
import stat
import sys
import subprocess

from catalog_index import CatalogError, REPO, LEGACY_REPO, REPO_ID, oid, require, version, gh_transport, verify_repository
from gh_stage import parse as parse_header, verify_history, verify_floating
from profile_plan import (Budget, MAX_FILE, aliases, metadata, identity, ordinary_root,
                          read_file, read_resolution, disjoint, inventory, snapshot, recheck_tree)
from skill_tree import snapshot_raw
import profile_lock as lock

TRACKING = {"github-repo", "github-path", "github-ref", "github-tree-sha"}
SOURCES = {"https://github.com/" + name: name for name in (REPO, LEGACY_REPO)}


def regular(path, parent, limit, budget, watched):
    info = metadata(path)
    require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1
            and info.st_dev == metadata(parent).st_dev and 0 < info.st_size <= limit,
            "UPDATE_METADATA_FILE")
    data = read_file(path, info, budget)
    watched.append((path, identity(info)))
    return data


def lock_diagnostics(entry, expected, keys):
    """Report only fixed field labels and classifications, never lock values.

    A known alternative repository name is still a mismatch. Do not repair
    or reinterpret a historical row solely from its diagnostic classification.
    """
    if not isinstance(entry, dict):
        return {"entry": "INVALID_TYPE"}
    fields = {}
    alternatives = {
        "source": {REPO, LEGACY_REPO},
        "sourceUrl": {"https://github.com/" + repo + ".git" for repo in (REPO, LEGACY_REPO)},
    }
    for key in sorted(keys):
        if key not in entry:
            status = "MISSING"
        elif not isinstance(entry[key], str):
            status = "INVALID_TYPE"
        elif key in ("installedAt", "updatedAt"):
            status = "MATCH" if 0 < len(entry[key]) <= 64 else "INVALID_LENGTH"
        elif entry[key] == expected[key]:
            status = "MATCH"
        elif key in alternatives and entry[key] in alternatives[key]:
            status = "KNOWN_ALTERNATIVE_SOURCE"
        else:
            status = "DIFFERS"
        fields[key] = status
    if "pinnedRef" not in keys:
        fields["pinnedRef"] = "UNEXPECTED" if "pinnedRef" in entry else "NOT_EXPECTED"
    return {"entry": "OBJECT", "fields": fields,
            "unknown_field_count": len(set(entry) - lock.KEYS)}


def historical_lock_contract(installed, skill_path):
    """Expected historical lock fields, without normalizing legacy sources."""
    pin, source, tree = (installed[k] for k in ("pin", "source", "tree"))
    keys = lock.KEYS if pin is not None else lock.KEYS - {"pinnedRef"}
    expected = {"source": source, "sourceType": "github",
                "sourceUrl": "https://github.com/" + source + ".git",
                "skillPath": skill_path + "/SKILL.md", "skillFolderHash": tree}
    if pin is not None:
        expected["pinnedRef"] = pin
    return expected, keys


def historical_lock_agrees(entry, expected, keys):
    return (isinstance(entry, dict) and set(entry) == keys
            and all(entry.get(k) == v for k, v in expected.items())
            and all(isinstance(entry.get(k), str) and 0 < len(entry[k]) <= 64
                    for k in ("installedAt", "updatedAt")))


def inspect_one(profile, row, entries, budget, watched, absent):
    name = row["id"]
    result = {"id": name, "target_version": row["version"], "target_pin": row["ref"],
              "target_tree": row["tree"], "decision": "BLOCKED",
              "local_changes": "NOT_VERIFIED", "affected_files": "NOT_VERIFIED",
              "historical_tree_proof": "NOT_VERIFIED"}
    path = profile / name
    try:
        info = metadata(path)
    except FileNotFoundError:
        absent.append(path)
        if name in entries:
            return {**result, "reason": "LOCK_WITHOUT_DIRECTORY"}
        return {**result, "decision": "INSTALL_CANDIDATE", "reason": "ABSENT_OBSERVED",
                "installed": None, "lock": "ABSENT"}
    try:
        ordinary_root(path)
        require(stat.S_ISDIR(info.st_mode) and info.st_dev == metadata(profile).st_dev,
                "UPDATE_SKILL_DIRECTORY")
        watched.append((path, identity(info)))
        installed_version = regular(path / "VERSION", path, 64, budget, watched).decode("utf-8").strip()
        version(installed_version)
        values, tracking, _ = parse_header(regular(path / "SKILL.md", path, MAX_FILE, budget, watched))
        require(values["name"] == name, "UPDATE_HEADER")
        require(isinstance(tracking, dict), "UPDATE_UNTRACKED_METADATA")
        require(TRACKING <= set(tracking) <= TRACKING | {"github-pinned", "github-repo-id"},
                "UPDATE_TRACKING_FIELDS")
        source = SOURCES.get(tracking["github-repo"])
        require(source is not None and tracking["github-path"] == row["path"], "UPDATE_SOURCE")
        rid = tracking.get("github-repo-id")
        require(rid is None or rid == REPO_ID, "UPDATE_REPOSITORY_ID")
        tree = oid(tracking["github-tree-sha"])
        ref, pin = tracking["github-ref"], tracking.get("github-pinned")
        if pin is None:
            require(ref in ("main", "refs/heads/main"), "UPDATE_FLOATING_REF")
            kind = "FLOATING_MAIN_METADATA"
        else:
            require(pin == ref == "refs/tags/" + name + "/v" + installed_version,
                    "UPDATE_PIN_METADATA")
            kind = "PINNED_METADATA"
        result["installed"] = {"version": installed_version, "source": source,
                               "ref": ref, "pin": pin, "tree": tree,
                               "repository_id": rid, "metadata_kind": kind}
        entry = entries.get(name)
        if name not in entries:
            return {**result, "lock": "ABSENT", "reason": "LOCK_ENTRY_MISSING"}
        expected, keys = historical_lock_contract(result["installed"], row["path"])
        if not historical_lock_agrees(entry, expected, keys):
            return {**result, "lock": "MISMATCH", "reason": "UPDATE_LOCK_MISMATCH",
                    "lock_diagnostics": lock_diagnostics(entry, expected, keys)}
        reason = "HISTORICAL_BASELINE_REQUIRED"
        if version(installed_version) > version(row["version"]):
            reason = "DOWNGRADE_NOT_AUTHORIZED"
        elif tree == row["tree"] and installed_version == row["version"]:
            reason = "EXACT_TREE_BYTES_NOT_VERIFIED"
        return {**result, "lock": "METADATA_AGREES", "reason": reason}
    except (OSError, ValueError, TypeError, KeyError) as exc:
        return {**result, "reason": str(exc) if isinstance(exc, CatalogError)
                else "UPDATE_METADATA_UNREADABLE"}


def inspect(agents_root, resolution, *, allow_install=False):
    """Only selected VERSION/SKILL.md and shared lock metadata; no other skill bytes."""
    desired = read_resolution(resolution)
    require(desired["operation"] == "update" or
            (allow_install is True and desired["operation"] == "install"), "UPDATE_OPERATION")
    root = ordinary_root(agents_root)
    require(root.name == ".agents", "UPDATE_SCOPE")
    profile = ordinary_root(root / "skills")
    ids = [identity(metadata(p)) for p in (root, profile)]
    budget = Budget()
    names = {row["id"] for row in desired["skills"]}
    ambiguous = aliases(profile, names, budget)
    before = lock.observed(root)
    entries = lock.parse(before)["skills"]
    lock.selected_aliases(entries, names)
    watched, absent, results = [], [], []
    for row in desired["skills"]:
        budget.check()
        if row["id"] in ambiguous:
            results.append({"id": row["id"], "target_version": row["version"],
                            "target_pin": row["ref"], "target_tree": row["tree"],
                            "decision": "BLOCKED", "reason": "UPDATE_NAME_ALIAS",
                            "local_changes": "NOT_VERIFIED", "affected_files": "NOT_VERIFIED",
                            "historical_tree_proof": "NOT_VERIFIED"})
            continue
        try:
            results.append(inspect_one(profile, row, entries, budget, watched, absent))
        except (CatalogError, OSError) as exc:
            results.append({"id": row["id"], "target_version": row["version"],
                            "target_pin": row["ref"], "target_tree": row["tree"],
                            "decision": "BLOCKED", "reason": str(exc) if isinstance(exc, CatalogError)
                            else "UPDATE_METADATA_UNREADABLE",
                            "local_changes": "NOT_VERIFIED", "affected_files": "NOT_VERIFIED",
                            "historical_tree_proof": "NOT_VERIFIED"})
    require([identity(metadata(ordinary_root(p))) for p in (root, profile)] == ids
            and aliases(profile, names, budget) == ambiguous and lock.observed(root) == before,
            "UPDATE_PROFILE_CHANGED")
    for path, observed in watched:
        budget.check()
        require(identity(metadata(path)) == observed, "UPDATE_PROFILE_CHANGED")
    for path in absent:
        budget.check()
        try:
            metadata(path)
        except FileNotFoundError:
            continue
        raise CatalogError("UPDATE_PROFILE_CHANGED")
    return {"schema_version": 1, "status": "METADATA_INVENTORY_ONLY",
            "selection": desired["selection"], "selected_count": len(results),
            "decisions": results, "lock_sha256": lock.dig(before),
            "apply_authorized": False, "exclusive_access": "NOT_VERIFIED",
            "source_authenticity": "NOT_VERIFIED", "live_ref_freshness": "NOT_VERIFIED",
            "desktop_discovery": "NOT_VERIFIED", "snapshot_atomic": False}


def _prove_historical_copy(get, agents_root, resolution, raw_root, *, anchor_version, floating,
                           conflict_only=False):
    """Bind the byte comparison to one selected profile and its lock.

    Observations are sequential, not atomic. A match never authorizes migration
    or asserts that the supplied target resolution is authentic or fresh.
    """
    target = read_resolution(resolution)
    require(target["operation"] == "update" and target["selection"] == "EXPLICIT"
            and len(target["skills"]) == 1, "UPDATE_HISTORY_SELECTION")
    version(anchor_version)
    row = target["skills"][0]
    root = ordinary_root(agents_root)
    raw = ordinary_root(raw_root)
    disjoint([root, raw])
    profile = ordinary_root(root / "skills")
    ids = [identity(metadata(p)) for p in (root, profile, raw)]
    canonical_id = verify_repository(get)
    before = inspect(root, resolution)
    observed = before["decisions"][0]
    if conflict_only:
        require(observed.get("lock") == "MISMATCH"
                and observed.get("reason") == "UPDATE_LOCK_MISMATCH"
                and isinstance(observed.get("installed"), dict)
                and isinstance(observed.get("lock_diagnostics"), dict),
                "UPDATE_HISTORY_CONFLICT_REQUIRED")
    else:
        require(observed.get("lock") == "METADATA_AGREES"
                and observed.get("reason") in ("HISTORICAL_BASELINE_REQUIRED",
                                               "EXACT_TREE_BYTES_NOT_VERIFIED"),
                "UPDATE_HISTORY_METADATA_BLOCKED")
    old = observed["installed"]
    require(version(old["version"]) <= version(row["version"]),
            "UPDATE_HISTORY_DOWNGRADE")
    if floating:
        require(old["metadata_kind"] == "FLOATING_MAIN_METADATA", "UPDATE_HISTORY_FLOATING_REQUIRED")
    else:
        require(old["metadata_kind"] == "PINNED_METADATA", "UPDATE_HISTORY_PIN_REQUIRED")
    same_version = version(old["version"]) == version(row["version"])
    require(not same_version or old["tree"] == row["tree"],
            "UPDATE_HISTORY_SAME_VERSION_TREE_CONFLICT")
    common = dict(skill=row["id"], skill_version=old["version"], anchor_version=anchor_version,
                  recorded_tree=old["tree"], source=old["source"])
    if floating:
        comparison = verify_floating(get, raw, profile, observed_ref=old["ref"], **common)
        expected = "HISTORICAL_FLOATING_GH_BYTES_MATCH"
        require(comparison.get("repository_id") == canonical_id, "UPDATE_CANONICAL_REPOSITORY")
    else:
        comparison = verify_history(get, raw, profile, **common)
        expected = "HISTORICAL_GH_BYTES_MATCH"
    require(comparison.get("status") == expected
            and comparison.get("apply_authorized") is False
            and comparison.get("observed_source") == old["source"]
            and len(comparison.get("skills", [])) == 1, "UPDATE_HISTORY_PROOF")
    proof = comparison["skills"][0]
    require(all(proof.get(key) == value for key, value in {
        "id": row["id"], "version": old["version"], "ref": old["ref"],
        "tree": old["tree"]}.items()), "UPDATE_HISTORY_PROOF")
    require(verify_repository(get) == canonical_id, "UPDATE_CANONICAL_REPOSITORY")
    # Reobserve both snapshots after the network checks. Unexpected installed
    # files block before their content is read; this is not an atomic snapshot.
    budget = Budget()
    raw_skill, installed_skill = raw / row["id"], profile / row["id"]
    raw_version, raw_tree, raw_digest, raw_rows = snapshot_raw(raw_skill, budget)
    require((raw_version, raw_tree, raw_digest) ==
            (old["version"], old["tree"], proof["raw_sha256"]),
            "UPDATE_HISTORY_RAW_CHANGED")
    installed_rows = inventory(installed_skill, budget)
    require(set(installed_rows) == set(raw_rows), "UPDATE_HISTORY_INVENTORY_CHANGED")
    installed_version, installed_digest = snapshot(installed_skill, installed_rows, budget)
    require((installed_version, installed_digest) ==
            (old["version"], proof["stage_sha256"]), "UPDATE_HISTORY_BYTES_CHANGED")
    after = inspect(root, resolution)
    require(after == before and [identity(metadata(ordinary_root(p)))
                                 for p in (root, profile, raw)] == ids
            and not aliases(raw, {row["id"]}, budget), "UPDATE_PROFILE_CHANGED")
    recheck_tree(raw_skill, raw_rows, budget)
    recheck_tree(installed_skill, installed_rows, budget)
    if conflict_only:
        # Distinct diagnostic receipt; never accepted as a coherent-profile proof.
        return {"schema_version": 1, "status": "HISTORICAL_BYTES_MATCH_LOCK_CONFLICT",
                "repository": REPO, "repository_id": canonical_id, "id": row["id"],
                "installed": old, "historical_anchor": comparison["historical_anchor"],
                "observed_main_commit": comparison.get("observed_main_commit"),
                "proof": proof, "lock_sha256": before["lock_sha256"],
                "lock": "MISMATCH_REOBSERVED",
                "lock_diagnostics": observed["lock_diagnostics"],
                "local_changes": "NO_DIFFERENCES_IN_COMPARED_SCOPE",
                "lock_ownership": "NOT_VERIFIED", "lock_cause": "UNKNOWN",
                "install_commit": "NOT_VERIFIED", "target_authenticity": "NOT_VERIFIED",
                "target_freshness": "NOT_VERIFIED", "decision": "BLOCKED",
                "reason": "LOCK_CONFLICT_UNRESOLVED", "apply_authorized": False,
                "exclusive_access": "NOT_VERIFIED", "desktop_discovery": "NOT_VERIFIED",
                "snapshot_atomic": False}
    return {"schema_version": 1,
            "status": "HISTORICAL_FLOATING_PROFILE_MATCH" if floating else "HISTORICAL_PIN_PROFILE_MATCH",
            "repository": REPO, "repository_id": canonical_id,
            "id": row["id"], "installed": old,
            "historical_anchor": comparison["historical_anchor"],
            "observed_main_commit": comparison.get("observed_main_commit"),
            "install_commit": "NOT_VERIFIED",
            "proof": proof, "lock_sha256": before["lock_sha256"],
            "lock": "METADATA_AGREES_REOBSERVED",
            "local_changes": "NO_DIFFERENCES_IN_COMPARED_SCOPE",
            "target_version": row["version"], "target_pin": row["ref"],
            "target_tree": row["tree"], "target_authenticity": "NOT_VERIFIED",
            "target_freshness": "NOT_VERIFIED",
            "migration_kind": "SAME_VERSION_REVIEW" if same_version else "UPGRADE_CANDIDATE",
            "decision": "BLOCKED", "reason": "MIGRATION_PLAN_REQUIRED",
            "apply_authorized": False, "exclusive_access": "NOT_VERIFIED",
            "desktop_discovery": "NOT_VERIFIED", "snapshot_atomic": False}


def prove_historical_pin(get, agents_root, resolution, raw_root, *, anchor_version):
    return _prove_historical_copy(get, agents_root, resolution, raw_root,
                                  anchor_version=anchor_version, floating=False)


def prove_historical_floating(get, agents_root, resolution, raw_root, *, anchor_version):
    return _prove_historical_copy(get, agents_root, resolution, raw_root,
                                  anchor_version=anchor_version, floating=True)


def diagnose_historical_lock_conflict(get, agents_root, resolution, raw_root, *,
                                      anchor_version, floating=False):
    """Observe an exact historical byte match with an unresolved shared lock.

    No lock ownership, repair, migration permission or coherent-profile proof.
    A matching or absent lock is not a conflict receipt.
    """
    require(type(floating) is bool, "UPDATE_HISTORY_CONFLICT_INPUT")
    return _prove_historical_copy(get, agents_root, resolution, raw_root,
                                  anchor_version=anchor_version, floating=floating,
                                  conflict_only=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--agents-root", type=pathlib.Path, required=True)
    parser.add_argument("--resolution", type=pathlib.Path, required=True)
    parser.add_argument("--history-raw", type=pathlib.Path,
                        help="Previously acquired exact raw staging, outside .agents")
    parser.add_argument("--gh", type=pathlib.Path)
    parser.add_argument("--anchor-version")
    parser.add_argument("--floating", action="store_true")
    parser.add_argument("--lock-conflict", action="store_true",
                        help="Read-only historical byte diagnostic; never repairs a lock")
    args = parser.parse_args()
    try:
        parent = ordinary_root(args.resolution.parent)
        root = ordinary_root(args.agents_root)
        require(not args.resolution.is_relative_to(root), "UPDATE_RESOLUTION_SCOPE")
        raw = regular(args.resolution, parent, 128 * 1024, Budget(), [])
        historical = (args.history_raw, args.gh, args.anchor_version)
        require((all(historical) or all(x is None for x in historical))
                and (not (args.floating or args.lock_conflict) or args.history_raw is not None),
                "UPDATE_HISTORY_ARGUMENTS")
        if args.lock_conflict:
            result = diagnose_historical_lock_conflict(
                gh_transport(args.gh), root, raw, args.history_raw,
                anchor_version=args.anchor_version, floating=args.floating)
        elif args.history_raw is not None:
            prove = prove_historical_floating if args.floating else prove_historical_pin
            result = prove(gh_transport(args.gh), root, raw,
                           args.history_raw, anchor_version=args.anchor_version)
        else:
            result = inspect(root, raw)
    except (OSError, ValueError, TypeError, KeyError, RecursionError, subprocess.SubprocessError):
        print("BLOCKED: UPDATE_INSPECT_INPUT_OR_PROFILE", file=sys.stderr)
        return 2
    print(json.dumps(result, sort_keys=True))
    if args.lock_conflict:
        return 1  # A byte match does not resolve lock ownership.
    if args.history_raw is not None:
        return 0  # Successful observation only; decision remains BLOCKED.
    return 1 if any(row["decision"] == "BLOCKED" for row in result["decisions"]) else 0


if __name__ == "__main__":
    sys.exit(main())
