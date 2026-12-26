#!/usr/bin/env python3
"""Advisory, offline coordination of explicitly requested workflow outcomes."""
from __future__ import annotations

import json
import re
import sys

MAX_BYTES = 65536
SHA = re.compile(r"[0-9a-f]{40}\Z")
GOALS = {"research", "audit", "document", "issues", "sync"}
GRANTS = {"write_files", "create_issues", "commit", "run_checks",
          "push_pr", "merge", "sync_local"}
ORDER = ("research", "audit", "document", "issues", "verify", "push_pr",
         "ci", "merge", "main_ci", "tag", "sync_local")
REQUIRES = {"document": "write_files", "issues": "create_issues",
            "prepare_candidate": "commit", "verify": "run_checks",
            "push_pr": "push_pr", "merge": "merge", "sync_local": "sync_local"}
OBSERVE = {"ci", "main_ci", "tag"}
STATUSES = {"PASS", "FAIL", "WAIT", "NOT_VERIFIED"}
FIELDS = {"schema_version", "goals", "grants", "base_sha", "candidate_sha",
          "merge_sha", "tag_required", "evidence"}


class RouteError(ValueError):
    pass


def require(condition, code):
    if not condition:
        raise RouteError(code)


def unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "ROUTE_DUPLICATE_KEY")
        result[key] = value
    return result


def names(value, allowed, code):
    require(type(value) is list and all(type(x) is str and x in allowed for x in value)
            and len(value) == len(set(value)), code)
    return set(value)


def valid_sha(value):
    return type(value) is str and SHA.fullmatch(value) is not None


def decide(data):
    """Return one recommendation. Evidence and grants are caller assertions only."""
    require(type(data) is dict and set(data) == FIELDS and
            type(data["schema_version"]) is int and data["schema_version"] == 1,
            "ROUTE_SCHEMA")
    goals = names(data["goals"], GOALS, "ROUTE_GOALS")
    grants = names(data["grants"], GRANTS, "ROUTE_GRANTS")
    require(bool(goals) and type(data["tag_required"]) is bool, "ROUTE_GOALS")
    base, candidate, merged = (data[k] for k in ("base_sha", "candidate_sha", "merge_sha"))
    require(valid_sha(base) and (candidate is None or valid_sha(candidate)) and
            (merged is None or valid_sha(merged)), "ROUTE_SHA")
    require(merged is None or candidate is not None, "ROUTE_SHA")
    rows = data["evidence"]
    require(type(rows) is list and len(rows) <= 128, "ROUTE_EVIDENCE")
    evidence = {}
    for row in rows:
        require(type(row) is dict and set(row) == {"stage", "sha", "status", "reference"},
                "ROUTE_EVIDENCE")
        stage, sha, status, ref = (row[k] for k in ("stage", "sha", "status", "reference"))
        require(type(stage) is str and stage in ORDER and valid_sha(sha) and
                type(status) is str and status in STATUSES and type(ref) is str and
                0 < len(ref) <= 256 and ref.isprintable(), "ROUTE_EVIDENCE")
        require((stage, sha) not in evidence, "ROUTE_DUPLICATE_EVIDENCE")
        evidence[stage, sha] = status

    stages = [s for s in ORDER if
              (s in {"research", "audit", "document", "issues"} and s in goals) or
              ("sync" in goals and s in {"verify", "push_pr", "ci", "merge",
                                         "main_ci", "sync_local"}) or
              ("sync" in goals and data["tag_required"] and s == "tag")]

    def result(stage=None, action=None, reason=None):
        return {"stages": stages, "next": None if stage is None else
                {"stage": stage, "action": action, "reason": reason},
                "scope": "ADVISORY_SNAPSHOT_NOT_A_LOCK", "execution_authorized": False,
                "reobserve_before_action": True}

    def run(stage):
        grant = REQUIRES.get(stage)
        if grant and grant not in grants:
            return result(stage, "BLOCKED", "MISSING_GRANT_" + grant.upper())
        return result(stage, "RUN", "REQUESTED_STAGE")

    for stage in stages:
        if stage == "verify" and candidate is None:
            return run("prepare_candidate")
        if stage in {"research", "audit", "document", "issues"}:
            subject = base
        elif stage in {"verify", "push_pr", "ci", "merge"}:
            subject = candidate
        else:
            subject = merged
        if subject is None:
            return result(stage, "RECONCILE", "MISSING_MERGE_IDENTITY")
        status = evidence.get((stage, subject))
        if status == "PASS":
            continue
        if status == "FAIL":
            return result(stage, "REPAIR", "FAILED_EVIDENCE")
        if status in {"WAIT", "NOT_VERIFIED"} or stage in OBSERVE:
            return result(stage, "OBSERVE", "EVIDENCE_REQUIRED")
        return run(stage)
    return result()


def main():
    try:
        raw = sys.stdin.buffer.read(MAX_BYTES + 1)
        require(0 < len(raw) <= MAX_BYTES, "ROUTE_SIZE")
        result = decide(json.loads(raw, object_pairs_hook=unique_pairs))
    except (RouteError, ValueError, UnicodeError, RecursionError) as exc:
        code = str(exc) if isinstance(exc, RouteError) else "ROUTE_JSON"
        print(json.dumps({"error": code}))
        return 2
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
