#!/usr/bin/env python3
"""Read-only diagnostics against one independently observed historical skill tree."""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import stat
import sys
import subprocess

from catalog_index import (CatalogError, REPO, LEGACY_REPO, REPO_ID, gh_transport,
                           observe_historical_pin, observe_floating_main, resolve, require, version,
                           verify_repository)
from gh_stage import _compare_known_header
from profile_plan import (Budget, disjoint, identity, inventory, metadata, ordinary_root,
                          read_file, recheck_ancestors, recheck_tree)
from skill_tree import snapshot_raw


def observe_candidate(get, *, skill, skill_version, anchor_version, recorded_tree):
    """Resolve an annotated catalog tag without asserting installation origin."""
    version(anchor_version)
    catalog = resolve(get, anchor_version, skills=[skill], operation="update")
    require(len(catalog["skills"]) == 1, "DIAGNOSTIC_CANDIDATE")
    row = catalog["skills"][0]
    require(row["id"] == skill and row["version"] == skill_version
            and row["tree"] == recorded_tree, "DIAGNOSTIC_CANDIDATE")
    return {"status": "CATALOG_CANDIDATE_OBSERVED", "skill": row,
            "historical_anchor": {"ref": catalog["catalog_ref"],
                                  "tag_object": catalog["catalog_tag_object"],
                                  "commit": catalog["catalog_commit"]}}


def diagnose(get, installed, raw, *, skill, skill_version, anchor_version, recorded_tree,
             source, observed_ref=None, untracked=False):
    """Report only confirmed public paths; no lock, ownership or apply proof."""
    require(source in (REPO, LEGACY_REPO), "DIAGNOSTIC_SOURCE")
    require(type(untracked) is bool and (not untracked or observed_ref is None),
            "DIAGNOSTIC_MODE")
    require(not untracked or source == REPO, "DIAGNOSTIC_CANDIDATE_SOURCE")
    roots = [ordinary_root(p) for p in (installed, raw)]
    disjoint(roots)
    root_ids = [identity(metadata(p)) for p in roots]
    common = dict(skill=skill, skill_version=skill_version, anchor_version=anchor_version,
                  recorded_tree=recorded_tree)
    if untracked:
        observe = lambda: observe_candidate(get, **common)
    elif observed_ref is None:
        observe = lambda: observe_historical_pin(get, **common)
    else:
        observe = lambda: observe_floating_main(get, **common, observed_ref=observed_ref)
    require(verify_repository(get) == REPO_ID, "DIAGNOSTIC_REPOSITORY")
    before = observe()
    row = before["skill"]
    require(row["id"] == skill and row["version"] == skill_version
            and row["tree"] == recorded_tree, "DIAGNOSTIC_OBSERVATION")
    budget, captured = Budget(), {}
    v, tree, raw_digest, raw_rows = snapshot_raw(raw, budget, capture=captured)
    require((v, tree) == (skill_version, recorded_tree), "DIAGNOSTIC_RAW_TREE")
    local_rows = inventory(installed, budget)
    files = {}
    local_hashes = {}
    for name in sorted(captured):
        info = local_rows.get(name)
        original = raw_rows[name]
        if info is None:
            files[name] = "MISSING"
        elif not stat.S_ISREG(info.st_mode):
            files[name] = "TYPE_DIFFERS"
        elif stat.S_IMODE(info.st_mode) != stat.S_IMODE(original.st_mode):
            files[name] = "MODE_DIFFERS"
        else:
            recheck_ancestors(installed, installed / name, local_rows)
            data = read_file(installed / name, info, budget)
            local_hashes[name] = hashlib.sha256(data).digest()
            if name == "SKILL.md" and not untracked:
                try:
                    _compare_known_header(captured[name], data, row, source=source,
                                          pinned=observed_ref is None)
                except (ValueError, KeyError, TypeError):
                    files[name] = "CONTENT_DIFFERS"
                else:
                    # The installer adds tracking metadata and the parser
                    # normalizes header/body whitespace. This is semantic
                    # equivalence under that parser, not byte equality.
                    files[name] = "HEADER_EQUIVALENT"
            else:
                files[name] = "MATCH" if data == captured[name] else "CONTENT_DIFFERS"
    unexpected = bool(set(local_rows) - set(raw_rows))
    after = observe()
    # Ignore call counts, which are transport bookkeeping.
    require(all(before.get(k) == after.get(k) for k in
                ("status", "skill", "historical_anchor", "observed_main_commit", "repository_id"))
            and verify_repository(get) == REPO_ID, "DIAGNOSTIC_REF_CHANGED")
    require([identity(metadata(ordinary_root(p))) for p in roots] == root_ids,
            "DIAGNOSTIC_ROOT_CHANGED")
    # Timestamps can be restored on Windows. Re-enumerate before reading
    # anything, then compare bytes only for previously confirmed public paths.
    # These sequential observations still cannot exclude concurrent writers.
    for root, first_rows in ((raw, raw_rows), (installed, local_rows)):
        current_rows = inventory(root, budget)
        require(set(current_rows) == set(first_rows)
                and all(identity(current_rows[name]) == identity(info)
                        for name, info in first_rows.items()), "DIAGNOSTIC_TREE_CHANGED")
    for root, rows, names, expected in (
            (raw, raw_rows, captured, lambda name, data: data == captured[name]),
            (installed, local_rows, local_hashes,
             lambda name, data: hashlib.sha256(data).digest() == local_hashes[name])):
        for name in sorted(names):
            budget.check()
            recheck_ancestors(root, root / name, rows)
            require(expected(name, read_file(root / name, rows[name], budget)),
                    "DIAGNOSTIC_BYTES_CHANGED")
    recheck_tree(raw, raw_rows, budget)
    recheck_tree(installed, local_rows, budget)
    return {"schema_version": 1, "status": "HISTORICAL_FILE_DIAGNOSTIC_ONLY",
            "skill": skill, "skill_version": skill_version, "tree": tree,
            "ref": row["ref"], "tag_object": row["tag_object"], "commit": row["commit"],
            "historical_anchor": before["historical_anchor"],
            "observed_main_commit": before.get("observed_main_commit"),
            "declared_source": source, "raw_sha256": raw_digest,
            "comparison_mode": "UNTRACKED_RAW_BYTES" if untracked else "TRACKED_HEADER",
            "installed_provenance": "NOT_VERIFIED",
            "files": files, "unexpected_entries": unexpected,
            "decision": "BLOCKED", "apply_authorized": False,
            "lockfile": "NOT_VERIFIED", "exclusive_access": "NOT_VERIFIED",
            "snapshot_atomic": False}


