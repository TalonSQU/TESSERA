#!/usr/bin/env python3
"""Classify supplied GitHub check runs for one explicit target. Never merge."""
import json
import re
import sys

SHA = re.compile(r"[0-9a-f]{40}\Z")
OPEN = {"queued", "in_progress", "requested", "waiting", "pending"}
CONCLUSIONS = {"action_required", "cancelled", "failure", "neutral", "skipped",
               "stale", "startup_failure", "success", "timed_out"}


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def number(value):
    return type(value) is int and 0 < value < 2**53


def sha(value):
    return isinstance(value, str) and SHA.fullmatch(value) is not None


def name(value):
    return (isinstance(value, str) and 0 < len(value) <= 256
            and all(c.isprintable() for c in value) and value.strip() == value)


def classify(data):
    require(isinstance(data, dict) and set(data) == {"scope", "expected", "observation"}, "CHECK_SCHEMA")
    scope, expected, observation = data["scope"], data["expected"], data["observation"]
    require(isinstance(scope, dict) and set(scope) == {"repository_id", "pr_head", "target_sha"}
            and number(scope["repository_id"]) and sha(scope["pr_head"]) and sha(scope["target_sha"]),
            "CHECK_SCOPE")
    require(isinstance(expected, list) and 1 <= len(expected) <= 128, "CHECK_EXPECTED")
    wanted = set()
    for row in expected:
        require(isinstance(row, dict) and set(row) == {"name", "app_id"}
                and name(row["name"]) and number(row["app_id"]), "CHECK_EXPECTED")
        key = (row["name"], row["app_id"])
        require(key not in wanted, "CHECK_EXPECTED_DUPLICATE")
        wanted.add(key)
    require(isinstance(observation, dict) and set(observation) ==
            {"repository_id", "target_sha", "total_count", "runs"}, "CHECK_OBSERVATION")
    require(number(observation["repository_id"]) and observation["repository_id"] == scope["repository_id"]
            and observation["target_sha"] == scope["target_sha"], "CHECK_IDENTITY")
    runs, count = observation["runs"], observation["total_count"]
    require(type(count) is int and 0 <= count <= 1000 and isinstance(runs, list)
            and len(runs) == count, "CHECK_COVERAGE")
    seen, matched = set(), {}
    for row in runs:
        require(isinstance(row, dict) and set(row) ==
                {"id", "name", "app_id", "head_sha", "status", "conclusion"}, "CHECK_RUN")
        require(number(row["id"]) and row["id"] not in seen and name(row["name"])
                and number(row["app_id"]), "CHECK_RUN_ID")
        seen.add(row["id"])
        require(row["head_sha"] == scope["target_sha"], "CHECK_TARGET_MISMATCH")
        status, conclusion = row["status"], row["conclusion"]
        require(isinstance(status, str) and (status in OPEN or status == "completed"), "CHECK_STATUS")
        require((status == "completed" and isinstance(conclusion, str) and conclusion in CONCLUSIONS)
                or (status in OPEN and conclusion is None), "CHECK_CONCLUSION")
        key = (row["name"], row["app_id"])
        if key in wanted:
            matched.setdefault(key, []).append(row)
    states = []
    for key in sorted(wanted):
        rows = matched.get(key, [])
        state = ("MISSING" if not rows else "AMBIGUOUS" if len(rows) != 1 else
                 "WAIT" if rows[0]["status"] != "completed" else
                 "SUCCESS" if rows[0]["conclusion"] == "success" else "REVIEW")
        states.append({"name": key[0], "app_id": key[1], "state": state})
    values = {row["state"] for row in states}
    decision = ("REOBSERVE" if values & {"MISSING", "AMBIGUOUS"} else
                "REVIEW_CI" if "REVIEW" in values else "WAIT_CI" if "WAIT" in values
                else "SUCCESS_RECORDED")
    return {"decision": decision, "checks": states, "scope": scope,
            "source_authenticity": "NOT_VERIFIED", "target_relation": "NOT_VERIFIED",
            "required_policy": "NOT_VERIFIED", "commit_statuses": "NOT_CHECKED",
            "execution_authorized": False, "reobserve_before_action": True}


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "CHECK_DUPLICATE_KEY")
        result[key] = value
    return result


def main():
    try:
        raw = sys.stdin.buffer.read(2 * 1024 * 1024 + 1)
        require(len(raw) <= 2 * 1024 * 1024, "CHECK_INPUT_LIMIT")
        result = classify(json.loads(raw.decode("utf-8"), object_pairs_hook=unique))
        code = 0
    except (ValueError, UnicodeError, TypeError, RecursionError, OSError):
        result, code = {"decision": "BLOCKED", "execution_authorized": False}, 2
    print(json.dumps(result, sort_keys=True))
    return code


if __name__ == "__main__":
    sys.exit(main())
