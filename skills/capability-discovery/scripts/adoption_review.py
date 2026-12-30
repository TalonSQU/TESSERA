#!/usr/bin/env python3
"""Summarize an existing Evidence Core report for adoption review."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

from adoption_binding import bind, read
from adoption_plan import PlanError, require

STATES = {"CONFLICTING", "FAIL_RECORDED", "PASS_RECORDED", "STALE", "NOT_VERIFIED"}
BUCKETS = ("pass", "fail", "stale", "unbound", "scope_mismatch", "indirect", "not_run")


def review(plan, register, report):
    binding = bind(plan, register)
    require(type(report) is dict and type(report.get("schema_version")) is int
            and report["schema_version"] == 1 and report.get("status") == "REGISTER_VALIDATED"
            and report.get("register_sha256") == binding["register_sha256"]
            and report.get("snapshot_id") == register["snapshot"]["id"], "REPORT_MISMATCH")
    expected = {row["id"]: row for row in register["criteria"]}
    rows = report.get("criteria")
    require(type(rows) is list and len(rows) == len(expected)
            and type(report.get("criteria_total")) is int
            and report["criteria_total"] == len(expected), "REPORT_CRITERIA")
    evidence = {row["id"]: row for row in register["evidence"]}
    snapshot = register["snapshot"]
    seen, blocked = set(), []
    for row in rows:
        require(type(row) is dict and type(row.get("id")) is str and row["id"] in expected
                and row["id"] not in seen and row.get("scope") == expected[row["id"]]["scope"]
                and type(row.get("state")) is str and row["state"] in STATES, "REPORT_CRITERIA")
        seen.add(row["id"])
        refs = set(expected[row["id"]]["evidence_ids"])
        classified = []
        for bucket in BUCKETS:
            values = row.get(bucket)
            require(type(values) is list and all(type(x) is str for x in values),
                    "REPORT_REFERENCES")
            classified.extend(values)
        require(len(classified) == len(set(classified)) and set(classified) == refs, "REPORT_REFERENCES")
        direct_passes = all(
            evidence[key].get("kind") == "CHECK" and evidence[key].get("result") == "PASS"
            and evidence[key].get("snapshot_id") == snapshot["id"]
            and evidence[key].get("fingerprint") == snapshot["fingerprint"]
            and evidence[key].get("scope") == row["scope"] for key in refs)
        if (row["state"] != "PASS_RECORDED" or not row["pass"]
                or any(row[b] for b in BUCKETS if b != "pass") or not direct_passes):
            blocked.append(row["id"])
    return {"status": "REVIEW_REQUIRED" if blocked else "READY_FOR_REVIEW",
            "register_sha256": binding["register_sha256"], "stage": plan["subject"]["stage"],
            "unresolved_criteria": sorted(blocked), "source_authenticity": "NOT_VERIFIED",
            "authorization_granted": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--register", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    try:
        result = review(read(args.plan), read(args.register), read(args.report))
        code = 0 if result["status"] == "READY_FOR_REVIEW" else 2
    except PlanError as exc:
        result, code = {"status": "BLOCKED", "reason": str(exc), "authorization_granted": False}, 2
    except (OSError, UnicodeError, ValueError, TypeError, RecursionError):
        result, code = {"status": "BLOCKED", "reason": "INPUT_INVALID", "authorization_granted": False}, 2
    print(json.dumps(result, sort_keys=True))
    return code


if __name__ == "__main__":
    sys.exit(main())
