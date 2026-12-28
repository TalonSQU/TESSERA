#!/usr/bin/env python3
"""UP02-P03: bounded, read-only Codex user-scope CLI preview.

No skill install, staging, apply, profile creation, or release publication.
Invoke only from an independently trusted exact source checkout.
"""
from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys

from catalog_index import (CatalogError, GitObservation, REPO, gh_transport,
                           require, release_info, resolve, selection, verify_repository, version)
from profile_plan import (Budget, aliases, disjoint, identity, metadata, ordinary_root,
                          read_resolution, recheck_tree)
from profile_update_inspect import inspect
from profile_batch import preflight
from profile_migration import (plan as migration_plan, review_forward_binding,
                               recheck_forward_profile_scope)
from skill_tree import snapshot_raw
import profile_lock as lock
import stat


def encoded(obj):
    return (json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False)
            + "\n").encode("utf-8")


def preview(get, agents_root, *, scope, operation, skills=(), all_skills=False,
            catalog_version=None):
    """Use actual resolver + metadata inspector; never infer verified local bytes."""
    require(scope == "codex-user" and operation in ("install", "update"), "CLI_SCOPE")
    names = selection(skills, all_skills)
    if catalog_version is not None:
        version(catalog_version)
    root = ordinary_root(agents_root)
    require(root.name == ".agents", "CLI_SCOPE")
    profile = ordinary_root(root / "skills")
    ids = [identity(metadata(p)) for p in (root, profile)]
    bounded = GitObservation(get).fresh
    repo_id = verify_repository(bounded)
    release = release_info(bounded, catalog_version)
    target = resolve(bounded, release["tag"][1:], skills=skills, all_skills=all_skills,
                     operation=operation)
    raw = encoded(target)
    target = read_resolution(raw)
    require(target["operation"] == operation and
            target["catalog_ref"] == "refs/tags/" + release["tag"]
            and target["selection"] == ("ALL" if all_skills else "EXPLICIT")
            and (all_skills or {r["id"] for r in target["skills"]} == names),
            "CLI_TARGET_SELECTION")
    before = inspect(root, raw, allow_install=operation == "install")
    # Reobserve the exact released tag and independent pins after profile reads.
    observer = GitObservation(bounded)
    require(observer.annotated(target["catalog_ref"]) ==
            (target["catalog_tag_object"], target["catalog_commit"]), "CLI_TARGET_CHANGED")
    for row in target["skills"]:
        require(observer.annotated(row["ref"]) == (row["tag_object"], row["commit"]),
                "CLI_TARGET_CHANGED")
    observer.recheck()
    require(release_info(bounded, catalog_version) == release
            and verify_repository(bounded) == repo_id, "CLI_RELEASE_CHANGED")
    require(inspect(root, raw, allow_install=operation == "install") == before
            and [identity(metadata(ordinary_root(p))) for p in (root, profile)] == ids,
            "CLI_PROFILE_CHANGED")
    decisions = []
    for row in before["decisions"]:
        # Existing metadata alone never establishes SKIP, UPDATE, or INSTALL.
        result = dict(row)
        if operation == "install" and row.get("installed") is not None:
            result["operation_guard"] = "EXISTING_COPY_NO_REPLACEMENT"
        decisions.append(result)
    report = {"schema_version": 1, "status": "DRY_RUN_METADATA_ONLY",
              "scope": scope, "operation": operation, "repository": REPO,
              "repository_id": repo_id, "release": release,
              "release_metadata": "IMMUTABLE_REOBSERVED",
              "release_asset_attestation": "NOT_VERIFIED",
              "catalog_ref": target["catalog_ref"], "catalog_commit": target["catalog_commit"],
              "catalog_tag_object": target["catalog_tag_object"], "pins": target["skills"],
              "selection": target["selection"], "selected_count": target["selected_count"],
              "unselected_count": target["unselected_count"], "decisions": decisions,
              "lock_sha256": before["lock_sha256"],
              "profile_scope_sha256": hashlib.sha256(encoded([str(root), ids])).hexdigest(),
              "decision": "BLOCKED", "reason": "VERIFIED_STAGING_AND_APPLY_NOT_IMPLEMENTED",
              "apply_authorized": False, "local_bytes": "NOT_VERIFIED",
              "affected_files": "NOT_VERIFIED", "exclusive_access": "NOT_VERIFIED",
              "desktop_discovery": "NOT_VERIFIED", "snapshot_atomic": False}
    return {**report, "observation_sha256": hashlib.sha256(encoded(report)).hexdigest()}


