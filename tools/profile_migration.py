"""Read-only historical migration planning; never a normal apply receipt.

The caller supplies separately acquired raw trees and a fresh gh installation
in a distinct, authorized staging profile. This module never installs skills,
writes locks, trusts a supplied historical receipt, or grants apply authority.
"""
from __future__ import annotations

import hashlib
import json
import stat

from catalog_index import (LEGACY_REPO, REPO, REPO_ID, GitObservation, decode, main_commit,
                           oid, require, resolve, release_info, selection, verify_repository, version)
from gh_stage import verify
from profile_plan import (Budget, aliases, disjoint, identity, inventory, metadata,
                          ordinary_root, read_resolution, recheck_tree, snapshot, valid_name)
from skill_tree import snapshot_raw
from profile_update_inspect import (inspect, prove_historical_pin, prove_historical_floating,
                                    historical_lock_contract, historical_lock_agrees)
from profile_metadata_recovery import (validate_same_version_record, classify_forward,
                                       classify_reverse, _classify_pairs, _reverse_state)
import profile_lock as lock
from profile_recovery import PHASES, _expected_shape, _observe_layout, classify_layout, digest


def canonical(obj):
    return (json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False)
            + "\n").encode("utf-8")


def fingerprint(obj):
    return hashlib.sha256(canonical(obj)).hexdigest()


def profile_scope_fingerprint(current, current_identity, skills_identity):
    return fingerprint([str(current), current_identity, skills_identity])


def recheck_forward_profile_scope(agents_root, expected_profile_scope_sha256):
    """Reobserve only the two profile root identities used in the plan digest.

    This does not recheck skill contents, staging, ownership, or exclusivity.
    """
    digest(expected_profile_scope_sha256)
    current = ordinary_root(agents_root)
    require(current.name == ".agents", "MIGRATION_SCOPE")
    profile = ordinary_root(current / "skills")
    def observe():
        return [identity(metadata(ordinary_root(p))) for p in (current, profile)]
    first = observe()
    require(observe() == first and
            profile_scope_fingerprint(current, *first) == expected_profile_scope_sha256,
            "FORWARD_PROFILE_ROOT_CHANGED")


def stable_resolution(value):
    return {key: item for key, item in value.items() if key != "api_calls"}


def single_resolution(target, row):
    return canonical({**target, "selection": "EXPLICIT", "selected_count": 1,
                      "unselected_count": target["catalog_skill_count"] - 1,
                      "skills": [row]})


def check_pair(raw, installed, proof, budget, watched):
    """Repeat the verified snapshots without reading unexpected installed files."""
    v, tree, digest, rows = snapshot_raw(raw, budget)
    require((v, tree, digest) == (proof["version"], proof["tree"], proof["raw_sha256"]),
            "MIGRATION_RAW_CHANGED")
    actual = inventory(installed, budget)
    require(set(actual) == set(rows), "MIGRATION_INVENTORY_CHANGED")
    require(snapshot(installed, actual, budget) ==
            (proof["version"], proof["stage_sha256"]), "MIGRATION_BYTES_CHANGED")
    watched.extend(((raw, rows), (installed, actual)))
    return sorted(name for name, info in rows.items() if stat.S_ISREG(info.st_mode))


def _upgrade_copy_scopes(record):
    """Validate detached upgrade scope; only a fresh verified plan proves provenance."""
    require(isinstance(record, dict) and record.get("kind") == "UPGRADE_REVIEW"
            and record.get("path_scope") == "SKILL_RELATIVE", "UPGRADE_RECOVERY_SCOPE")
    name = record.get("id")
    old, new, installed = (record.get(k) for k in ("old_proof", "new_proof", "installed"))
    require(isinstance(name, str) and all(isinstance(p, dict) for p in (old, new, installed))
            and old.get("id") == new.get("id") == name
            and installed.get("version") == old.get("version"), "UPGRADE_RECOVERY_IDENTITY")
    ov, nv = old.get("version"), new.get("version")
    require(version(ov) < version(nv), "UPGRADE_RECOVERY_VERSION")
    od, nd = digest(old.get("stage_sha256")), digest(new.get("stage_sha256"))
    require(od != nd, "UPGRADE_RECOVERY_DIGEST")
    before, after = record.get("old_file_paths"), record.get("new_file_paths")
    _expected_shape(before)
    _expected_shape(after)
    require(before == sorted(before) and after == sorted(after)
            and record.get("replacement_file_paths") == sorted(set(before) | set(after)),
            "UPGRADE_RECOVERY_SCOPE")
    return name, ((ov, od, before), (nv, nd, after))


