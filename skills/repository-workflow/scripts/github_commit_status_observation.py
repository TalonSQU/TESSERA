#!/usr/bin/env python3
"""Collect bounded read-only PR commit statuses using the existing gh transport."""
import argparse
import json
import sys

from commit_status_observation import classify_statuses
from github_observation import make_cli_get
from github_pr_scope import observe_pr, require, validate_scope
from plan_tasks import unique_pairs

MAX_PAGES = 11


def collect_statuses(get, request):
    require(type(request) is dict and set(request) == {"scope", "expected"}, "PR_STATUS_REQUEST")
    scope = request["scope"]
    validate_scope(scope)
    simple = {k: scope[k] for k in ("repository_id", "target_sha")}
    classify_statuses({"scope": simple, "expected": request["expected"],
                       "observation": {**simple, "total_count": 0, "statuses": []}})
    before = observe_pr(get, scope)
    root = "/repos/" + scope["repository"]
    statuses, total = [], None
    for page in range(1, MAX_PAGES + 1):
        raw = get(root + "/commits/" + scope["target_sha"] + "/status?per_page=100&page=" + str(page))
        require(raw["sha"] == scope["target_sha"] and raw["repository"]["id"] == scope["repository_id"],
                "PR_STATUS_IDENTITY")
        count, rows = raw["total_count"], raw["statuses"]
        require(type(count) is int and 0 <= count <= 1000 and type(rows) is list and len(rows) <= 100,
                "PR_STATUS_PAGE")
        require(total is None or total == count, "PR_STATUS_COUNT_DRIFT")
        total = count
        for row in rows:
            statuses.append({"id": row["id"], "context": row["context"], "state": row["state"]})
        require(len(statuses) <= total, "PR_STATUS_COUNT_DRIFT")
        if not rows:
            break
    else:
        raise ValueError("PR_STATUS_PAGE_LIMIT")
    require(len(statuses) == total and observe_pr(get, scope) == before, "PR_STATUS_DRIFT")
    result = classify_statuses({"scope": simple, "expected": request["expected"],
                                "observation": {**simple, "total_count": total, "statuses": statuses}})
    return {"classification": result, "pr_number": scope["pr_number"], "base_sha": scope["base_sha"],
            "target_kind": before[0], "atomicity": "NOT_VERIFIED", "execution_authorized": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--timeout", type=int, default=30)
    parser.add_argument("--total-timeout", type=int, default=120)
    args = parser.parse_args()
    try:
        raw = sys.stdin.buffer.read(2 * 1024 * 1024 + 1)
        require(len(raw) <= 2 * 1024 * 1024, "PR_STATUS_INPUT_LIMIT")
        request = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_pairs)
        result = collect_statuses(make_cli_get(args.timeout, args.total_timeout), request)
    except (ValueError, UnicodeError, TypeError, KeyError, AttributeError, RecursionError, OSError):
        print(json.dumps({"decision": "BLOCKED", "execution_authorized": False}))
        return 2
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