def resolution_from_observation(observation):
    """Internal use only, from this invocation's fresh preview, not a saved receipt."""
    return encoded({"status": "RESOLVED", "repository": observation["repository"],
                    "catalog_ref": observation["catalog_ref"],
                    "catalog_tag_object": observation["catalog_tag_object"],
                    "catalog_commit": observation["catalog_commit"],
                    "skills": observation["pins"], "operation": observation["operation"],
                    "selection": observation["selection"],
                    "catalog_skill_count": observation["selected_count"] + observation["unselected_count"],
                    "selected_count": observation["selected_count"],
                    "unselected_count": observation["unselected_count"],
                    "install_authorized": False})


def expected_operations(observation):
    """Only normal canonical pinned copies; historical migration is separate."""
    pins = {row["id"]: row for row in observation["pins"]}
    expected = {}
    for row in observation["decisions"]:
        name = row["id"]
        target = pins[name]
        if row["decision"] == "INSTALL_CANDIDATE" and row["reason"] == "ABSENT_OBSERVED":
            expected[name] = "install"
            continue
        old = row.get("installed")
        require(isinstance(old, dict) and row.get("lock") == "METADATA_AGREES"
                and old["source"] == REPO and old["metadata_kind"] == "PINNED_METADATA",
                "CLI_STAGED_METADATA_BLOCKED")
        require(version(old["version"]) <= version(target["version"]), "CLI_STAGED_DOWNGRADE")
        if old["version"] == target["version"]:
            require(old["tree"] == target["tree"] and old["pin"] == target["ref"],
                    "CLI_STAGED_SAME_VERSION_CONFLICT")
            expected[name] = "skip"
        else:
            require(observation["operation"] == "update", "CLI_STAGED_INSTALL_EXISTING")
            expected[name] = "update"
    require(set(expected) == set(pins), "CLI_STAGED_SELECTION")
    return expected


def public_inventory(raw, rows, budget, watched):
    """Report only paths from independently matched raw trees."""
    result = {}
    require(not aliases(raw, {row["id"] for row in rows}, budget), "CLI_STAGED_RAW_ALIAS")
    for row in rows:
        path = raw / row["id"]
        v, tree, digest, entries = snapshot_raw(path, budget)
        require((v, tree) == (row["version"], row["tree"]), "CLI_STAGED_RAW_CHANGED")
        if "raw_sha256" in row:
            require(digest == row["raw_sha256"], "CLI_STAGED_RAW_CHANGED")
        result[row["id"]] = {"raw_sha256": digest,
                             "files": sorted(n for n, info in entries.items()
                                             if stat.S_ISREG(info.st_mode))}
        watched.append((path, entries))
    return result


