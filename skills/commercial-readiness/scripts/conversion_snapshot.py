#!/usr/bin/env python3
"""Compare declared nested conversion cohorts without inferring causality."""
import argparse
from datetime import date
from decimal import Decimal, localcontext, ROUND_HALF_EVEN
from fractions import Fraction
import hashlib
import json
import re
import sys

MAX_BYTES = 1024 * 1024
MAX_COUNT = 10**12
ID = re.compile(r"[a-z][a-z0-9-]{0,63}\Z")
DATE = re.compile(r"\d{4}-\d{2}-\d{2}\Z", re.ASCII)


def require(ok, code):
    if not ok:
        raise ValueError(code)


def fields(obj, keys):
    require(type(obj) is dict and set(obj) == set(keys), "FIELDS")


def unique(pairs):
    obj = {}
    for key, value in pairs:
        require(key not in obj, "DUPLICATE_KEY")
        obj[key] = value
    return obj


def invalid_constant(_):
    raise ValueError("NUMBER")


def identifier(value):
    require(type(value) is str and ID.fullmatch(value), "ID")


def day(value):
    require(type(value) is str and DATE.fullmatch(value), "DATE")
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise ValueError("DATE") from exc


def percent(value):
    """Format an exact ratio as a percentage, rounding only for display."""
    if value is None:
        return None
    with localcontext() as ctx:
        ctx.prec = 40
        number = Decimal(value.numerator) * 100 / Decimal(value.denominator)
        return format(number.quantize(Decimal("0.01"), rounding=ROUND_HALF_EVEN), ".2f")


def ratio(a, b):
    return Fraction(a, b) if b else None


def difference(a, b):
    return None if a is None or b is None else a - b


def evaluate(data):
    fields(data, ("schema_version", "period", "unit", "segment", "stages", "cohorts"))
    require(type(data["schema_version"]) is int and data["schema_version"] == 1, "VERSION")
    fields(data["period"], ("start", "end"))
    require(day(data["period"]["start"]) < day(data["period"]["end"]), "PERIOD")
    require(data["unit"] in ("SESSION", "USER"), "UNIT")
    identifier(data["segment"])
    stages = data["stages"]
    require(type(stages) is list and 2 <= len(stages) <= 12, "STAGES")
    for stage in stages:
        identifier(stage)
    require(len(set(stages)) == len(stages), "DUPLICATE_STAGE")
    fields(data["cohorts"], ("baseline", "variant"))
    counts = {}
    for name in ("baseline", "variant"):
        cohort = data["cohorts"][name]
        fields(cohort, ("counts", "evidence_ref"))
        ref = cohort["evidence_ref"]
        require(type(ref) is str and 0 < len(ref) <= 256 and ref.strip() and ref.isprintable(), "EVIDENCE")
        values = cohort["counts"]
        require(type(values) is list and len(values) == len(stages), "COUNTS")
        require(all(type(v) is int and 0 <= v <= MAX_COUNT for v in values), "COUNT")
        require(all(a >= b for a, b in zip(values, values[1:])), "NON_NESTED")
        counts[name] = values
    rows = []
    for i, stage in enumerate(stages):
        overall, step = {}, {}
        for name, values in counts.items():
            overall[name] = ratio(values[i], values[0])
            step[name] = ratio(values[i], values[i-1]) if i else None
        rows.append({
            "stage": stage,
            "baseline_count": counts["baseline"][i],
            "variant_count": counts["variant"][i],
            "baseline_overall_pct": percent(overall["baseline"]),
            "variant_overall_pct": percent(overall["variant"]),
            "overall_delta_pp": percent(difference(overall["variant"], overall["baseline"])),
            "baseline_step_pct": percent(step["baseline"]),
            "variant_step_pct": percent(step["variant"]),
            "step_delta_pp": percent(difference(step["variant"], step["baseline"])),
        })
    canonical = json.dumps(data, sort_keys=True, ensure_ascii=True, separators=(",", ":"), allow_nan=False)
    return {"status": "CALCULATED_FROM_DECLARED_COUNTS", "input_sha256": hashlib.sha256(canonical.encode()).hexdigest(),
            "evidence": "NOT_VERIFIED", "causality": "NOT_ESTABLISHED", "uncertainty": "NOT_CALCULATED",
            "unit": data["unit"], "period": data["period"], "segment": data["segment"], "stages": rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    try:
        raw = sys.stdin.buffer.read(MAX_BYTES + 1)
        require(len(raw) <= MAX_BYTES, "INPUT_SIZE")
        data = json.loads(raw.decode("utf-8"), object_pairs_hook=unique, parse_constant=invalid_constant)
        result, status = evaluate(data), 0
    except (ValueError, UnicodeError, TypeError, RecursionError):
        result, status = {"status": "INVALID"}, 2
    print(json.dumps(result, ensure_ascii=True, allow_nan=False))
    return status


if __name__ == "__main__":
    sys.exit(main())