def _validate_upgrade_record(record):
    """Check supplied historical identities and scopes, not their authenticity."""
    name, copies = _upgrade_copy_scopes(record)
    selection([name], False)
    require(valid_name(name), "UPGRADE_BIND_ID")
    (ov, _, _), (nv, _, _) = copies
    old, new, installed = (record[k] for k in ("old_proof", "new_proof", "installed"))
    require(installed.get("source") in (REPO, LEGACY_REPO)
            and installed.get("repository_id") in (None, REPO_ID), "UPGRADE_BIND_SOURCE")
    tree = oid(installed.get("tree"))
    require(oid(old.get("tree")) == tree and oid(new.get("tree")) != tree
            and old.get("ref") == installed.get("ref")
            and new.get("ref") == "refs/tags/" + name + "/v" + nv,
            "UPGRADE_BIND_IDENTITY")
    old_tag, old_commit = oid(old.get("tag_object")), oid(old.get("commit"))
    new_tag, new_commit = oid(new.get("tag_object")), oid(new.get("commit"))
    require(old_tag != new_tag and old_commit != new_commit
            and digest(old.get("raw_sha256")) != digest(new.get("raw_sha256")),
            "UPGRADE_BIND_DISTINCT")
    anchor = record.get("historical_anchor")
    require(isinstance(anchor, dict) and isinstance(anchor.get("ref"), str)
            and anchor["ref"].startswith("refs/tags/v"), "UPGRADE_BIND_ANCHOR")
    version(anchor["ref"][len("refs/tags/v"):])
    anchor_tag = oid(anchor.get("tag_object"))
    require(oid(anchor.get("commit")) == old_commit, "UPGRADE_BIND_ANCHOR")
    if installed.get("metadata_kind") == "PINNED_METADATA":
        require(installed.get("pin") == installed.get("ref") ==
                "refs/tags/" + name + "/v" + ov, "UPGRADE_BIND_PIN")
    elif installed.get("metadata_kind") == "FLOATING_MAIN_METADATA":
        require(installed.get("ref") in ("main", "refs/heads/main")
                and "pin" in installed and installed["pin"] is None
                and anchor_tag == old_tag
                and oid(record.get("observed_main_commit")) != old_commit,
                "UPGRADE_BIND_FLOATING")
    else:
        require(False, "UPGRADE_BIND_METADATA_KIND")
    return name, copies


def _observe_upgrade_layout(profile, stage, backup, record, budget):
    """Private read-only primitive; caller must bind the independently verified plan.

    It neither validates historical provenance anew nor grants apply authority.
    Journal, lockfile, all-skill coupling and ownership are separate gates.
    """
    name, copies = _upgrade_copy_scopes(record)
    first = _observe_layout(profile, stage, backup, name, budget, expected_copies=copies)
    require(_observe_layout(profile, stage, backup, name, budget, expected_copies=copies) == first,
            "UPGRADE_RECOVERY_CHANGED")
    return first


def desired_lock_bytes(old_obj, fresh_obj, names):
    """Shared detached computation; caller has validated all selected rows."""
    rows = dict(old_obj["skills"])
    for name in sorted(names):
        entry = dict(fresh_obj["skills"][name])
        entry["installedAt"] = rows[name]["installedAt"]
        rows[name] = entry
    return lock.encoded({**old_obj, "skills": rows})