class Parser(argparse.ArgumentParser):
    def error(self, message):
        self.exit(2, "BLOCKED: DIAGNOSTIC_ARGUMENTS\n")


def main():
    parser = Parser(description=__doc__)
    parser.add_argument("--gh", type=pathlib.Path, required=True)
    parser.add_argument("--installed-skill", type=pathlib.Path, required=True)
    parser.add_argument("--raw-skill", type=pathlib.Path, required=True)
    parser.add_argument("--skill", required=True)
    parser.add_argument("--skill-version", required=True)
    parser.add_argument("--anchor-version", required=True)
    parser.add_argument("--recorded-tree", required=True)
    parser.add_argument("--source", choices=(REPO, LEGACY_REPO), required=True)
    parser.add_argument("--floating-ref", choices=("main", "refs/heads/main"))
    parser.add_argument("--untracked", action="store_true",
                        help="Compare candidate raw bytes without claiming installed provenance")
    args = parser.parse_args()
    try:
        report = diagnose(gh_transport(args.gh), args.installed_skill, args.raw_skill,
                          skill=args.skill, skill_version=args.skill_version,
                          anchor_version=args.anchor_version, recorded_tree=args.recorded_tree,
                          source=args.source, observed_ref=args.floating_ref, untracked=args.untracked)
    except (OSError, ValueError, TypeError, KeyError, RecursionError, subprocess.SubprocessError):
        print("BLOCKED: DIAGNOSTIC_INPUT_OR_OBSERVATION", file=sys.stderr)
        return 2
    print(json.dumps(report, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
