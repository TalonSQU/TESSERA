#!/usr/bin/env python3
"""Bind supplied head-check observations to an advisory task snapshot."""
import json
import sys

from check_observation import classify
from plan_tasks import MAX_BYTES, unique_pairs
from task_snapshot import build, keys, positive, require, scan


def actionable_failure(data, result):
    """Only a complete, unambiguous set of terminal runs can suggest repair."""
    if result["decision"] != "REVIEW_CI":
        return False
    expected = {(r["name"], r["app_id"]) for r in data["expected"]}
    runs = [r for r in data["observation"]["runs"]
            if (r["name"], r["app_id"]) in expected]
    # classify has already rejected missing and ambiguous expected pairs.
    return (len(runs) == len(expected) and
            all(r["status"] == "completed" and
                r["conclusion"] in {"success", "failure", "timed_out"}
                for r in runs) and
            any(r["conclusion"] in {"failure", "timed_out"} for r in runs))


def plan(data):
    keys(data, "schema_version snapshot checks")
    require(type(data["schema_version"]) is int and data["schema_version"] == 1, "BIND_VERSION")
    snapshot, checks = data["snapshot"], data["checks"]
    # Validate the existing snapshot and assignments before using them.
    build(snapshot)
    observed, _ = scan(snapshot["second"])
    pulls = {row["number"]: row for row in observed["pulls"]}
    require(type(checks) is list and len(checks) <= len(pulls), "BIND_CHECKS")
    decisions = {}
    failures = set()
    for binding in checks:
        keys(binding, "pr_number base_sha data")
        number = binding["pr_number"]
        require(positive(number) and number in pulls and number not in decisions, "BIND_PR")
        result = classify(binding["data"])
        scope = result["scope"]
        pr = pulls[number]
        require(scope["repository_id"] == observed["repository_id"] and
                scope["pr_head"] == pr["head_sha"] and scope["target_sha"] == pr["head_sha"] and
                binding["base_sha"] == pr["base_sha"], "BIND_SCOPE_DRIFT")
        decisions[number] = result["decision"]
        if actionable_failure(binding["data"], result):
            failures.add(number)
    assignments = []
    for row in snapshot["assignments"]:
        if row["kind"] == "pr":
            # A pending observed check can justify waiting. No check-only result
            # establishes complete branch policy or grants integration authority.
            status = ("CI_FAILED" if row["number"] in failures else
                      "WAIT_CI" if decisions.get(row["number"]) == "WAIT_CI" else "BLOCKED")
            row = {**row, "task": {**row["task"], "status": status}}
        assignments.append(row)
    result = build({**snapshot, "assignments": assignments})
    return {"snapshot_plan": result, "check_decisions": [
                {"pr_number": number, "decision": decisions[number]} for number in sorted(decisions)],
            "unobserved_prs": sorted(set(pulls) - set(decisions)),
            "check_policy_verified": False, "execution_authorized": False}


def main():
    try:
        raw = sys.stdin.buffer.read(MAX_BYTES + 1)
        require(len(raw) <= MAX_BYTES, "BIND_INPUT_LIMIT")
        result = plan(json.loads(raw.decode("utf-8"), object_pairs_hook=unique_pairs))
        code = 0
    except (ValueError, UnicodeError, TypeError, KeyError, RecursionError, OSError):
        result, code = {"status": "BLOCKED", "execution_authorized": False}, 2
    print(json.dumps(result, sort_keys=True))
    return code


if __name__ == "__main__":
    sys.exit(main())