def _historical_lock_contract(plan_raw, before, incoming, *, allow_upgrades=False):
    """Shared detached lock computation, strict same-version by default."""
    report = decode(plan_raw, 512 * 1024)
    require(isinstance(report, dict) and type(report.get("schema_version")) is int
            and report["schema_version"] == 1
            and report.get("status") == "HISTORICAL_MIGRATION_PLAN_ONLY"
            and report.get("repository") == REPO and report.get("repository_id") == REPO_ID
            and report.get("selection") == "EXPLICIT"
            and report.get("decision") == "BLOCKED"
            and report.get("reason") == "MIGRATION_APPLY_NOT_IMPLEMENTED"
            and report.get("apply_authorized") is False,
            "METADATA_LOCK_PLAN")
    require(plan_raw == canonical(report)
            and report.get("plan_sha256") == fingerprint(
                {k: v for k, v in report.items() if k != "plan_sha256"}),
            "METADATA_LOCK_PLAN_DIGEST")
    records = report.get("records")
    require(isinstance(records, list) and all(isinstance(r, dict) for r in records)
            and type(report.get("selected_count")) is int
            and report["selected_count"] == len(records), "METADATA_LOCK_SELECTION")
    names = selection([r.get("id") for r in records], False)
    require(all(type(raw) is bytes and 0 < len(raw) <= lock.LIMIT
                for raw in (before, incoming)), "METADATA_LOCK_BYTES")
    require(lock.dig(before) == report.get("current_lock_sha256")
            and lock.dig(incoming) == report.get("incoming_lock_sha256"),
            "METADATA_LOCK_INPUT_DIGEST")
    old_obj, fresh_obj = map(lock.parse, (before, incoming))
    lock.selected_aliases(old_obj["skills"], names)
    lock.selected_aliases(fresh_obj["skills"], names)
    require(names <= set(old_obj["skills"]) and set(fresh_obj["skills"]) == names,
            "METADATA_LOCK_SELECTION")
    for record in records:
        if allow_upgrades and record.get("kind") == "UPGRADE_REVIEW":
            name, _ = _validate_upgrade_record(record)
        else:
            name, _, _, _ = validate_same_version_record(record)
            if allow_upgrades:
                paths = record.get("replacement_file_paths")
                _expected_shape(paths)
                require(record.get("path_scope") == "SKILL_RELATIVE" and paths == sorted(paths)
                        and "old_file_paths" not in record and "new_file_paths" not in record,
                        "UPGRADE_BIND_MIXED_SCOPE")
        expected, keys = historical_lock_contract(record["installed"], "skills/" + name)
        require(historical_lock_agrees(old_obj["skills"][name], expected, keys),
                "METADATA_LOCK_OLD_ROW")
        lock.pin(fresh_obj["skills"][name], record["new_proof"])
    desired = desired_lock_bytes(old_obj, fresh_obj, names)
    require(lock.dig(desired) == report.get("desired_lock_sha256"),
            "METADATA_LOCK_DESIRED_DIGEST")
    return report, names, desired


def _same_version_lock_contract(plan_raw, before, incoming):
    """Recompute the desired lock for supplied all-same-version plan inputs."""
    return _historical_lock_contract(plan_raw, before, incoming)


def _mixed_historical_lock_contract(plan_raw, expected_plan_sha256, before, incoming):
    """Detached historical upgrade/mixed lock consistency, not apply authority."""
    digest(expected_plan_sha256)
    report, names, desired = _historical_lock_contract(plan_raw, before, incoming,
                                                        allow_upgrades=True)
    require(report["plan_sha256"] == expected_plan_sha256, "UPGRADE_BIND_PLAN_DIGEST")
    require(any(r["kind"] == "UPGRADE_REVIEW" for r in report["records"]),
            "UPGRADE_BIND_UPGRADE_REQUIRED")
    return report, names, desired


def review_forward_binding(plan_raw, before, incoming, *, expected_plan_sha256,
                           expected_profile_scope_sha256):
    """Bind supplied review inputs to independently supplied digests without applying.

    The profile digest is compared as supplied. No live filesystem identity,
    operator consent, provenance, or exclusive ownership is established here.
    """
    digest(expected_plan_sha256)
    digest(expected_profile_scope_sha256)
    report, names, _ = _historical_lock_contract(plan_raw, before, incoming,
                                                  allow_upgrades=True)
    require(report["plan_sha256"] == expected_plan_sha256, "UPGRADE_BIND_PLAN_DIGEST")
    require(report.get("profile_scope_sha256") == expected_profile_scope_sha256,
            "FORWARD_BIND_PROFILE_SCOPE")
    return {"status": "FORWARD_REVIEW_BINDING_ONLY", "plan_sha256": expected_plan_sha256,
            "profile_scope_sha256": expected_profile_scope_sha256, "selected_count": len(names),
            "decision": "BLOCKED", "apply_authorized": False, "current_scope_rechecked": False,
            "exclusive_access": "NOT_VERIFIED", "source_authenticity": "NOT_VERIFIED",
            "snapshot_atomic": False}


