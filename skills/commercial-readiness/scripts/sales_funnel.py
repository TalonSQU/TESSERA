#!/usr/bin/env python3
"""Audit declared sales funnel cohorts without inferring causality."""
import hashlib
import json
import sys

from conversion_snapshot import (MAX_BYTES, MAX_COUNT, day, difference, fields, identifier,
                                 invalid_constant, percent, ratio, require, unique)


def cohort_contract(row):
    fields(row, ("unit", "segment", "period", "window_days", "attribution", "source", "stages"))
    require(row["unit"] in ("LEAD", "OPPORTUNITY", "ACCOUNT"), "UNIT")
    identifier(row["segment"])
    identifier(row["attribution"])
    fields(row["period"], ("start", "end"))
    require(day(row["period"]["start"]) < day(row["period"]["end"]), "PERIOD")
    require(type(row["window_days"]) is int and 1 <= row["window_days"] <= 365, "WINDOW")
    source = row["source"]
    require(type(source) is str and 0 < len(source) <= 256 and source.strip()
            and source.isprintable(), "SOURCE")
    stages = row["stages"]
    require(type(stages) is list and 2 <= len(stages) <= 12, "STAGES")
    definitions, counts = [], []
    for stage in stages:
        fields(stage, ("id", "definition", "count"))
        identifier(stage["id"])
        identifier(stage["definition"])
        count = stage["count"]
        require(count is None or (type(count) is int and 0 <= count <= MAX_COUNT), "COUNT")
        definitions.append((stage["id"], stage["definition"]))
        counts.append(count)
    require(len({name for name, _ in definitions}) == len(definitions), "DUPLICATE_STAGE")
    known = [count for count in counts if count is not None]
    require(all(a >= b for a, b in zip(known, known[1:])), "NON_NESTED")
    context = {key: row[key] for key in ("unit", "segment", "period", "window_days", "attribution")}
    context["definitions"] = definitions
    return context, counts


def evaluate(data):
    fields(data, ("schema_version", "baseline", "variant"))
    require(type(data["schema_version"]) is int and data["schema_version"] == 1, "VERSION")
    base, a = cohort_contract(data["baseline"])
    variant, b = cohort_contract(data["variant"])
    mismatches = [key for key in base if base[key] != variant[key]]
    missing = any(count is None for count in a + b)
    stages = []
    if not mismatches and not missing:
        for i, (name, _) in enumerate(base["definitions"]):
            overall_a, overall_b = ratio(a[i], a[0]), ratio(b[i], b[0])
            step_a = ratio(a[i], a[i-1]) if i else None
            step_b = ratio(b[i], b[i-1]) if i else None
            stages.append({"stage": name, "baseline_count": a[i], "variant_count": b[i],
                           "baseline_overall_pct": percent(overall_a), "variant_overall_pct": percent(overall_b),
                           "overall_delta_pp": percent(difference(overall_b, overall_a)),
                           "baseline_step_pct": percent(step_a), "variant_step_pct": percent(step_b),
                           "step_delta_pp": percent(difference(step_b, step_a))})
    canonical = json.dumps(data, sort_keys=True, ensure_ascii=True, separators=(",", ":"), allow_nan=False)
    return {"status": "NOT_COMPARABLE" if mismatches else "INCOMPLETE" if missing else
            "CALCULATED_FROM_DECLARED_COUNTS", "mismatched_fields": mismatches, "stages": stages,
            "input_sha256": hashlib.sha256(canonical.encode()).hexdigest(), "evidence": "NOT_VERIFIED",
            "causality": "NOT_ESTABLISHED", "uncertainty": "NOT_CALCULATED"}


def main():
    if len(sys.argv) != 1:
        print(json.dumps({"status": "INVALID"}))
        return 2
    try:
        raw = sys.stdin.buffer.read(MAX_BYTES + 1)
        require(len(raw) <= MAX_BYTES, "INPUT_SIZE")
        result = evaluate(json.loads(raw.decode("utf-8"), object_pairs_hook=unique,
                                     parse_constant=invalid_constant))
    except (ValueError, UnicodeError, TypeError, RecursionError):
        result, status = {"status": "INVALID"}, 2
    else:
        status = 0
    print(json.dumps(result, sort_keys=True, ensure_ascii=True, allow_nan=False))
    return status


if __name__ == "__main__":
    sys.exit(main())
