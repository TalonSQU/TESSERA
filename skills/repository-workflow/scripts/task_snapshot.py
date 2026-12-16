#!/usr/bin/env python3
"""Build a bounded advisory task snapshot from two normalized GitHub scans."""
from __future__ import annotations

import argparse
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
import sys

from plan_tasks import HELD, MAX_BYTES, PlanError, plan_cycle, require, unique_pairs

SHA = re.compile(r"[0-9a-f]{40}\Z")
REPO = re.compile(r"[A-Za-z0-9_.-]{1,100}/[A-Za-z0-9_.-]{1,100}\Z")
STAMP = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z\Z")
MAX_PAGES = 11  # at most 1000 items plus an explicit terminal empty page


def keys(value, expected):
    require(type(value) is dict and set(value) == set(expected.split()), "SNAPSHOT_SCHEMA")


def positive(value):
    return type(value) is int and 0 < value < 2**63


def stamp(value):
    require(type(value) is str and STAMP.fullmatch(value), "SNAPSHOT_TIME")
    try:
        return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ")
    except ValueError as exc:
        raise PlanError("SNAPSHOT_TIME") from exc


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=True,
                                     separators=(",", ":"), allow_nan=False).encode("ascii")).hexdigest()


def sha(value):
    return type(value) is str and SHA.fullmatch(value) is not None


def pages(value, repo, observed, pulls=False):
    require(type(value) is list and 1 <= len(value) <= MAX_PAGES, "SNAPSHOT_PAGE_LIMIT")
    rows, ids = {}, set()
    for index, page in enumerate(value, 1):
        keys(page, "page rows")
        require(type(page["page"]) is int and page["page"] == index and
                type(page["rows"]) is list and len(page["rows"]) <= 100,
                "SNAPSHOT_PAGE_SEQUENCE")
        require(bool(page["rows"]) == (index < len(value)), "SNAPSHOT_TERMINAL_PAGE")
        for row in page["rows"]:
            keys(row, "number id repository_id state updated_at head_sha base_sha" if pulls else
                 "number id repository_id state updated_at kind")
            number, ident = row["number"], row["id"]
            require(positive(number) and positive(ident) and positive(row["repository_id"]) and
                    row["repository_id"] == repo and row["state"] == "open", "SNAPSHOT_ITEM_IDENTITY")
            require(number not in rows and ident not in ids, "SNAPSHOT_DUPLICATE_ITEM")
            require(stamp(row["updated_at"]) <= observed, "SNAPSHOT_FUTURE_ITEM")
            if pulls:
                require(sha(row["head_sha"]) and sha(row["base_sha"]), "SNAPSHOT_PR_SHA")
            else:
                require(row["kind"] in ("issue", "pr"), "SNAPSHOT_ITEM_KIND")
            rows[number] = row
            ids.add(ident)
    require(len(rows) <= 1000, "SNAPSHOT_ITEM_LIMIT")
    return rows


def scan(data):
    keys(data, "repository repository_id head_before head_after observed_at open_count issues pulls")
    require(type(data["repository"]) is str and REPO.fullmatch(data["repository"]) and
            positive(data["repository_id"]), "SNAPSHOT_REPOSITORY")
    require(sha(data["head_before"]) and data["head_before"] == data["head_after"], "SNAPSHOT_HEAD_DRIFT")
    observed = stamp(data["observed_at"])
    issues = pages(data["issues"], data["repository_id"], observed)
    pulls = pages(data["pulls"], data["repository_id"], observed, pulls=True)
    require(type(data["open_count"]) is int and data["open_count"] == len(issues), "SNAPSHOT_COUNT_MISMATCH")
    require({n for n, row in issues.items() if row["kind"] == "pr"} == set(pulls), "SNAPSHOT_PR_COVERAGE")
    projection = {"repository": data["repository"], "repository_id": data["repository_id"],
                  "head": data["head_before"], "issues": [issues[n] for n in sorted(issues)],
                  "pulls": [pulls[n] for n in sorted(pulls)]}
    return projection, observed


def build(data, max_active=2, research_stream=None):
    keys(data, "schema_version first second streams assignments completed")
    require(type(data["schema_version"]) is int and data["schema_version"] == 1, "SNAPSHOT_VERSION")
    first, t1 = scan(data["first"])
    second, t2 = scan(data["second"])
    require(t1 <= t2, "SNAPSHOT_TIME_ORDER")
    require(first == second, "SNAPSHOT_OBSERVATION_DRIFT")
    items = {row["number"]: row for row in second["issues"]}
    assigned = set()
    tasks = []
    require(type(data["assignments"]) is list and len(data["assignments"]) <= 1000, "SNAPSHOT_ASSIGNMENTS")
    for binding in data["assignments"]:
        keys(binding, "number kind task")
        number = binding["number"]
        require(positive(number) and number in items and number not in assigned and
                binding["kind"] == items[number]["kind"], "SNAPSHOT_ASSIGNMENT_IDENTITY")
        task = binding["task"]
        require(type(task) is dict and "status" in task and task["status"] != "COMPLETE", "SNAPSHOT_OPEN_COMPLETE")
        if binding["kind"] == "pr":
            require(type(task["status"]) is str and task["status"] in HELD and
                    task.get("read_only") is False, "SNAPSHOT_PR_NOT_HELD")
        assigned.add(number)
        tasks.append(task)
    require(assigned == set(items), "SNAPSHOT_ASSIGNMENT_COVERAGE")
    completed = data["completed"]
    require(type(completed) is list and len(completed) <= 1000 and
            all(type(row) is dict and row.get("status") == "COMPLETE" for row in completed),
            "SNAPSHOT_COMPLETED_FORMAT")
    snapshot = {"streams": data["streams"], "tasks": tasks + completed}
    result = plan_cycle(snapshot, max_active, research_stream)
    return {"status": "OBSERVATIONS_MATCH", "repository": second["repository"],
            "repository_id": second["repository_id"], "head": second["head"],
            "observation_sha256": digest(second), "snapshot_sha256": digest(snapshot),
            "observed_at": data["second"]["observed_at"], "issue_count": len(items) - len(second["pulls"]),
            "pr_count": len(second["pulls"]), "snapshot": snapshot, "cycle": result,
            "scope": "SUPPLIED_REPEATED_OBSERVATIONS_ONLY", "source_authenticity": "NOT_VERIFIED",
            "atomicity": "NOT_VERIFIED", "policy_authority": "NOT_VERIFIED",
            "execution_authorized": False, "reobserve_before_action": True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--max-active", type=int, default=2)
    parser.add_argument("--research-stream")
    args = parser.parse_args()
    try:
        with args.input.open("rb") as source:
            raw = source.read(MAX_BYTES + 1)
        require(len(raw) <= MAX_BYTES, "SNAPSHOT_SIZE")
        data = json.loads(raw, object_pairs_hook=unique_pairs)
        result = build(data, args.max_active, args.research_stream)
    except (OSError, UnicodeError, ValueError, TypeError, RecursionError, KeyError) as exc:
        print(json.dumps({"status": "BLOCKED", "reason": str(exc) if isinstance(exc, PlanError)
                          else "SNAPSHOT_INPUT_INVALID", "execution_authorized": False}), file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=True, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