def _lock_model_result(status, report, names, before, desired):
    return {"status": status,
            "plan_sha256": report["plan_sha256"], "selected_count": len(names),
            "before_lock_sha256": lock.dig(before), "desired_lock_sha256": lock.dig(desired),
            "restore_lock_sha256": lock.dig(before),
            "lock_change": "NOOP" if before == desired else "RESTORE_REQUIRED",
            "unselected_entries": "PRESERVED_IN_SUPPLIED_BYTES",
            "decision": "BLOCKED", "apply_authorized": False,
            "evidence": "CALLER_SUPPLIED_NOT_VERIFIED", "lock_ownership": "NOT_VERIFIED",
            "file_recovery": "NOT_VERIFIED", "journal_authenticity": "NOT_VERIFIED",
            "exclusive_access": "NOT_VERIFIED", "durability": "NOT_VERIFIED",
            "snapshot_atomic": False}


def model_same_version_lock_restore(plan_raw, before, incoming, current):
    """Classify a possible full-batch restore, never authorize or execute it."""
    report, names, desired = _same_version_lock_contract(plan_raw, before, incoming)
    require(type(current) is bytes and 0 < len(current) <= lock.LIMIT,
            "METADATA_LOCK_BYTES")
    require(current == desired, "METADATA_LOCK_CURRENT_CHANGED")
    return _lock_model_result("METADATA_LOCK_RESTORE_MODEL_ONLY",
                              report, names, before, desired)


def model_same_version_lock_recovery(plan_raw, before, incoming, snapshots, receipt):
    """Observe the supplied reverse lock layout using the ordinary lock table.

    The reverse direction starts at the recomputed desired lock and restores
    the exact original bytes. Separate reverse staging/backup/journal are
    assumed, not verified; no file recovery or forward journal authority.
    """
    report, names, desired = _same_version_lock_contract(plan_raw, before, incoming)
    return _lock_recovery_result(report, names, before, desired, snapshots, receipt)


def _lock_recovery_result(report, names, before, desired, snapshots, receipt):
    require(isinstance(snapshots, (list, tuple)) and len(snapshots) == 3
            and all(raw is None or type(raw) is bytes and 0 < len(raw) <= lock.LIMIT
                    for raw in snapshots), "METADATA_LOCK_LAYOUT_INPUT")
    require(receipt is None or type(receipt) is bytes and 0 < len(receipt) <= 1024,
            "METADATA_LOCK_RECEIPT_INPUT")
    state = lock.classify_change(desired, before, tuple(snapshots), receipt)
    result = _lock_model_result("METADATA_LOCK_RECOVERY_MODEL_ONLY",
                                report, names, before, desired)
    return {**result, "lock_phase": state, "reverse_receipt_sha256": lock.dig(receipt),
            "forward_journal_preservation": "REQUIRED_NOT_VERIFIED",
            "reverse_root_isolation": "NOT_VERIFIED"}


def model_same_version_reverse_batch(plan_raw, before, incoming, lock_snapshots,
                                     lock_receipt, file_observations):
    """Couple supplied reverse file states to supplied reverse lock boundaries.

    Only a full same-version batch after a VERIFIED forward file boundary
    is modeled. No journal scanning, filesystem observation or authority.
    """
    report, names, desired = _same_version_lock_contract(plan_raw, before, incoming)
    return _reverse_batch_result(report, names, before, desired, lock_snapshots,
                                 lock_receipt, file_observations)


def _upgrade_reverse_state(record, phase, snapshots):
    """Called only after validating the detached mixed historical contract."""
    _, copies = _validate_upgrade_record(record)
    labels = _classify_pairs(copies[0][:2], copies[1][:2], snapshots)
    if phase is None:
        return ("ROLLBACK_NOT_STARTED" if classify_layout("update", "VERIFIED", labels)
                == "NEW_PRESENT_OLD_RETAINED" else "AMBIGUOUS")
    require(isinstance(phase, str) and phase in PHASES, "METADATA_RECOVERY_INPUT")
    return _reverse_state(phase, labels)


def model_mixed_reverse_batch(plan_raw, expected_plan_sha256, before, incoming,
                              lock_snapshots, lock_receipt, file_observations):
    """Detached mixed historical phase consistency; never execution authority."""
    report, names, desired = _mixed_historical_lock_contract(
        plan_raw, expected_plan_sha256, before, incoming)
    return _reverse_batch_result(report, names, before, desired, lock_snapshots,
                                 lock_receipt, file_observations, mixed=True)