def staged_preview(get, agents_root, stage_agents_root, stage_raw, *,
                   scope, operation, skills=(), all_skills=False, catalog_version=None,
                   baseline_version=None, baseline_agents_root=None, baseline_raw=None):
    """Plan a normal pinned update with independently supplied external stages.

    No installation, repair, filesystem writes, or proof of stage isolation.
    A valid review digest never conveys apply permission.
    """
    require(scope == "codex-user" and operation in ("install", "update"), "CLI_SCOPE")
    selection(skills, all_skills)
    if catalog_version is not None:
        version(catalog_version)
    prior_inputs = (baseline_version, baseline_agents_root, baseline_raw)
    require(all(x is None for x in prior_inputs) or
            (operation == "update" and all(x is not None for x in prior_inputs)),
            "CLI_STAGED_BASELINE_INPUT")
    if baseline_version is not None:
        version(baseline_version)
    current, incoming, raw = map(ordinary_root, (agents_root, stage_agents_root, stage_raw))
    require(current.name == incoming.name == ".agents", "CLI_SCOPE")
    profile, stage = map(ordinary_root, (current / "skills", incoming / "skills"))
    roots = [current, incoming, raw]
    old_root = old_stage = old_raw = None
    if baseline_version is not None:
        old_root, old_raw = map(ordinary_root, (baseline_agents_root, baseline_raw))
        require(old_root.name == ".agents", "CLI_SCOPE")
        old_stage = ordinary_root(old_root / "skills")
        roots.extend((old_root, old_raw))
    disjoint(roots)
    watched_roots = roots + [profile, stage] + ([old_stage] if old_stage is not None else [])
    ids = [identity(metadata(p)) for p in watched_roots]
    bounded = GitObservation(get).fresh
    options = dict(scope=scope, operation=operation, skills=skills, all_skills=all_skills,
                   catalog_version=catalog_version)
    observed = preview(bounded, current, **options)
    expected = expected_operations(observed)
    updates = sorted(n for n, action in expected.items() if action == "update")
    require(bool(updates) == (old_root is not None), "CLI_STAGED_BASELINE_REQUIRED")
    resolution = resolution_from_observation(observed)
    previous = None
    if updates:
        require(version(baseline_version) < version(observed["release"]["tag"][1:]),
                "CLI_STAGED_BASELINE_RELEASE")
        previous_options = dict(scope=scope, operation="update", skills=updates,
                                catalog_version=baseline_version)
        previous = preview(bounded, current, **previous_options)
        require(previous["lock_sha256"] == observed["lock_sha256"]
                and expected_operations(previous) == {n: "skip" for n in updates},
                "CLI_STAGED_BASELINE_MISMATCH")
    previous_resolution = None if previous is None else resolution_from_observation(previous)
    original, fresh = lock.observed(current), lock.observed(incoming)
    old_lock = None if old_root is None else lock.observed(old_root)
    require(lock.dig(original) == observed["lock_sha256"] and fresh is not None
            and (old_root is None or old_lock is not None), "CLI_STAGED_LOCK_REQUIRED")

    def check():
        contract = preflight(profile, stage, raw, resolution, baseline=old_stage,
                             baseline_raw=old_raw, baseline_resolution=previous_resolution)
        actual = {r["id"]: r["operation"] for r in contract["records"]}
        actual.update({r["id"]: "skip" for r in contract["skipped"]})
        require(actual == expected, "CLI_STAGED_ACTION_CHANGED")
        desired = lock.plan(original, fresh, old_lock, contract, previous_resolution)
        return contract, lock.dig(desired)

    first, desired_lock = check()
    # Repeat live resolution and metadata after filesystem comparison, then
    # repeat the bounded full preflight. No assertion of atomicity.
    require(preview(bounded, current, **options) == observed, "CLI_STAGED_TARGET_CHANGED")
    if previous is not None:
        require(preview(bounded, current, **previous_options) == previous,
                "CLI_STAGED_BASELINE_CHANGED")
    # Capture path scope before the final full verification so the raw trees
    # (including old modes) also have to survive that last comparison.
    budget, watched = Budget(), []
    incoming_files = public_inventory(raw, first["pins"], budget, watched)
    old_files = {} if previous is None else public_inventory(
        old_raw, previous["pins"], budget, watched)
    second, after_lock = check()
    require(second == first and after_lock == desired_lock, "CLI_STAGED_PLAN_CHANGED")
    actions = []
    for pin in second["pins"]:
        name = pin["id"]
        action = expected[name]
        files = set(incoming_files[name]["files"]) | set(old_files.get(name, {}).get("files", []))
        actions.append({"id": name, "action": action.upper(),
                        "replacement_file_paths": [] if action == "skip" else sorted(files),
                        "path_scope": "SKILL_RELATIVE", "new_raw_sha256": incoming_files[name]["raw_sha256"],
                        "old_raw_sha256": old_files.get(name, {}).get("raw_sha256")})
    require(lock.observed(current) == original and lock.observed(incoming) == fresh
            and (old_root is None or lock.observed(old_root) == old_lock)
            and [identity(metadata(ordinary_root(p))) for p in watched_roots] == ids
            and not aliases(raw, set(incoming_files), budget)
            and (old_raw is None or not aliases(old_raw, set(old_files), budget)),
            "CLI_STAGED_LOCK_OR_ROOT_CHANGED")
    for path, rows in watched:
        recheck_tree(path, rows, budget)
    report = {"schema_version": 1, "status": "DRY_RUN_STAGED_PLAN_ONLY",
              "scope": scope, "operation": operation, "repository": REPO,
              "repository_id": observed["repository_id"], "release": observed["release"],
              "catalog_ref": observed["catalog_ref"], "catalog_commit": observed["catalog_commit"],
              "catalog_tag_object": observed["catalog_tag_object"],
              "selection": observed["selection"], "selected_count": observed["selected_count"],
              "unselected_count": observed["unselected_count"], "actions": actions,
              "target_proofs": second["pins"], "replacement_records": second["records"],
              "skipped": second["skipped"],
              "baseline_release": None if previous is None else previous["release"],
              "baseline_pins": [] if previous is None else previous["pins"],
              "baseline_catalog_commit": None if previous is None else previous["catalog_commit"],
              "baseline_catalog_tag_object": None if previous is None else previous["catalog_tag_object"],
              "current_lock_sha256": lock.dig(original), "incoming_lock_sha256": lock.dig(fresh),
              "baseline_lock_sha256": lock.dig(old_lock), "desired_lock_sha256": desired_lock,
              "scope_sha256": hashlib.sha256(encoded([[str(p) for p in watched_roots], ids])).hexdigest(),
              "decision": "BLOCKED", "reason": "STAGING_ISOLATION_AND_APPLY_NOT_ACCEPTED",
              "apply_authorized": False, "exclusive_access": "NOT_VERIFIED",
              "stage_isolation": "NOT_VERIFIED", "stage_install_event": "NOT_VERIFIED",
              "release_asset_attestation": "NOT_VERIFIED", "desktop_discovery": "NOT_VERIFIED",
              "snapshot_atomic": False}
    digest = hashlib.sha256(encoded(report)).hexdigest()
    result = {**report, "review_sha256": digest}
    require(len(encoded(result)) <= 512 * 1024, "CLI_STAGED_REPORT_LIMIT")
    return result


