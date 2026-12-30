#!/usr/bin/env python3
"""Review supplied integration evidence without merging or granting permission."""
from __future__ import annotations

import json
import sys
import unicodedata

from ci_evidence import SHA, matches
from plan_release_manager import unique

MAX_BYTES = 262144


def require(ok, code):
    if not ok:
        raise ValueError(code)


def fields(value, expected):
    require(type(value) is dict and set(value) == set(expected), "INTEGRATION_SCHEMA")


def sha(value):
    return matches(SHA, value) and value != "0" * 40


def number(value):
    return type(value) is int and 0 < value < 2**53


def label(value):
    return (type(value) is str and 0 < len(value) <= 128 and value.strip() == value
            and not any(unicodedata.category(c).startswith("C") for c in value))


def policy(value):
    fields(value, ("checks", "approvals", "eligible_approvers"))
    require(type(value["approvals"]) is int and 0 <= value["approvals"] <= 20,
            "INTEGRATION_POLICY")
    eligible = value["eligible_approvers"]
    require(type(eligible) is list and len(eligible) <= 100 and all(number(x) for x in eligible)
            and len(set(eligible)) == len(eligible) and value["approvals"] <= len(eligible),
            "INTEGRATION_POLICY")
    checks = value["checks"]
    require(type(checks) is list and 0 < len(checks) <= 64, "INTEGRATION_POLICY")
    keys = set()
    for check in checks:
        fields(check, ("name", "app_id"))
        require(label(check["name"]) and number(check["app_id"]), "INTEGRATION_POLICY")
        key = (check["name"], check["app_id"])
        require(key not in keys, "INTEGRATION_POLICY")
        keys.add(key)
    return keys


def review(contract, observed):
    fields(contract, ("schema_version", "repository_id", "base_ref", "base_sha", "head_sha",
                      "candidate_sha", "candidate_kind", "policy"))
    fields(observed, ("schema_version", "repository_id", "base_ref", "base_sha", "head_sha",
                      "candidate_sha", "candidate_parents", "policy", "checks", "reviews",
                      "mergeable", "actor_authorized", "rules_complete"))
    for row in (contract, observed):
        require(type(row["schema_version"]) is int and row["schema_version"] == 1
                and number(row["repository_id"]) and label(row["base_ref"])
                and all(sha(row[k]) for k in ("base_sha", "head_sha", "candidate_sha")),
                "INTEGRATION_IDENTITY")
    require(contract["candidate_kind"] in ("HEAD", "MERGE"), "INTEGRATION_CANDIDATE")
    require(contract["base_sha"] != contract["head_sha"] and
            (contract["candidate_kind"] != "MERGE" or
             contract["candidate_sha"] not in (contract["base_sha"], contract["head_sha"])),
            "INTEGRATION_CANDIDATE")
    required = policy(contract["policy"])
    policy(observed["policy"])
    reasons = set()
    if any(contract[k] != observed[k] for k in
           ("repository_id", "base_ref", "base_sha", "head_sha", "candidate_sha", "policy")):
        reasons.add("SOURCE_OR_POLICY_CHANGED")
    if observed["base_sha"] == observed["head_sha"] or (
            contract["candidate_kind"] == "MERGE" and
            observed["candidate_sha"] in (observed["base_sha"], observed["head_sha"])):
        reasons.add("CANDIDATE_MISMATCH")
    parents = observed["candidate_parents"]
    require(type(parents) is list and len(parents) <= 2 and all(sha(p) for p in parents),
            "INTEGRATION_CANDIDATE")
    if contract["candidate_kind"] == "HEAD":
        if observed["candidate_sha"] != observed["head_sha"] or parents:
            reasons.add("CANDIDATE_MISMATCH")
    elif parents != [observed["base_sha"], observed["head_sha"]]:
        reasons.add("CANDIDATE_MISMATCH")
    require(observed["mergeable"] in (True, False, None)
            and (observed["mergeable"] is None or type(observed["mergeable"]) is bool)
            and type(observed["actor_authorized"]) is bool
            and type(observed["rules_complete"]) is bool, "INTEGRATION_AUTHORITY")
    if observed["mergeable"] is not True:
        reasons.add("MERGEABILITY_UNCONFIRMED")
    if not observed["rules_complete"]:
        reasons.add("RULES_INCOMPLETE")
    if not observed["actor_authorized"]:
        reasons.add("AUTHORITY_NOT_DECLARED")
    checks = observed["checks"]
    require(type(checks) is list and len(checks) <= 256, "INTEGRATION_CHECKS")
    results = {}
    for check in checks:
        fields(check, ("name", "app_id", "sha", "status", "conclusion"))
        require(label(check["name"]) and number(check["app_id"]) and sha(check["sha"])
                and label(check["status"])
                and (check["conclusion"] is None or label(check["conclusion"])),
                "INTEGRATION_CHECKS")
        key = (check["name"], check["app_id"])
        require(key not in results, "INTEGRATION_DUPLICATE_CHECK")
        results[key] = check
    for key in required:
        check = results.get(key)
        if (not check or check["sha"] != observed["candidate_sha"]
                or check["status"] != "completed" or check["conclusion"] != "success"):
            reasons.add("REQUIRED_CHECK_UNCONFIRMED")
    reviews = observed["reviews"]
    require(type(reviews) is list and len(reviews) <= 100, "INTEGRATION_REVIEWS")
    actors, approvals = set(), set()
    for item in reviews:
        fields(item, ("actor_id", "state", "head_sha"))
        require(number(item["actor_id"]) and sha(item["head_sha"])
                and item["state"] in ("APPROVED", "CHANGES_REQUESTED", "DISMISSED",
                                      "COMMENTED", "PENDING"), "INTEGRATION_REVIEWS")
        require(item["actor_id"] not in actors, "INTEGRATION_DUPLICATE_REVIEW")
        actors.add(item["actor_id"])
        if item["state"] == "CHANGES_REQUESTED":
            reasons.add("CHANGES_REQUESTED")
        if (item["state"] == "APPROVED" and item["head_sha"] == observed["head_sha"]
                and item["actor_id"] in contract["policy"]["eligible_approvers"]):
            approvals.add(item["actor_id"])
    if len(approvals) < contract["policy"]["approvals"]:
        reasons.add("APPROVALS_UNCONFIRMED")
    return {"status": "BLOCKED" if reasons else "REVIEW_MATCH_RECORDED",
            "reasons": sorted(reasons), "current_approvals": len(approvals),
            "evidence_authenticity": "NOT_VERIFIED", "merge_authorized": False}


def main():
    try:
        raw = sys.stdin.buffer.read(MAX_BYTES + 1)
        require(len(raw) <= MAX_BYTES, "INTEGRATION_LIMIT")
        data = json.loads(raw.decode("utf-8"), object_pairs_hook=unique)
        fields(data, ("contract", "observed"))
        result = review(data["contract"], data["observed"])
        code = 0 if result["status"] == "REVIEW_MATCH_RECORDED" else 2
    except (ValueError, TypeError, UnicodeError, RecursionError, OSError):
        result, code = {"status": "BLOCKED", "reason": "INTEGRATION_INPUT_INVALID",
                        "merge_authorized": False}, 2
    print(json.dumps(result, sort_keys=True))
    return code


if __name__ == "__main__":
    sys.exit(main())
