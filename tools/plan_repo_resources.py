#!/usr/bin/env python3
"""Project declared GitHub effects into the existing team planner.

Advisory only. No GitHub calls, locks, commands, authority, or verification
of the declared operations, repository identities or snapshot freshness.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from plan_team_work import MAX_TASKS, plan_team_work
from plan_tasks import MAX_BYTES, PlanError, plan, require, unique_pairs
from pr_cycle_evidence import measure

REPO_ID = re.compile(r"[1-9][0-9]{0,19}\Z")
REF_RESOURCE = re.compile(r"repo-[1-9][0-9]{0,19}-refs\Z", re.I)
MAX_OPERATIONS = 16


def check_json_depth(raw, limit=64):
    """Bound nesting before decoding, ignoring delimiters inside JSON strings."""
    depth = 0
    quoted = escaped = False
    for byte in raw:
        if quoted:
            if escaped:
                escaped = False
            elif byte == 92:
                escaped = True
            elif byte == 34:
                quoted = False
        elif byte == 34:
            quoted = True
        elif byte in (91, 123):
            depth += 1
            if depth > limit:
                raise ValueError("JSON_DEPTH")
        elif byte in (93, 125):
            depth -= 1


# Use effect classes, not shell text or path heuristics. Includes opening PRs,
# ref auto-deletion, API contents writes and releases capable of creating tags.
REF_WRITES = frozenset({"BRANCH_CREATE", "BRANCH_UPDATE", "BRANCH_DELETE", "PUSH",
                       "TAG_CREATE", "TAG_UPDATE", "TAG_DELETE", "PR_OPEN", "PR_MERGE",
                       "PR_UPDATE_HEAD", "CONTENTS_WRITE", "RELEASE_PUBLISH"})
REMOTE = REF_WRITES | {"HISTORY_CI", "IMMUTABLE_READ", "LIVE_READ", "ISSUE_METADATA"}


def project(data, max_active=2):
    require(isinstance(data, dict) and set(data) == {"team", "operations"}, "REF_PLAN_FORMAT")
    team, ops = data["team"], data["operations"]
    require(isinstance(team, dict) and set(team) == {"plan", "actor", "assignments", "live_read_scope"},
            "REF_PLAN_TEAM")
    source = team["plan"]
    require(isinstance(source, dict) and isinstance(source.get("tasks"), list)
            and len(source["tasks"]) <= MAX_TASKS, "REF_PLAN_SIZE")
    plan(source)  # existing schema and dependency validation, not a second planner
    names = {row["id"] for row in source["tasks"]}
    require(isinstance(ops, dict) and set(ops) == names, "REF_PLAN_SELECTION")
    rows, derived = [], {}
    for original in source["tasks"]:
        name = original["id"]
        require(not any(REF_RESOURCE.fullmatch(r) for r in original["resources"]),
                "REF_PLAN_RESERVED_RESOURCE")
        effects = ops[name]
        require(isinstance(effects, list) and 1 <= len(effects) <= MAX_OPERATIONS,
                "REF_PLAN_OPERATIONS")
        resources, seen = set(), set()
        for item in effects:
            require(isinstance(item, dict) and set(item) == {"kind", "repository_id"},
                    "REF_PLAN_OPERATION")
            kind, rid = item["kind"], item["repository_id"]
            require(isinstance(kind, str), "REF_PLAN_KIND")
            if kind == "OFFLINE_ONLY":
                require(rid is None and len(effects) == 1, "REF_PLAN_OFFLINE")
            else:
                require(kind in REMOTE, "REF_PLAN_KIND")
                require(isinstance(rid, str) and REPO_ID.fullmatch(rid), "REF_PLAN_REPOSITORY")
                if kind in REF_WRITES:
                    require(not original["read_only"], "REF_PLAN_WRITE_DECLARED_READ_ONLY")
                if kind in REF_WRITES or kind == "HISTORY_CI":
                    resources.add(f"repo-{rid}-refs")
            require((kind, rid) not in seen, "REF_PLAN_DUPLICATE_OPERATION")
            seen.add((kind, rid))
        derived[name] = sorted(resources)
        rows.append({**original, "resources": [*original["resources"], *derived[name]]})
    result = plan_team_work({**team, "plan": {**source, "tasks": rows}}, max_active)
    return {**result, "derived_ref_resources": derived,
            "operation_effects": "DECLARED_NOT_VERIFIED", "repository_identity": "NOT_VERIFIED",
            "ref_lock": "NOT_ACQUIRED"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--tasks", type=Path)
    mode.add_argument("--timeline", type=Path, help="supplied PR timeline JSON array")
    parser.add_argument("--max-active", type=int, default=2)
    args = parser.parse_args()
    try:
        with (args.timeline or args.tasks).open("rb") as source:
            raw = source.read(MAX_BYTES + 1)
        require(len(raw) <= MAX_BYTES, "PLAN_SIZE")
        check_json_depth(raw)
        data = json.loads(raw, object_pairs_hook=unique_pairs)
        result = measure(data) if args.timeline else project(data, args.max_active)
    except (OSError, UnicodeError, ValueError, TypeError, RecursionError) as exc:
        print(str(exc) if isinstance(exc, PlanError) else "REF_PLAN_INPUT_INVALID", file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