def history_inputs(items, *, operation, skills, all_skills):
    """Match one independently acquired anchor/raw root to every explicit ID."""
    require(operation == "update" and not all_skills, "CLI_HISTORY_SELECTION")
    names = selection(skills, False)
    require(isinstance(items, list) and len(items) == len(names), "CLI_HISTORY_SELECTION")
    result = {}
    for item in items:
        require(isinstance(item, (list, tuple)) and len(item) == 3, "CLI_HISTORY_INPUT")
        name, anchor, path = item
        require(isinstance(name, str) and name in names and name not in result,
                "CLI_HISTORY_SELECTION")
        version(anchor)
        raw = pathlib.Path(path)
        require(raw.is_absolute() and ".." not in raw.parts, "CLI_HISTORY_RAW_PATH")
        result[name] = (anchor, raw)
    require(set(result) == names, "CLI_HISTORY_SELECTION")
    return result


def historical_preview(get, agents_root, stage_agents_root, stage_raw, *,
                       scope, operation, skills=(), all_skills=False,
                       catalog_version=None, history):
    require(scope == "codex-user", "CLI_SCOPE")
    selected = history_inputs(history, operation=operation, skills=skills, all_skills=all_skills)
    # This path does not reinterpret any historical result as a normal plan.
    # The migration library reobserves release/refs before its final byte checks.
    return migration_plan(get, agents_root, stage_agents_root, stage_raw,
                          catalog_version=catalog_version, history=selected,
                          require_published=True)


