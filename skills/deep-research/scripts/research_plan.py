#!/usr/bin/env python3
"""Validate a supplied research plan before searching. No network or execution."""
from __future__ import annotations

import hashlib
import json
import sys

from citation_map import (MAX_BYTES, MapError, fields, ident, require, text, unique_pairs)

SOURCE_CLASSES = {"PRIMARY_RESEARCH", "OFFICIAL_DOC", "STANDARD", "SOURCE_CODE", "SECONDARY"}


def strings(values, minimum=0):
    require(type(values) is list and minimum <= len(values) <= 64, "RESEARCH_LIST")
    result = [text(value) for value in values]
    require(len({x.strip().casefold() for x in result}) == len(result), "RESEARCH_DUPLICATE")
    return result


def prepare(data, expected=None):
    fields(data, ("schema_version", "question", "subquestions", "assumptions", "include",
                  "exclude", "source_classes", "stop"))
    require(type(data["schema_version"]) is int and data["schema_version"] == 1, "RESEARCH_VERSION")
    text(data["question"])
    rows = data["subquestions"]
    require(type(rows) is list and 0 < len(rows) <= 32, "RESEARCH_QUESTIONS")
    seen = set()
    for row in rows:
        fields(row, ("id", "question"))
        name = ident(row["id"])
        require(name not in seen, "RESEARCH_DUPLICATE")
        seen.add(name)
        text(row["question"])
    strings(data["assumptions"])
    include = {s.strip().casefold() for s in strings(data["include"], 1)}
    exclude = {s.strip().casefold() for s in strings(data["exclude"], 1)}
    require(not include & exclude, "RESEARCH_CRITERIA_CONFLICT")
    classes = strings(data["source_classes"], 1)
    require(set(classes) <= SOURCE_CLASSES, "RESEARCH_SOURCE_CLASS")
    stop = data["stop"]
    fields(stop, ("condition", "max_queries", "max_sources"))
    text(stop["condition"])
    require(type(stop["max_queries"]) is int and 1 <= stop["max_queries"] <= 1000
            and type(stop["max_sources"]) is int and 1 <= stop["max_sources"] <= 512,
            "RESEARCH_BUDGET")
    raw = json.dumps(data, sort_keys=True, ensure_ascii=True, separators=(",", ":")).encode("ascii")
    digest = hashlib.sha256(raw).hexdigest()
    if expected is not None:
        require(type(expected) is str and expected == digest, "RESEARCH_PLAN_CHANGED")
    return {"status": "PLAN_DECLARED", "plan_sha256": digest, "subquestions": len(rows),
            "execution": "NOT_RUN", "coverage": "NOT_VERIFIED", "authorization_granted": False}


def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expect-plan-sha256")
    args = parser.parse_args()
    try:
        raw = sys.stdin.buffer.read(MAX_BYTES + 1)
        require(len(raw) <= MAX_BYTES, "RESEARCH_LIMIT")
        data = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_pairs)
        result, code = prepare(data, args.expect_plan_sha256), 0
    except MapError as exc:
        result, code = {"status": "BLOCKED", "reason": str(exc), "authorization_granted": False}, 2
    except (ValueError, UnicodeError, RecursionError, OSError):
        result, code = {"status": "BLOCKED", "reason": "RESEARCH_INPUT_INVALID",
                        "authorization_granted": False}, 2
    print(json.dumps(result, sort_keys=True))
    return code


if __name__ == "__main__":
    sys.exit(main())
