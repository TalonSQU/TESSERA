#!/usr/bin/env python3
"""Trace supplied research claims into bootstrap requirements and decisions."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "deep-research" / "scripts"))
from citation_map import (MapError, evaluate, fields, ident, refs, require, rows,
                          text, unique_pairs, MAX_BYTES)

OUTCOMES = {"ADOPT", "INTEGRATE", "ADAPT", "BUILD", "DEFER", "REJECT"}


def trace_research(data):
    fields(data, ("schema_version", "research", "max_age_days", "requirements", "decisions"))
    require(type(data["schema_version"]) is int and data["schema_version"] == 1, "BOOTSTRAP_SCHEMA")
    require(type(data["max_age_days"]) is int and 0 <= data["max_age_days"] <= 36500, "BOOTSTRAP_AGE_POLICY")
    research = evaluate(data["research"], data["max_age_days"])
    claims = {row["id"]: row for row in research["claims"]}
    requirements = {}
    for row in rows(data["requirements"]):
        fields(row, ("id", "claim_ids", "acceptance"))
        name = ident(row["id"])
        require(name not in requirements, "BOOTSTRAP_DUPLICATE_REQUIREMENT")
        linked = refs(row["claim_ids"], claims)
        text(row["acceptance"])
        requirements[name] = linked
    decisions, mapped = {}, {name: [] for name in requirements}
    for row in rows(data["decisions"], allow_empty=True):
        fields(row, ("id", "requirement_ids", "outcome", "reason"))
        name = ident(row["id"])
        require(name not in decisions, "BOOTSTRAP_DUPLICATE_DECISION")
        linked = refs(row["requirement_ids"], requirements)
        require(bool(linked), "BOOTSTRAP_EMPTY_DECISION")
        require(type(row["outcome"]) is str and row["outcome"] in OUTCOMES, "BOOTSTRAP_OUTCOME")
        text(row["reason"])
        decisions[name] = row["outcome"]
        for requirement in linked:
            mapped[requirement].append(name)
    result = []
    for name in sorted(requirements):
        linked = requirements[name]
        states = {key: claims[key]["state"] for key in sorted(linked)}
        review = not linked or not mapped[name] or any(
            claims[key]["state"] != "SUPPORT_RECORDED" or claims[key]["unresolved"] for key in linked)
        unresolved = {key: claims[key]["unresolved"] for key in sorted(linked) if claims[key]["unresolved"]}
        result.append({"id": name, "claims": states, "decisions": sorted(mapped[name]),
                       "unresolved_sources": unresolved, "review_required": review})
    raw = json.dumps(data, sort_keys=True, ensure_ascii=True, separators=(",", ":"),
                     allow_nan=False).encode("ascii")
    return {"status": "TRACE_PREPARED", "input_sha256": hashlib.sha256(raw).hexdigest(),
            "research_sha256": research["map_sha256"], "requirements": result,
            "decisions": dict(sorted(decisions.items())), "semantic_support": "NOT_VERIFIED",
            "source_authenticity": "NOT_VERIFIED", "execution_authorized": False}


def main():
    try:
        raw = sys.stdin.buffer.read(MAX_BYTES + 1)
        require(0 < len(raw) <= MAX_BYTES, "BOOTSTRAP_SIZE")
        result = trace_research(json.loads(raw.decode("utf-8"), object_pairs_hook=unique_pairs))
    except (MapError, ValueError, UnicodeError, RecursionError, TypeError, OSError) as exc:
        result = {"status": "BLOCKED", "reason": str(exc) if isinstance(exc, MapError)
                  else "BOOTSTRAP_INPUT_INVALID", "execution_authorized": False}
        print(json.dumps(result, sort_keys=True))
        return 2
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
