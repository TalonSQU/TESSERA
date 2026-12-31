#!/usr/bin/env python3
"""Collect bounded read-only PR check observations using the existing gh transport."""
import argparse
import json
import sys

from check_observation import classify, number, sha
from github_observation import make_cli_get
from plan_tasks import unique_pairs
from task_snapshot import REPO

MAX_PAGES = 11


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def collect_checks(get, request):
    require(isinstance(request, dict) and set(request) == {"scope", "expected"}, "PR_CHECK_REQUEST")
    scope = request["scope"]
    require(isinstance(scope, dict) and set(scope) ==
            {"repository", "repository_id", "pr_number", "pr_head", "base_sha", "target_sha"},
            "PR_CHECK_SCOPE")
    repo = scope["repository"]
    require(isinstance(repo, str) and REPO.fullmatch(repo) and
            all(part not in (".", "..") for part in repo.split("/")) and
            number(scope["repository_id"]) and number(scope["pr_number"]) and
            all(sha(scope[k]) for k in ("pr_head", "base_sha", "target_sha")), "PR_CHECK_SCOPE")
    simple = {k: scope[k] for k in ("repository_id", "pr_head", "target_sha")}
    # Validate the supplied expected policy before any network request.
    classify({"scope": simple, "expected": request["expected"],
              "observation": {"repository_id": scope["repository_id"],
                              "target_sha": scope["target_sha"], "total_count": 0, "runs": []}})
    root = "/repos/" + repo

    def metadata():
        info = get(root)
        require(info["id"] == scope["repository_id"] and
                isinstance(info["full_name"], str) and info["full_name"].casefold() == repo.casefold(),
                "PR_CHECK_REPOSITORY")
        pr = get(root + "/pulls/" + str(scope["pr_number"]))
        require(pr["number"] == scope["pr_number"] and pr["state"] == "open" and
                pr["merged"] is False and pr["base"]["repo"]["id"] == scope["repository_id"] and
                pr["head"]["sha"] == scope["pr_head"] and pr["base"]["sha"] == scope["base_sha"],
                "PR_CHECK_PR_DRIFT")
        if scope["target_sha"] == scope["pr_head"]:
            relation = "HEAD"
        else:
            require(pr["mergeable"] is True and pr["merge_commit_sha"] == scope["target_sha"],
                    "PR_CHECK_TARGET")
            relation = "TEST_MERGE"
        return relation, pr.get("merge_commit_sha")

    before = metadata()
    runs, total = [], None
    for page in range(1, MAX_PAGES + 1):
        raw = get(root + "/commits/" + scope["target_sha"] +
                  "/check-runs?filter=latest&per_page=100&page=" + str(page))
        count, rows = raw["total_count"], raw["check_runs"]
        require(type(count) is int and 0 <= count <= 1000 and isinstance(rows, list) and
                len(rows) <= 100, "PR_CHECK_PAGE")
        require(total is None or total == count, "PR_CHECK_COUNT_DRIFT")
        total = count
        for row in rows:
            require(isinstance(row.get("app"), dict), "PR_CHECK_APP")
            runs.append({"id": row["id"], "name": row["name"], "app_id": row["app"]["id"],
                         "head_sha": row["head_sha"], "status": row["status"],
                         "conclusion": row["conclusion"]})
        require(len(runs) <= total, "PR_CHECK_COUNT_DRIFT")
        if not rows:
            break
    else:
        raise ValueError("PR_CHECK_PAGE_LIMIT")
    require(len(runs) == total and metadata() == before, "PR_CHECK_DRIFT")
    result = classify({"scope": simple, "expected": request["expected"],
                       "observation": {"repository_id": scope["repository_id"],
                                       "target_sha": scope["target_sha"],
                                       "total_count": total, "runs": runs}})
    return {"classification": result, "pr_number": scope["pr_number"],
            "base_sha": scope["base_sha"], "target_kind": before[0],
            "atomicity": "NOT_VERIFIED", "execution_authorized": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--timeout", type=int, default=30)
    parser.add_argument("--total-timeout", type=int, default=120)
    args = parser.parse_args()
    try:
        raw = sys.stdin.buffer.read(2 * 1024 * 1024 + 1)
        require(len(raw) <= 2 * 1024 * 1024, "PR_CHECK_INPUT_LIMIT")
        request = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_pairs)
        result = collect_checks(make_cli_get(args.timeout, args.total_timeout), request)
    except (ValueError, UnicodeError, TypeError, KeyError, AttributeError, RecursionError, OSError):
        print(json.dumps({"decision": "BLOCKED", "execution_authorized": False}))
        return 2
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
