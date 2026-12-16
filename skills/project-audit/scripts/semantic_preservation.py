#!/usr/bin/env python3
"""Compare independently specified semantic controls at each pipeline boundary."""
from __future__ import annotations

import hashlib
import json
import re
import sys
from decimal import Decimal
from collections import Counter

from semantic_evidence import Refusal, require, fields, match, decode, canonical, DIGEST, TARGET

MAX_BYTES = 65536
MAX_CASES = 64
STAGES = ("protocol", "sdk", "application", "storage")
CONTROLS = frozenset(("absent", "zero", "timestamp-absent", "epoch", "nanos", "money", "points",
                      "percent", "context", "multiplicity"))
DECIMAL = re.compile(r"-?(?:0|[1-9][0-9]{0,29})(?:\.[0-9]{1,18})?\Z")
CURRENCY = re.compile(r"[A-Z]{3}\Z")


def label(x):
    require(match(TARGET, x), "SEMANTIC_LABEL")
    return x


def number(x):
    require(match(DECIMAL, x), "SEMANTIC_DECIMAL")
    return Decimal(x)


def normalize(kind, x):
    if kind in ("absent", "zero"):
        fields(x, {"presence", "value"})
        require(x["presence"] in ("ABSENT", "PRESENT", "UNKNOWN"), "SEMANTIC_PRESENCE")
        if x["presence"] == "PRESENT":
            return x["presence"], number(x["value"])
        require(x["value"] is None, "SEMANTIC_PRESENCE")
        return x["presence"], None
    if kind in ("timestamp-absent", "epoch", "nanos"):
        fields(x, {"presence", "seconds", "nanos"})
        require(x["presence"] in ("ABSENT", "PRESENT", "UNKNOWN"), "SEMANTIC_PRESENCE")
        if x["presence"] != "PRESENT":
            require(x["seconds"] is None and x["nanos"] is None, "SEMANTIC_PRESENCE")
        else:
            require(type(x["seconds"]) is int and -62135596800 <= x["seconds"] <= 253402300799
                    and type(x["nanos"]) is int and 0 <= x["nanos"] < 1000000000,
                    "SEMANTIC_TIMESTAMP")
        return x["presence"], x["seconds"], x["nanos"]
    if kind in ("money", "points", "percent"):
        fields(x, {"amount", "unit", "currency"})
        require(x["unit"] in ("MONEY", "POINTS", "PERCENT", "UNKNOWN"), "SEMANTIC_UNIT")
        if x["unit"] == "MONEY":
            require(match(CURRENCY, x["currency"]), "SEMANTIC_CURRENCY")
        else:
            require(x["currency"] is None, "SEMANTIC_CURRENCY")
        return number(x["amount"]), x["unit"], x["currency"]
    if kind == "context":
        fields(x, {"scope", "identifier_kind", "price_kind", "request"})
        return tuple(label(x[k]) for k in ("scope", "identifier_kind", "price_kind", "request"))
    if kind == "multiplicity":
        require(type(x) is list and len(x) <= 128, "SEMANTIC_EVENTS")
        # A multiset retains independent equal events without inventing identities.
        return Counter(label(v) for v in x)
    raise Refusal("SEMANTIC_KIND")


def qualifying(kind, value):
    if kind == "absent":
        return value == ("ABSENT", None)
    if kind == "zero":
        return value == ("PRESENT", Decimal(0))
    if kind == "timestamp-absent":
        return value == ("ABSENT", None, None)
    if kind == "epoch":
        return value == ("PRESENT", 0, 0)
    if kind == "nanos":
        return value[0] == "PRESENT" and value[2] % 1000 != 0
    if kind in ("money", "points", "percent"):
        return value[1] == {"money": "MONEY", "points": "POINTS", "percent": "PERCENT"}[kind]
    if kind == "context":
        return all(v.upper() != "UNKNOWN" for v in value)
    return any(n >= 2 for n in value.values())


def report(status, problems, **details):
    return {"schema_version": 1, "status": status, "problems": problems,
            "scope": "SUPPLIED_CONTROLS_ONLY", "actual_execution": "NOT_VERIFIED",
            "source_authority": "NOT_VERIFIED", "contract_approval": "NOT_VERIFIED",
            "full_semantic_preservation": "NOT_VERIFIED",
            "criterion_ready": False, "write_authorized": False, **details}


