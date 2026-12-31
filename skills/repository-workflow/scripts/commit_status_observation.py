#!/usr/bin/env python3
"""Classify supplied combined commit statuses without granting merge authority."""
import json
import sys

from check_observation import name, number, require, sha, unique

LIMIT = 2 * 1024 * 1024
STATES = {"success", "pending", "failure", "error"}


def classify_statuses(data):
    require(type(data) is dict and set(data) == {"scope", "expected", "observation"}, "STATUS_SCHEMA")
    scope, expected, obs = data["scope"], data["expected"], data["observation"]
    require(type(scope) is dict and set(scope) == {"repository_id", "target_sha"}
            and number(scope["repository_id"]) and sha(scope["target_sha"]), "STATUS_SCOPE")
    require(type(expected) is list and 1 <= len(expected) <= 128 and
            all(name(x) for x in expected) and len(set(expected)) == len(expected), "STATUS_EXPECTED")
    require(type(obs) is dict and set(obs) == {"repository_id", "target_sha", "total_count", "statuses"}
            and number(obs["repository_id"]) and obs["repository_id"] == scope["repository_id"]
            and obs["target_sha"] == scope["target_sha"], "STATUS_IDENTITY")
    rows, count = obs["statuses"], obs["total_count"]
    require(type(count) is int and 0 <= count <= 1000 and type(rows) is list and len(rows) == count,
            "STATUS_COVERAGE")
    seen_ids, by_context = set(), {}
    for row in rows:
        require(type(row) is dict and set(row) == {"id", "context", "state"} and
                number(row["id"]) and row["id"] not in seen_ids and name(row["context"]) and
                type(row["state"]) is str and row["state"] in STATES and
                row["context"] not in by_context, "STATUS_ROW")
        seen_ids.add(row["id"])
        by_context[row["context"]] = row["state"]
    results = [{"context": context, "state": by_context.get(context, "missing")}
               for context in sorted(expected)]
    values = {r["state"] for r in results}
    decision = ("REOBSERVE" if "missing" in values else "REVIEW_STATUS" if values & {"failure", "error"}
                else "WAIT_STATUS" if "pending" in values else "SUCCESS_RECORDED")
    return {"decision": decision, "statuses": results, "scope": scope,
            "source_authenticity": "NOT_VERIFIED", "required_policy": "NOT_VERIFIED",
            "execution_authorized": False, "reobserve_before_action": True}


def main():
    try:
        raw = sys.stdin.buffer.read(LIMIT + 1)
        require(len(raw) <= LIMIT, "STATUS_INPUT_LIMIT")
        result = classify_statuses(json.loads(raw.decode("utf-8"), object_pairs_hook=unique))
        code = 0
    except (ValueError, UnicodeError, TypeError, RecursionError, OSError):
        result, code = {"decision": "BLOCKED", "execution_authorized": False}, 2
    print(json.dumps(result, sort_keys=True))
    return code


if __name__ == "__main__":
    sys.exit(main())