def _reverse_batch_result(report, names, before, desired, lock_snapshots,
                          lock_receipt, file_observations, *, mixed=False):
    """Shared phase model; callers must validate the detached plan contract."""
    result = _lock_recovery_result(report, names, before, desired,
                                   lock_snapshots, lock_receipt)
    require(isinstance(file_observations, dict) and set(file_observations) == names,
            "METADATA_REVERSE_BATCH_SELECTION")
    files = []
    for record in report["records"]:
        name = record["id"]
        observed = file_observations[name]
        require(isinstance(observed, dict) and set(observed) == {
                    "forward_phase", "reverse_phase", "snapshots"}
                and observed["forward_phase"] == "VERIFIED",
                "METADATA_REVERSE_BATCH_OBSERVATION")
        phase = observed["reverse_phase"]
        snapshots = observed["snapshots"]
        if mixed and record.get("kind") == "UPGRADE_REVIEW":
            state = _upgrade_reverse_state(record, phase, snapshots)
            require(state != "AMBIGUOUS", "METADATA_REVERSE_BATCH_FILE_LAYOUT")
        elif phase is None:
            row = classify_forward(record, "VERIFIED", snapshots)
            require(row["state"] == "NEW_PRESENT_OLD_RETAINED",
                    "METADATA_REVERSE_BATCH_FILE_LAYOUT")
            state = "ROLLBACK_NOT_STARTED"
        else:
            row = classify_reverse(record, "VERIFIED", phase, snapshots)
            require(row["state"] != "AMBIGUOUS", "METADATA_REVERSE_BATCH_FILE_LAYOUT")
            state = row["state"]
        files.append({"id": name, "reverse_phase": phase, "state": state})
    complete = all(row["reverse_phase"] == "VERIFIED"
                   and row["state"] == "OLD_RESTORED_NEW_RETAINED" for row in files)
    if result["lock_phase"] == "PREPARE":
        require(all(row["reverse_phase"] is None for row in files),
                "METADATA_REVERSE_BATCH_LOCK_NOT_PREPARED")
    if result["lock_phase"] in ("MOVED", "APPLIED"):
        require(complete, "METADATA_REVERSE_BATCH_FILES_INCOMPLETE")
    return {**result, "status": ("UPGRADE_REVERSE_BATCH_MODEL_ONLY" if mixed else
                                "METADATA_REVERSE_BATCH_MODEL_ONLY"),
            "file_observations": files,
            "supplied_files_complete": complete,
            "file_recovery": "NOT_VERIFIED"}