def historical_forward_binding(plan, agents_root, stage_agents_root, *, plan_sha256, scope_sha256):
    """Check freshly observed historical inputs. This never grants apply authority."""
    before = lock.observed(agents_root)
    incoming = lock.observed(stage_agents_root)
    result = review_forward_binding(encoded(plan), before, incoming,
        expected_plan_sha256=plan_sha256, expected_profile_scope_sha256=scope_sha256)
    recheck_forward_profile_scope(agents_root, scope_sha256)
    return {**result, "profile_root_identity_rechecked": True}


def deferred_review(plan, resume_digest):
    """Wrap a freshly recomputed staged plan; a digest never grants write authority."""
    require(isinstance(plan, dict) and plan.get("apply_authorized") is False,
            "CLI_REVIEW_PLAN")
    field = {"DRY_RUN_STAGED_PLAN_ONLY": "review_sha256",
             "HISTORICAL_MIGRATION_PLAN_ONLY": "plan_sha256"}.get(plan.get("status"))
    require(field is not None and isinstance(plan.get(field), str), "CLI_REVIEW_PLAN")
    digest = hashlib.sha256(encoded({k: v for k, v in plan.items() if k != field})).hexdigest()
    require(hmac.compare_digest(digest, plan[field]), "CLI_REVIEW_CHANGED")
    if resume_digest is not None:
        require(hmac.compare_digest(digest, resume_digest), "CLI_REVIEW_CHANGED")
    return {"schema_version": 1,
            "status": "WAITING_RESTART" if resume_digest is None else "REVIEW_REVALIDATED",
            "review_sha256": digest, "plan": plan, "restart_observed": "NOT_VERIFIED",
            "exclusive_access": "NOT_VERIFIED", "apply_authorized": False}


class Parser(argparse.ArgumentParser):
    def error(self, message):
        # Do not echo arbitrary arguments or local paths in diagnostics.
        self.exit(2, "BLOCKED: CLI_ARGUMENTS\n")


