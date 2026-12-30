#!/usr/bin/env python3
"""Project declared ownership and read scopes onto the existing advisory planner."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys

from plan_work import plan_work
from plan_tasks import HELD, MAX_BYTES, PlanError, identifiers, overlaps, path_scope, require, unique_pairs

MAX_TASKS = 100
MAX_READ_SCOPES = 100
MAX_TOTAL_SCOPES = 512


def fingerprint(data):
    raw = json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def coordinate(data, context, max_active=2):
    # Validate the original DAG and write scopes with the canonical planner first.
    require(isinstance(data, dict) and isinstance(data.get("tasks"), list)
            and len(data["tasks"]) <= MAX_TASKS, "COORDINATION_LIMIT")
    plan_work(data, max_active)
    rows = {r["id"]: r for r in data["tasks"]}
    require(isinstance(context, dict) and set(context) ==
            {"schema_version", "actor", "snapshot_sha256", "observed_snapshot_sha256", "authorized", "tasks"}
            and type(context["schema_version"]) is int and context["schema_version"] == 1,
            "COORDINATION_SCHEMA")
    actor = identifiers([context["actor"]])[0]
    authorized = set(identifiers(context["authorized"]))
    require(authorized <= rows.keys(), "COORDINATION_AUTHORITY")
    require(context["snapshot_sha256"] == fingerprint(data)
            and context["observed_snapshot_sha256"] == context["snapshot_sha256"],
            "COORDINATION_STALE")
    details = context["tasks"]
    require(isinstance(details, dict) and set(details) == set(rows), "COORDINATION_TASKS")
    reads, writes, owners = {}, {}, {}
    total = 0
    for name, row in rows.items():
        item = details[name]
        require(isinstance(item, dict) and set(item) == {"owner", "read_scope"}, "COORDINATION_TASK")
        owners[name] = None if item["owner"] is None else identifiers([item["owner"]])[0]
        scope = item["read_scope"]
        require(isinstance(scope, list) and len(scope) <= MAX_READ_SCOPES, "COORDINATION_READ_SCOPE")
        reads[name] = {path_scope(p) for p in scope}
        require(len(reads[name]) == len(scope), "COORDINATION_READ_DUPLICATE")
        writes[name] = {path_scope(p) for p in row["write_scope"]}
        total += len(scope) + len(writes[name])
        require(total <= MAX_TOTAL_SCOPES, "COORDINATION_LIMIT")

    def rw_conflict(a, b):
        return (any(overlaps(x, y) for x in reads[a] for y in writes[b]) or
                any(overlaps(x, y) for x in writes[a] for y in reads[b]))

    suppressed = {}
    for name, row in rows.items():
        if row["status"] in {"READY", "CI_FAILED"}:
            if owners[name] != actor:
                suppressed[name] = {"reason": "OWNER_UNCONFIRMED_OR_OTHER", "conflicts": []}
            elif name not in authorized:
                suppressed[name] = {"reason": "AUTHORITY_NOT_DECLARED", "conflicts": []}

    held = {name for name, row in rows.items() if row["status"] in HELD}
    for _ in range(len(rows) + 1):
        projected = {"streams": data["streams"], "tasks": [
            {**r, "status": "WAIT_OWNER" if r["status"] == "CI_FAILED" else "BACKLOG"}
            if r["id"] in suppressed else dict(r) for r in data["tasks"]]}
        result = plan_work(projected, max_active)
        selected = []
        changed = False
        for item in result["selection"]:
            name = item["id"]
            conflicts = sorted(other for other in held | set(selected)
                               if other != name and rw_conflict(name, other))
            if conflicts:
                suppressed[name] = {"reason": "READ_WRITE_CONFLICT", "conflicts": conflicts}
                changed = True
                break
            selected.append(name)
        if not changed:
            return {"plan": result, "suppressed": suppressed, "scope": "ADVISORY_SNAPSHOT_NOT_A_LOCK",
                    "snapshot_authenticity": "NOT_VERIFIED", "execution_authorized": False,
                    "reobserve_before_action": True}
    raise PlanError("COORDINATION_LIMIT")


def read(path):
    with path.open("rb") as source:
        raw = source.read(MAX_BYTES + 1)
    require(len(raw) <= MAX_BYTES, "COORDINATION_LIMIT")
    return json.loads(raw, object_pairs_hook=unique_pairs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tasks", type=Path, required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--coordination", type=Path)
    mode.add_argument("--fingerprint", action="store_true")
    parser.add_argument("--max-active", type=int, default=2)
    args = parser.parse_args()
    try:
        data = read(args.tasks)
        if args.fingerprint:
            plan_work(data, args.max_active)
            result = {"snapshot_sha256": fingerprint(data), "authenticity": "NOT_VERIFIED"}
        else:
            result = coordinate(data, read(args.coordination), args.max_active)
    except (OSError, UnicodeError, ValueError, TypeError, RecursionError) as exc:
        print(str(exc) if isinstance(exc, PlanError) else "COORDINATION_INPUT_INVALID", file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