def plan(get, agents_root, incoming_root, target_raw, *, catalog_version, history,
         require_published=False):
    """Observe explicitly selected legacy skills and compute a detached lock digest.

    history maps each selected ID to (historical root version, raw stage root).
    Each raw stage root contains that skill. incoming_root is a separate .agents
    staging root with a real gh lock and canonical pinned skills. The exact
    catalog tag is caller-selected unless require_published=True, which
    selects/reobserves an immutable Release (latest if version is None).
    Release metadata does not verify assets or grant authorization.
    No filesystem writes. The result is deliberately incompatible with the
    normal batch apply manifest. A digest identifies a plan, not an approval.
    """
    require(isinstance(history, dict), "MIGRATION_SELECTION")
    names = selection(list(history), False)
    require(type(require_published) is bool, "MIGRATION_PUBLICATION_INPUT")
    require(require_published or catalog_version is not None, "MIGRATION_CATALOG_REQUIRED")
    if catalog_version is not None:
        version(catalog_version)
    requested = catalog_version
    current, incoming, raw = map(ordinary_root, (agents_root, incoming_root, target_raw))
    require(current.name == incoming.name == ".agents", "MIGRATION_SCOPE")
    profile, staged = map(ordinary_root, (current / "skills", incoming / "skills"))
    historical = {}
    for name in sorted(names):
        item = history[name]
        require(isinstance(item, (tuple, list)) and len(item) == 2, "MIGRATION_HISTORY_INPUT")
        anchor, path = item
        version(anchor)
        historical[name] = (anchor, ordinary_root(path))
    roots = [current, incoming, raw] + [historical[n][1] for n in sorted(names)]
    disjoint(roots)
    watched_roots = roots + [profile, staged]
    root_ids = [identity(metadata(p)) for p in watched_roots]
    # One global bounded API-call budget in addition to the transport deadline.
    bounded = GitObservation(get).fresh
    repo_id = verify_repository(bounded)
    release = release_info(bounded, requested) if require_published else None
    if release is not None:
        catalog_version = release["tag"][1:]
    target = resolve(bounded, catalog_version, skills=sorted(names), operation="update")
    encoded = canonical(target)
    target = read_resolution(encoded)
    require(target["selection"] == "EXPLICIT"
            and target["catalog_ref"] == "refs/tags/v" + catalog_version
            and {r["id"] for r in target["skills"]} == names, "MIGRATION_TARGET_SELECTION")

    old_lock, incoming_lock = lock.observed(current), lock.observed(incoming)
    require(old_lock is not None and incoming_lock is not None, "MIGRATION_LOCK_REQUIRED")
    old_obj, fresh_obj = map(lock.parse, (old_lock, incoming_lock))
    lock.selected_aliases(old_obj["skills"], names)
    lock.selected_aliases(fresh_obj["skills"], names)
    require(names <= set(old_obj["skills"]) and set(fresh_obj["skills"]) == names,
            "MIGRATION_LOCK_SELECTION")
    before = inspect(current, encoded)
    require(before["lock_sha256"] == lock.dig(old_lock)
            and all(r.get("lock") == "METADATA_AGREES" and
                    r.get("reason") in ("HISTORICAL_BASELINE_REQUIRED", "EXACT_TREE_BYTES_NOT_VERIFIED")
                    for r in before["decisions"]), "MIGRATION_METADATA_BLOCKED")
    previous = {r["id"]: r["installed"] for r in before["decisions"]}
    require(set(previous) == names, "MIGRATION_METADATA_SELECTION")
    new_proof = verify(raw, staged, encoded)
    new = {p["id"]: p for p in new_proof["skills"]}
    require(new_proof["apply_authorized"] is False and set(new) == names
            and len(new) == len(new_proof["skills"]), "MIGRATION_TARGET_PROOF")
    # Validate all incoming entries and historical copies before computing any lock plan.
    records = []
    for row in target["skills"]:
        name = row["id"]
        proof = new[name]
        require(all(proof[k] == row[k] for k in ("id", "version", "ref", "tree", "commit", "tag_object")),
                "MIGRATION_TARGET_PROOF")
        lock.pin(fresh_obj["skills"][name], row)
        old = previous[name]
        anchor, old_raw = historical[name]
        floating = old["metadata_kind"] == "FLOATING_MAIN_METADATA"
        prove = prove_historical_floating if floating else prove_historical_pin
        result = prove(bounded, current, single_resolution(target, row), old_raw,
                       anchor_version=anchor)
        require(result["status"] == ("HISTORICAL_FLOATING_PROFILE_MATCH" if floating
                                      else "HISTORICAL_PIN_PROFILE_MATCH")
                and result["id"] == name and result["repository_id"] == repo_id
                and result["installed"] == old and result["apply_authorized"] is False
                and result["decision"] == "BLOCKED" and result["lock_sha256"] == lock.dig(old_lock),
                "MIGRATION_HISTORICAL_PROOF")
        old_proof = result["proof"]
        require(version(old["version"]) <= version(row["version"]), "MIGRATION_DOWNGRADE")
        same = old["version"] == row["version"]
        require(not same or old["tree"] == row["tree"], "MIGRATION_SAME_VERSION_TREE")
        # A Git tree normalizes ordinary modes. Metadata-only review also needs
        # identical raw snapshots (including file and directory modes).
        require(not same or old_proof["raw_sha256"] == proof["raw_sha256"],
                "MIGRATION_SAME_VERSION_RAW")
        require(old_proof["stage_sha256"] != proof["stage_sha256"], "MIGRATION_NO_CHANGE")
        records.append({"id": name, "kind": "SAME_VERSION_METADATA_REVIEW" if same else "UPGRADE_REVIEW",
                        "installed": old, "historical_anchor": result["historical_anchor"],
                        "observed_main_commit": result["observed_main_commit"],
                        "old_proof": old_proof, "new_proof": proof,
                        "install_commit": "NOT_VERIFIED"})

    # Repeat live target resolution and the exact old refs after all selected checks.
    again = resolve(bounded, catalog_version, skills=sorted(names), operation="update")
    require(stable_resolution(again) == stable_resolution(target), "MIGRATION_TARGET_CHANGED")
    observer = GitObservation(bounded)
    for record in records:
        anchor, old = record["historical_anchor"], record["old_proof"]
        require(observer.annotated(anchor["ref"]) == (anchor["tag_object"], anchor["commit"]),
                "MIGRATION_ANCHOR_CHANGED")
        if record["installed"]["metadata_kind"] == "PINNED_METADATA":
            require(observer.annotated(old["ref"]) == (old["tag_object"], old["commit"]),
                    "MIGRATION_PIN_CHANGED")
        else:
            require(main_commit(bounded) == record["observed_main_commit"], "MIGRATION_MAIN_CHANGED")
    observer.recheck()
    require(verify_repository(bounded) == repo_id, "MIGRATION_REPOSITORY_CHANGED")
    if release is not None:
        require(release_info(bounded, requested) == release, "MIGRATION_RELEASE_CHANGED")

    # Final bounded byte checks for every selected pair, not just metadata.
    budget, watched = Budget(), []
    require(not any(aliases(p, names, budget) for p in (profile, staged, raw))
            and not any(aliases(path, {name}, budget) for name, (_, path) in historical.items()),
            "MIGRATION_ROOT_ALIAS")
    for record in records:
        name = record["id"]
        old_files = check_pair(historical[name][1] / name, profile / name,
                               record["old_proof"], budget, watched)
        new_files = check_pair(raw / name, staged / name, record["new_proof"], budget, watched)
        # These are verified public-tree paths, not a local file listing or diff.
        # The union describes replacement scope, not the shape of either copy.
        if record["kind"] == "UPGRADE_REVIEW":
            record["old_file_paths"] = old_files
            record["new_file_paths"] = new_files
        record["replacement_file_paths"] = sorted(set(old_files) | set(new_files))
        record["path_scope"] = "SKILL_RELATIVE"
    require(inspect(current, encoded) == before and lock.observed(current) == old_lock
            and lock.observed(incoming) == incoming_lock, "MIGRATION_LOCK_CHANGED")
    require([identity(metadata(ordinary_root(p))) for p in watched_roots] == root_ids
            and not any(aliases(p, names, budget) for p in (profile, staged, raw))
            and not any(aliases(path, {name}, budget) for name, (_, path) in historical.items()),
            "MIGRATION_ROOT_CHANGED")
    for path, rows in watched:
        recheck_tree(path, rows, budget)

    # Detached computation only. Preserve unselected entries and installedAt.
    desired_lock = desired_lock_bytes(old_obj, fresh_obj, names)
    result = {"schema_version": 1, "status": "HISTORICAL_MIGRATION_PLAN_ONLY",
              "repository": REPO, "repository_id": repo_id, "selection": "EXPLICIT",
              "selected_count": len(records), "catalog_ref": target["catalog_ref"],
              "catalog_tag_object": target["catalog_tag_object"], "catalog_commit": target["catalog_commit"],
              "profile_scope_sha256": profile_scope_fingerprint(current, root_ids[0], root_ids[len(roots)]),
              "scope_sha256": fingerprint([[str(p) for p in watched_roots], root_ids]),
              "release": release, "release_asset_attestation": "NOT_VERIFIED",
              "stage_isolation": "NOT_VERIFIED", "stage_install_event": "NOT_VERIFIED",
              "current_lock_sha256": lock.dig(old_lock), "incoming_lock_sha256": lock.dig(incoming_lock),
              "desired_lock_sha256": lock.dig(desired_lock), "records": records,
              "decision": "BLOCKED", "reason": "MIGRATION_APPLY_NOT_IMPLEMENTED",
              "apply_authorized": False, "exclusive_access": "NOT_VERIFIED",
              "publication": "IMMUTABLE_RELEASE_REOBSERVED" if release is not None else "NOT_VERIFIED",
              "desktop_discovery": "NOT_VERIFIED", "snapshot_atomic": False}
    result = {**result, "plan_sha256": fingerprint(result)}
    require(len(canonical(result)) <= 512 * 1024, "MIGRATION_REPORT_LIMIT")
    return result
