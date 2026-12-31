#!/usr/bin/env python3
"""Bind declared requirement artifacts to supplied, digest-checked file bytes."""
import json
import sys

from coverage_ledger import MAX_BYTES, path_valid, require, unique
from evidence_core import ident
from requirement_trace import reconcile_bound_requirements
from verify_coverage_bytes import verify


def bind(data):
    require(type(data) is dict and set(data) == {"register", "links", "baseline", "observed",
            "links_baseline_sha256", "ledger", "contents", "artifacts"}, "ARTIFACT_SCHEMA")
    trace = reconcile_bound_requirements(data["register"], data["links"], data["baseline"],
                                         data["observed"], data["links_baseline_sha256"])
    verified = verify({"ledger": data["ledger"], "contents": data["contents"]})
    require(data["register"]["snapshot"]["fingerprint"] == verified["inventory_sha256"],
            "ARTIFACT_SNAPSHOT_MISMATCH")
    artifacts = data["artifacts"]
    require(type(artifacts) is dict and len(artifacts) <= 5000, "ARTIFACT_LIMIT")
    used = {name for row in data["links"] for kind in ("implementation", "tests") for name in row[kind]}
    for name, path in artifacts.items():
        ident(name)
        require(name in used and path_valid(path), "ARTIFACT_MAPPING")
    files = {row["path"] for row in data["ledger"]["inventory"]["files"]}
    reviewed = {row["path"] for row in data["ledger"]["reviews"]
                if row["kind"] in ("CONTENT_REVIEW", "BINARY_REVIEW")}
    supplied = {row["path"] for row in data["contents"]}

    def state(name):
        path = artifacts.get(name)
        return ("UNMAPPED" if path is None else "NOT_IN_INVENTORY" if path not in files else
                "NOT_REVIEWED" if path not in reviewed else "BYTES_MISSING" if path not in supplied else
                "BYTES_MATCH")

    current, stale = set(trace["current_declared"]), set(trace["stale_links"])
    rows = []
    for row in sorted(data["links"], key=lambda r: r["requirement"]):
        name = row["requirement"]
        rows.append({"requirement": name, "link_state": "STALE" if name in stale else
                     "CURRENT_DECLARATION" if name in current else "INCOMPLETE_OR_UNEXPECTED",
                     **{kind: [{"id": item, "state": state(item)} for item in row[kind]]
                        for kind in ("implementation", "tests")}})
    return {"status": "ARTIFACT_BINDINGS_OBSERVED", "inventory_sha256": verified["inventory_sha256"],
            "ledger_status": verified["status"], "links_sha256": trace["links_sha256"],
            "requirements": rows, "missing_requirements": trace["missing"],
            "semantic_trace": "NOT_VERIFIED", "source_authenticity": "NOT_VERIFIED",
            "test_execution": "NOT_VERIFIED", "audit_complete": False}


def main():
    try:
        raw = sys.stdin.buffer.read(MAX_BYTES + 1)
        require(len(raw) <= MAX_BYTES, "ARTIFACT_INPUT_LIMIT")
        result = bind(json.loads(raw.decode("utf-8"), object_pairs_hook=unique))
        code = 0
    except (ValueError, UnicodeError, TypeError, KeyError, RecursionError, OSError):
        result, code = {"status": "BLOCKED", "audit_complete": False}, 2
    print(json.dumps(result, sort_keys=True))
    return code


if __name__ == "__main__":
    sys.exit(main())
