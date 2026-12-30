#!/usr/bin/env python3
"""Compare supplied research results with a pinned plan; never search."""
from __future__ import annotations

import json
import sys

from citation_map import (MAX_BYTES, MapError, evaluate, fields, ident, require, unique_pairs)
from research_plan import prepare


def reconcile(data):
    fields(data, ("schema_version", "plan", "plan_sha256", "citation_map", "question_claims",
                  "search_log", "stop_reason"))
    require(type(data["schema_version"]) is int and data["schema_version"] == 1, "COVERAGE_VERSION")
    plan = prepare(data["plan"], data["plan_sha256"])
    require(type(data["plan_sha256"]) is str, "COVERAGE_PLAN")
    citations = evaluate(data["citation_map"])
    questions = {row["id"] for row in data["plan"]["subquestions"]}
    claims = {row["id"]: row for row in citations["claims"]}
    sources = {row["id"] for row in data["citation_map"]["sources"]}
    links = data["question_claims"]
    require(type(links) is dict and set(links) <= questions, "COVERAGE_QUESTIONS")
    result = []
    for question in sorted(questions):
        refs = links.get(question, [])
        require(type(refs) is list and len(refs) <= 64, "COVERAGE_CLAIMS")
        refs = [ident(ref) for ref in refs]
        require(len(set(refs)) == len(refs) and set(refs) <= claims.keys(), "COVERAGE_CLAIMS")
        result.append({"question": question, "claims": sorted(refs),
                       "states": [claims[ref]["state"] for ref in sorted(refs)],
                       "link_state": "DECLARED" if refs else "MISSING"})
    log = data["search_log"]
    budget = data["plan"]["stop"]
    require(type(log) is list and len(log) <= budget["max_queries"]
            and len(sources) <= budget["max_sources"], "COVERAGE_BUDGET")
    query_ids, logged_sources = set(), set()
    for row in log:
        fields(row, ("id", "question", "sources"))
        key, question = ident(row["id"]), ident(row["question"])
        require(key not in query_ids and question in questions, "COVERAGE_QUERY")
        query_ids.add(key)
        refs = row["sources"]
        require(type(refs) is list and len(refs) <= 64, "COVERAGE_SOURCES")
        refs = [ident(ref) for ref in refs]
        require(len(set(refs)) == len(refs) and set(refs) <= sources, "COVERAGE_SOURCES")
        logged_sources.update(refs)
    reason = data["stop_reason"]
    require(reason in ("CONDITION_REPORTED", "BUDGET_REPORTED", "INTERRUPTED"), "COVERAGE_STOP")
    if reason == "BUDGET_REPORTED":
        require(len(log) == budget["max_queries"] or len(sources) == budget["max_sources"],
                "COVERAGE_STOP")
    return {"status": "DECLARATIONS_RECONCILED", "plan_sha256": plan["plan_sha256"],
            "map_sha256": citations["map_sha256"], "questions": result,
            "queries_recorded": len(log), "sources_recorded": len(sources),
            "unlogged_sources": sorted(sources - logged_sources), "stop_reason": reason,
            "search_execution": "NOT_VERIFIED", "coverage": "NOT_VERIFIED",
            "source_independence": "NOT_VERIFIED", "authorization_granted": False}


def main():
    try:
        raw = sys.stdin.buffer.read(MAX_BYTES + 1)
        require(len(raw) <= MAX_BYTES, "COVERAGE_LIMIT")
        result = reconcile(json.loads(raw.decode("utf-8"), object_pairs_hook=unique_pairs))
        code = 0
    except MapError as exc:
        result, code = {"status": "BLOCKED", "reason": str(exc), "authorization_granted": False}, 2
    except (ValueError, UnicodeError, OSError, TypeError, RecursionError):
        result, code = {"status": "BLOCKED", "reason": "COVERAGE_INPUT_INVALID",
                        "authorization_granted": False}, 2
    print(json.dumps(result, sort_keys=True))
    return code


if __name__ == "__main__":
    sys.exit(main())
