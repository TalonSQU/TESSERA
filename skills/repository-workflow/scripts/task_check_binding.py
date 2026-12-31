#!/usr/bin/env python3
"""Bind supplied head-check observations to an advisory task snapshot."""
import json
import sys

from check_observation import classify
from commit_status_observation import classify_statuses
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
    require(type(data) is dict and type(data.get("schema_version")) is int and
            data["schema_version"] in (1, 2), "BIND_VERSION")
    version = data["schema_version"]
    keys(data, "schema_version snapshot checks" + (" status_checks" if version == 2 else ""))
    snapshot, checks = data["snapshot"], data["checks"]
    # Validate the existing snapshot and assignments before using them.
    build(snapshot)
    observed, _ = scan(snapshot["second"])
    pulls = {row["number"]: row for row in observed["pulls"]}
    require(type(checks) is list and len(checks) <= len(pulls), "BIND_CHECKS")
    decisions = {}
    failures = set()
    status_results = {}
    status_ready = set()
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
    if version == 2:
        bindings = data["status_checks"]
        require(type(bindings) is list and len(bindings) <= len(pulls), "BIND_STATUS_CHECKS")
        for binding in bindings:
            keys(binding, "pr_number base_sha data")
            number = binding["pr_number"]
            require(positive(number) and number in decisions and number not in status_results, "BIND_STATUS_PR")
            result = classify_statuses(binding["data"])
            scope, pr = result["scope"], pulls[number]
            require(scope["repository_id"] == observed["repository_id"] and
                    scope["target_sha"] == pr["head_sha"] and binding["base_sha"] == pr["base_sha"],
                    "BIND_STATUS_SCOPE_DRIFT")
            status_results[number] = result
            if all(r["state"] in {"success", "failure", "error"} for r in result["statuses"]):
                status_ready.add(number)
    assignments = []
    for row in snapshot["assignments"]:
        if row["kind"] == "pr":
            # A pending observed check can justify waiting. No check-only result
            # establishes complete branch policy or grants integration authority.
            number = row["number"]
            check = decisions.get(number)
            status = ("CI_FAILED" if number in failures else
                      "WAIT_CI" if check == "WAIT_CI" else "BLOCKED")
            if version == 2:
                external = status_results.get(number, {}).get("decision")
                if check not in {"SUCCESS_RECORDED", "WAIT_CI"} and number not in failures:
                    status = "BLOCKED"
                elif external in {None, "REOBSERVE"}:
                    status = "BLOCKED"
                elif check == "WAIT_CI" or external == "WAIT_STATUS":
                    status = "WAIT_CI" if (external != "REVIEW_STATUS" and number not in failures) else "BLOCKED"
                elif number not in status_ready:
                    status = "BLOCKED"
                elif number in failures or external == "REVIEW_STATUS":
                    status = "CI_FAILED"
                else:
                    status = "BLOCKED"
            row = {**row, "task": {**row["task"], "status": status}}
        assignments.append(row)
    result = build({**snapshot, "assignments": assignments})
    response = {"snapshot_plan": result, "check_decisions": [
                {"pr_number": number, "decision": decisions[number]} for number in sorted(decisions)],
            "unobserved_prs": sorted(set(pulls) - set(decisions)),
            "check_policy_verified": False, "execution_authorized": False}
    if version == 2:
        response["status_decisions"] = [{"pr_number": n, "decision": status_results[n]["decision"]}
                                        for n in sorted(status_results)]
        response["unobserved_status_prs"] = sorted(set(pulls) - set(status_results))
    return response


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
