#!/usr/bin/env python3
"""Compare declared unit-economics scenarios for one period."""
import hashlib
import json
import re
import sys

from revenue_snapshot import day, fields, invalid_constant, unique

LIMIT = 65536
MAX_UNITS = 10**9
MAX_MONEY = 10**12
ID = re.compile(r"[a-z][a-z0-9-]{0,63}\Z")


def require(condition, code):
    if not condition:
        raise ValueError(code)


def scenario(row):
    fields(row, "id units price_minor variable_minor fixed_minor demand_units capacity_units source")
    require(type(row["id"]) is str and ID.fullmatch(row["id"]), "ID")
    source = row["source"]
    require(type(source) is str and 0 < len(source) <= 256 and source.strip() and source.isprintable(), "SOURCE")
    for key in ("units", "price_minor", "variable_minor", "fixed_minor", "demand_units", "capacity_units"):
        value = row[key]
        maximum = MAX_UNITS if key.endswith("units") else MAX_MONEY
        require(value is None or (type(value) is int and 0 <= value <= maximum), "NUMBER")
    units, price, variable, fixed = (row[k] for k in ("units", "price_minor", "variable_minor", "fixed_minor"))
    margin = None if price is None or variable is None else price - variable
    revenue = None if units is None or price is None else units * price
    contribution = None if units is None or margin is None else units * margin
    operating = None if contribution is None or fixed is None else contribution - fixed
    feasibility = limit_status(units, row)
    return {"id": row["id"], "net_revenue_minor": revenue, "unit_contribution_minor": margin,
            "contribution_minor": contribution, "operating_minor": operating,
            "contribution_margin": None if not revenue or contribution is None else
            {"numerator": contribution, "denominator": revenue}, "feasibility": feasibility}


def limit_status(units, row):
    if units is None:
        return "LIMITS_UNKNOWN"
    if units > MAX_UNITS:
        return "EXCEEDS_MODEL_LIMIT"
    limits = (row["demand_units"], row["capacity_units"])
    if any(limit is not None and units > limit for limit in limits):
        return "EXCEEDS_DECLARED_LIMIT"
    return "LIMITS_UNKNOWN" if None in limits else "WITHIN_DECLARED_LIMITS"


def match_baseline(target, row, calculated):
    margin, fixed = calculated["unit_contribution_minor"], row["fixed_minor"]
    if target is None or margin is None or fixed is None:
        return None, "UNKNOWN_INPUT"
    required = target + fixed
    if required <= 0:
        units = 0
    elif margin <= 0:
        return None, "UNREACHABLE_NONPOSITIVE_MARGIN"
    else:
        units = (required + margin - 1) // margin
    return units, limit_status(units, row)


def evaluate(data):
    fields(data, "schema_version currency unit period baseline scenarios")
    require(type(data["schema_version"]) is int and data["schema_version"] == 1, "VERSION")
    require(type(data["currency"]) is str and re.fullmatch(r"[A-Z]{3}", data["currency"]), "CURRENCY")
    require(data["unit"] in ("ORDER", "ITEM", "SUBSCRIPTION"), "UNIT")
    fields(data["period"], "start end")
    require(day(data["period"]["start"]) < day(data["period"]["end"]), "PERIOD")
    rows = data["scenarios"]
    require(type(rows) is list and 1 <= len(rows) <= 16, "SCENARIOS")
    base = scenario(data["baseline"])
    seen, results = {base["id"]}, []
    for row in rows:
        result = scenario(row)
        require(result["id"] not in seen, "DUPLICATE_ID")
        seen.add(result["id"])
        for key in ("net_revenue_minor", "contribution_minor", "operating_minor"):
            result[key.replace("_minor", "_delta_minor")] = (None if result[key] is None or base[key] is None
                                                            else result[key] - base[key])
        units, status = match_baseline(base["operating_minor"], row, result)
        result.update(match_baseline_units=units, threshold_status=status)
        results.append(result)
    canonical = json.dumps(data, sort_keys=True, ensure_ascii=True, separators=(",", ":"), allow_nan=False)
    complete = base["operating_minor"] is not None and all(row["operating_minor"] is not None for row in results)
    return {"status": "CALCULATED_FROM_DECLARED_INPUTS" if complete else "PARTIAL_INPUTS",
            "currency": data["currency"], "unit": data["unit"],
            "period": data["period"], "baseline": base, "scenarios": results,
            "input_sha256": hashlib.sha256(canonical.encode()).hexdigest(), "evidence": "NOT_VERIFIED",
            "causality": "NOT_ESTABLISHED", "demand_response": "NOT_ESTIMATED"}


def main():
    if len(sys.argv) != 1:
        print(json.dumps({"status": "INVALID"}))
        return 2
    try:
        raw = sys.stdin.buffer.read(LIMIT + 1)
        require(len(raw) <= LIMIT, "INPUT_SIZE")
        result = evaluate(json.loads(raw.decode("utf-8"), object_pairs_hook=unique,
                                     parse_constant=invalid_constant))
    except (ValueError, UnicodeError, TypeError, RecursionError):
        result, status = {"status": "INVALID"}, 2
    else:
        status = 0
    print(json.dumps(result, sort_keys=True, allow_nan=False))
    return status


if __name__ == "__main__":
    sys.exit(main())
