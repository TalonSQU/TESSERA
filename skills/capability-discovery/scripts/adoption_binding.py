#!/usr/bin/env python3
"""Bind a completed adoption register to its original plan before Evidence Core review."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys

from adoption_plan import DIGESTS, PlanError, canonical, make_plan, require, unique

MAX_BYTES = 2 * 1024 * 1024


def read(path):
    with path.open("rb") as stream:
        raw = stream.read(MAX_BYTES + 1)
    require(len(raw) <= MAX_BYTES, "INPUT_LIMIT")
    return json.loads(raw.decode("utf-8"), object_pairs_hook=unique)


def bind(plan, register):
    require(type(plan) is dict and type(plan.get("subject")) is dict
            and type(plan.get("register")) is dict, "PLAN_INVALID")
    subject = plan["subject"]
    snapshot = plan["register"].get("snapshot")
    require(type(snapshot) is dict and "as_of" in snapshot, "PLAN_INVALID")
    require(all(key in subject for key in ("stage", *DIGESTS)), "PLAN_INVALID")
    expected = make_plan({"schema_version": 1, "stage": subject["stage"],
                          "as_of": snapshot["as_of"], **{key: subject[key] for key in DIGESTS}})
    require(canonical(plan) == canonical(expected), "PLAN_CHANGED")
    require(type(register) is dict and set(register) ==
            {"schema_version", "snapshot", "evidence", "criteria"}, "REGISTER_INVALID")
    require(type(register["schema_version"]) is int and register["schema_version"] == 1
            and canonical(register["snapshot"]) == canonical(snapshot), "SNAPSHOT_MISMATCH")
    required = {row["id"]: row["scope"] for row in expected["register"]["criteria"]}
    criteria = register["criteria"]
    require(type(criteria) is list and len(criteria) == len(required), "CRITERIA_MISMATCH")
    seen, references = set(), {}
    for row in criteria:
        require(type(row) is dict and set(row) == {"id", "scope", "evidence_ids"}, "CRITERIA_MISMATCH")
        key = row["id"]
        require(type(key) is str and key in required and key not in seen
                and row["scope"] == required[key], "CRITERIA_MISMATCH")
        seen.add(key)
        refs = row["evidence_ids"]
        require(type(refs) is list and len(refs) <= 100 and all(type(x) is str for x in refs)
                and len(set(refs)) == len(refs), "REFERENCES_INVALID")
        for ref in refs:
            require(ref not in references, "REFERENCES_INVALID")
            references[ref] = row["scope"]
    evidence = register["evidence"]
    require(type(evidence) is list and len(evidence) <= 2000, "EVIDENCE_INVALID")
    ids = set()
    for row in evidence:
        require(type(row) is dict and type(row.get("id")) is str and row["id"] not in ids,
                "EVIDENCE_INVALID")
        require(row.get("scope") == references.get(row["id"]) and row["id"] in references,
                "EVIDENCE_SCOPE_MISMATCH")
        ids.add(row["id"])
    require(set(references) == ids, "REFERENCES_MISMATCH")
    digest = hashlib.sha256(canonical(register)).hexdigest()
    return {"status": "BINDING_VALIDATED", "register_sha256": digest,
            "evidence_review": "REQUIRED", "source_authenticity": "NOT_VERIFIED",
            "authorization_granted": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--register", type=Path, required=True)
    args = parser.parse_args()
    try:
        result, code = bind(read(args.plan), read(args.register)), 0
    except PlanError as exc:
        result, code = {"status": "BLOCKED", "reason": str(exc), "authorization_granted": False}, 2
    except (OSError, UnicodeError, ValueError, TypeError, RecursionError):
        result, code = {"status": "BLOCKED", "reason": "INPUT_INVALID", "authorization_granted": False}, 2
    print(json.dumps(result, sort_keys=True))
    return code


if __name__ == "__main__":
    sys.exit(main())