def main(argv=None):
    parser = Parser(description=__doc__)
    parser.add_argument("operation", choices=("install", "update"))
    parser.add_argument("--scope", required=True, choices=("codex-user",))
    parser.add_argument("--agents-root", type=pathlib.Path,
                        help="Explicit .agents root; defaults to the current user's home")
    parser.add_argument("--gh", type=pathlib.Path,
                        help="Trusted GitHub CLI executable; defaults to gh on PATH")
    parser.add_argument("--version", help="Exact published immutable catalog version; default latest Release")
    parser.add_argument("--stage-agents-root", type=pathlib.Path)
    parser.add_argument("--stage-raw", type=pathlib.Path)
    parser.add_argument("--baseline-version")
    parser.add_argument("--baseline-agents-root", type=pathlib.Path)
    parser.add_argument("--baseline-raw", type=pathlib.Path)
    parser.add_argument("--history", action="append", nargs=3, default=[],
                        metavar=("SKILL", "ANCHOR_VERSION", "RAW_ROOT"),
                        help="Historical update only; one anchor/raw root per explicit --skill")
    select = parser.add_mutually_exclusive_group(required=True)
    select.add_argument("--all", action="store_true")
    select.add_argument("--skill", action="append", default=[])
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true")
    mode.add_argument("--apply", action="store_true", help="Not implemented; fails before I/O")
    review = parser.add_mutually_exclusive_group()
    review.add_argument("--defer-review", action="store_true",
                        help="Return a staged review digest for later revalidation")
    review.add_argument("--resume-review-sha256",
                        help="Recompute a staged review and compare its previous digest")
    parser.add_argument("--bind-forward-plan-sha256",
                        help="Compare a freshly recomputed historical plan with this digest")
    parser.add_argument("--bind-profile-scope-sha256",
                        help="Compare the historical plan's profile scope digest")
    args = parser.parse_args(argv)
    try:
        require(not args.apply, "CLI_APPLY_NOT_IMPLEMENTED")
        selection(args.skill, args.all)
        if args.version is not None:
            version(args.version)
        staged = (args.stage_agents_root, args.stage_raw)
        binding = (args.bind_forward_plan_sha256, args.bind_profile_scope_sha256)
        if any(value is not None for value in binding):
            require(all(isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value)
                        for value in binding), "CLI_FORWARD_BIND_DIGEST")
            require(bool(args.history) and args.operation == "update" and
                    not args.defer_review and args.resume_review_sha256 is None,
                    "CLI_FORWARD_BIND_INPUT")
        if args.defer_review or args.resume_review_sha256 is not None:
            require(args.operation == "update" and all(p is not None for p in staged),
                    "CLI_REVIEW_INPUT")
            require(args.resume_review_sha256 is None or
                    re.fullmatch(r"[0-9a-f]{64}", args.resume_review_sha256),
                    "CLI_REVIEW_DIGEST")
        prior = (args.baseline_version, args.baseline_agents_root, args.baseline_raw)
        require(all(p is None for p in staged) or all(p is not None for p in staged),
                "CLI_STAGED_INPUT")
        require(all(p is None for p in prior) or
                (all(p is not None for p in prior) and all(p is not None for p in staged)
                 and args.operation == "update"), "CLI_STAGED_BASELINE_INPUT")
        if args.history:
            require(all(p is not None for p in staged) and all(p is None for p in prior),
                    "CLI_HISTORY_INPUT")
            history_inputs(args.history, operation=args.operation,
                           skills=args.skill, all_skills=args.all)
        agents_root = args.agents_root if args.agents_root is not None else pathlib.Path.home() / ".agents"
        gh = args.gh
        if gh is None:
            found = shutil.which("gh")
            require(found is not None and pathlib.Path(found).is_absolute(), "CLI_GH_UNAVAILABLE")
            gh = pathlib.Path(found).resolve()
            require(not gh.is_relative_to(pathlib.Path(__file__).resolve().parents[1])
                    and gh.parent != pathlib.Path.cwd().resolve()
                    and (os.name != "nt" or gh.suffix.lower() == ".exe"), "CLI_GH_UNTRUSTED_LOCATION")
        transport = gh_transport(gh, releases=True,
                                 cwd=pathlib.Path(__file__).resolve().parent)
        options = dict(scope=args.scope, operation=args.operation, skills=args.skill,
                       all_skills=args.all, catalog_version=args.version)
        if args.history:
            result = historical_preview(transport, agents_root, *staged,
                                        **options, history=args.history)
        elif args.stage_agents_root is None:
            result = preview(transport, agents_root, **options)
        else:
            result = staged_preview(transport, agents_root, *staged, **options,
                                    baseline_version=args.baseline_version,
                                    baseline_agents_root=args.baseline_agents_root,
                                    baseline_raw=args.baseline_raw)
        if args.defer_review or args.resume_review_sha256 is not None:
            result = deferred_review(result, args.resume_review_sha256)
        if args.bind_forward_plan_sha256 is not None:
            result = historical_forward_binding(result, agents_root, args.stage_agents_root,
                plan_sha256=args.bind_forward_plan_sha256,
                scope_sha256=args.bind_profile_scope_sha256)
    except (OSError, ValueError, TypeError, KeyError, RecursionError, subprocess.SubprocessError) as exc:
        code = str(exc) if isinstance(exc, CatalogError) else ""
        print("BLOCKED: " + (code if re.fullmatch(r"[A-Z][A-Z0-9_]{0,80}", code)
                             else "CLI_RUNTIME"), file=sys.stderr)
        return 2
    print(json.dumps(result, sort_keys=True))
    return 0  # Successful read-only observation, never approval or applied update.


if __name__ == "__main__":
    sys.exit(main())