def evaluate(data):
    fields(data, {"schema_version", "expect", "observed"})
    require(type(data["schema_version"]) is int and data["schema_version"] == 1, "SCHEMA_VERSION")
    expect, observed = data["expect"], data["observed"]
    fields(expect, {"snapshot_sha256", "contract_sha256", "cases"})
    fields(observed, {"snapshot_sha256", "contract_sha256", "cases"})
    for key in ("snapshot_sha256", "contract_sha256"):
        require(match(DIGEST, expect[key]) and expect[key] == observed[key], "SEMANTIC_IDENTITY")
    for rows in (expect["cases"], observed["cases"]):
        require(type(rows) is list and len(rows) <= MAX_CASES, "SEMANTIC_CASE_LIMIT")
    expected = {}
    kinds = set()
    for row in expect["cases"]:
        fields(row, {"id", "kind", "value", "declared"})
        key, kind = label(row["id"]), label(row["kind"])
        require(key not in expected and kind in CONTROLS, "SEMANTIC_CASE")
        source = normalize(kind, row["value"])
        require(qualifying(kind, source), "SEMANTIC_CONTROL_WEAK")
        kinds.add(kind)
        allowed = {}
        require(type(row["declared"]) is list and len(row["declared"]) <= 3, "SEMANTIC_DECLARATION")
        for entry in row["declared"]:
            fields(entry, {"stage", "value", "reason_id"})
            stage = entry["stage"]
            require(type(stage) is str and stage in STAGES[1:] and stage not in allowed,
                    "SEMANTIC_DECLARATION")
            label(entry["reason_id"])
            value = normalize(kind, entry["value"])
            require(value != source, "SEMANTIC_DECLARATION_REDUNDANT")
            allowed[stage] = value
        expected[key] = (kind, source, allowed)
    require(kinds == CONTROLS, "SEMANTIC_REQUIRED_CONTROLS")
    actual = {}
    for row in observed["cases"]:
        fields(row, {"id", "stages"})
        key = label(row["id"])
        require(key in expected and key not in actual, "SEMANTIC_CASE")
        fields(row["stages"], set(STAGES))
        values = {}
        for stage, item in row["stages"].items():
            fields(item, {"status", "value"})
            require(item["status"] in ("OBSERVED", "UNKNOWN", "NOT_RUN"), "SEMANTIC_OBSERVATION")
            if item["status"] == "OBSERVED":
                values[stage] = ("OBSERVED", normalize(expected[key][0], item["value"]))
            else:
                require(item["value"] is None, "SEMANTIC_OBSERVATION")
                values[stage] = (item["status"], None)
        actual[key] = values
    problems, results = set(), []
    for key, (kind, source, allowed) in sorted(expected.items()):
        states = {}
        for stage in STAGES:
            status, value = actual.get(key, {}).get(stage, ("MISSING", None))
            if status != "OBSERVED":
                state = status
                problems.add("SEMANTIC_OBSERVATION_MISSING")
            elif value == source:
                state = "PRESERVED"
            elif stage in allowed and value == allowed[stage]:
                state = "DECLARED_LOSS"
            else:
                state = "UNDECLARED_LOSS"
                problems.add("SEMANTIC_VALUE_CHANGED")
            states[stage] = state
        results.append({"id": key, "kind": kind, "stages": states})
    declared = sum(s == "DECLARED_LOSS" for row in results for s in row["stages"].values())
    status = "BLOCKED" if problems else "DECLARED_LOSS_REVIEW" if declared else "OBSERVATIONS_MATCH"
    return report(status, sorted(problems), controls=len(expected), declared_losses=declared,
                  expectation_sha256=hashlib.sha256(canonical(expect)).hexdigest(), cases=results)


def main():
    try:
        raw = sys.stdin.buffer.read(MAX_BYTES + 1)
        require(0 < len(raw) <= MAX_BYTES, "SEMANTIC_INPUT_LIMIT")
        result = evaluate(decode(raw))
    except (Refusal, UnicodeError, OSError, ValueError, TypeError, RecursionError) as exc:
        result = report("BLOCKED", [str(exc) if isinstance(exc, Refusal) else "SEMANTIC_INPUT_INVALID"])
        print(json.dumps(result, sort_keys=True))
        return 2
    print(json.dumps(result, sort_keys=True))
    return {"OBSERVATIONS_MATCH": 0, "BLOCKED": 1, "DECLARED_LOSS_REVIEW": 3}[result["status"]]


if __name__ == "__main__":
    sys.exit(main())
