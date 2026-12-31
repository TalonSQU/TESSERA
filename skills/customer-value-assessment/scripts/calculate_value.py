#!/usr/bin/env python3
"""Compare supplied incremental cash flows; do not monetize freed time automatically."""
from __future__ import annotations

import argparse
import json
import re
import sys

MAX_BYTES = 2 * 1024 * 1024
MAX_AMOUNT = 10**15
MAX_MONTHS = 120
MAX_ITEMS = 64
ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}\Z")
CURRENCY = re.compile(r"[A-Z]{3}\Z")
BENEFITS = {"cash_saving", "avoided_hiring", "incremental_contribution", "other_cash_benefit"}
COSTS = {"implementation", "labor", "license", "infrastructure", "data", "training",
         "quality", "security", "maintenance", "other_cost"}


class ValueErrorInput(ValueError):
    pass


def linear_break_even(fixed_cost_minor, benefit_per_unit_minor, cost_per_unit_minor):
    """Undiscounted threshold for constant incremental per-unit cash flows."""
    for value in (fixed_cost_minor, benefit_per_unit_minor, cost_per_unit_minor):
        integer(value, MAX_AMOUNT, nullable=True)
    if None in (fixed_cost_minor, benefit_per_unit_minor, cost_per_unit_minor):
        return {"status": "INSUFFICIENT_DATA", "minimum_units": None}
    margin = benefit_per_unit_minor - cost_per_unit_minor
    if fixed_cost_minor == 0:
        return {"status": "REACHED_AT_ZERO", "minimum_units": 0, "unit_margin_minor": margin}
    if margin <= 0:
        return {"status": "UNREACHABLE", "minimum_units": None, "unit_margin_minor": margin}
    return {"status": "CALCULATED", "minimum_units": (fixed_cost_minor + margin - 1) // margin,
            "unit_margin_minor": margin}


def require(ok, reason):
    if not ok:
        raise ValueErrorInput(reason)


def fields(value, expected):
    require(type(value) is dict and set(value) == expected, "SCHEMA_INVALID")


def integer(value, maximum, nullable=False):
    if nullable and value is None:
        return
    require(type(value) is int and 0 <= value <= maximum, "NUMBER_INVALID")


def evidence(value):
    require(type(value) is str and 0 < len(value) <= 256 and bool(value.strip())
            and value.isprintable(), "EVIDENCE_INVALID")


def amounts(items, kinds, seen):
    require(type(items) is list and len(items) <= MAX_ITEMS, "ITEM_LIMIT")
    total = 0
    unknown = 0
    assumed = False
    for item in items:
        fields(item, {"effect_id", "kind", "amount_minor", "basis", "evidence_ref"})
        key = item["effect_id"]
        require(type(key) is str and ID.fullmatch(key), "EFFECT_INVALID")
        key = key.casefold()
        require(key not in seen, "DUPLICATE_EFFECT")
        seen.add(key)
        require(type(item["kind"]) is str and item["kind"] in kinds, "KIND_INVALID")
        value, basis = item["amount_minor"], item["basis"]
        integer(value, MAX_AMOUNT, nullable=True)
        require(basis in ("MEASURED", "ASSUMPTION", "UNKNOWN")
                and (basis == "UNKNOWN") == (value is None), "BASIS_INVALID")
        evidence(item["evidence_ref"])
        if value is None:
            unknown += 1
        else:
            total += value
        assumed |= basis == "ASSUMPTION"
    return total, unknown, assumed


def calculate(document):
    fields(document, {"schema_version", "currency", "minor_unit_exponent",
                      "cashflow_complete", "opening_costs", "months"})
    require(type(document["schema_version"]) is int and document["schema_version"] == 1,
            "SCHEMA_INVALID")
    require(type(document["currency"]) is str and CURRENCY.fullmatch(document["currency"]),
            "CURRENCY_INVALID")
    integer(document["minor_unit_exponent"], 4)
    require(type(document["cashflow_complete"]) is bool, "SCHEMA_INVALID")
    months = document["months"]
    require(type(months) is list and 0 < len(months) <= MAX_MONTHS, "MONTH_LIMIT")
    opening_ids = set()
    opening, missing, assumed = amounts(document["opening_costs"], COSTS, opening_ids)
    benefit_total, cost_total, minutes_total = 0, opening, 0
    balance = -opening
    balances = [balance]
    result_months = []
    capacity_missing = 0
    for number, row in enumerate(months, 1):
        fields(row, {"month", "volume", "affected", "before_minutes", "after_minutes",
                     "capacity_basis", "capacity_evidence_ref", "benefits", "costs"})
        require(type(row["month"]) is int and row["month"] == number, "MONTH_ORDER")
        keys = ("volume", "affected", "before_minutes", "after_minutes")
        for key in keys:
            integer(row[key], 10**9, nullable=True)
        capacity_unknown = any(row[key] is None for key in keys)
        basis = row["capacity_basis"]
        require(basis in ("MEASURED", "ASSUMPTION", "UNKNOWN")
                and (basis == "UNKNOWN") == capacity_unknown, "BASIS_INVALID")
        evidence(row["capacity_evidence_ref"])
        if row["affected"] is not None and row["volume"] is not None:
            require(row["affected"] <= row["volume"], "CAPACITY_INVALID")
        saved = None if capacity_unknown else row["affected"] * (row["before_minutes"] - row["after_minutes"])
        capacity_missing += int(capacity_unknown)
        if saved is not None:
            minutes_total += saved
        seen = set(opening_ids)
        benefits, mb, ab = amounts(row["benefits"], BENEFITS, seen)
        costs, mc, ac = amounts(row["costs"], COSTS, seen)
        missing += mb + mc
        assumed |= ab or ac or basis == "ASSUMPTION"
        benefit_total += benefits
        cost_total += costs
        balance += benefits - costs
        balances.append(balance)
        result_months.append({"month": number, "freed_minutes": saved,
                              "benefits_minor": benefits, "costs_minor": costs,
                              "cumulative_minor": balance})
    complete = document["cashflow_complete"] and missing == 0
    financial = None
    if complete:
        net = benefit_total - cost_total
        deficit = next((i for i, b in enumerate(balances) if b < 0), None)
        first = (next((i for i in range(deficit + 1, len(balances)) if balances[i] >= 0), None)
                 if deficit is not None else None)
        sustained = (max(i for i, b in enumerate(balances) if b < 0) + 1
                     if deficit is not None and balance >= 0 else None)
        financial = {"benefits_minor": benefit_total, "tco_minor": cost_total,
                     "net_minor": net, "roi_percent": {"numerator": 100 * net, "denominator": cost_total} if cost_total else None,
                     "payback_status": "NO_OBSERVED_DEFICIT" if deficit is None else ("NOT_REACHED" if first is None else "REACHED"),
                     "payback_month": first, "sustained_payback_month": sustained,
                     "break_even_benefits_minor": cost_total,
                     "benefit_shortfall_minor": max(0, -net),
                     "max_break_even_tco_minor": benefit_total}
    else:
        for row in result_months:
            for key in ("benefits_minor", "costs_minor", "cumulative_minor"):
                row[key] = None
    return {"status": "CALCULATED" if complete and not capacity_missing else "INSUFFICIENT_DATA",
            "currency": document["currency"], "minor_unit_exponent": document["minor_unit_exponent"],
            "financial": financial, "freed_minutes": None if capacity_missing else minutes_total,
            "unknown_cash_items": missing, "unknown_capacity_months": capacity_missing,
            "assumption_present": assumed, "months": result_months,
            "evidence_authenticity": "NOT_VERIFIED", "overlap_review": "NOT_VERIFIED",
            "decision_authorized": False}


def compare_scenarios(scenarios):
    """Calculate explicitly supplied scenarios on the same currency and horizon."""
    require(type(scenarios) is dict and 1 <= len(scenarios) <= 16, "SCENARIO_LIMIT")
    results = {}
    basis = None
    for name, document in scenarios.items():
        require(type(name) is str and ID.fullmatch(name), "SCENARIO_NAME")
        result = calculate(document)
        current = (result["currency"], result["minor_unit_exponent"], len(result["months"]))
        require(basis is None or basis == current, "SCENARIO_BASIS_MISMATCH")
        basis = current
        results[name] = result
    return results


def break_even_document(data):
    fields(data, {"schema_version", "currency", "minor_unit_exponent", "fixed_cost_minor",
                  "benefit_per_unit_minor", "cost_per_unit_minor"})
    require(type(data["schema_version"]) is int and data["schema_version"] == 1, "SCHEMA_INVALID")
    require(type(data["currency"]) is str and CURRENCY.fullmatch(data["currency"]), "CURRENCY_INVALID")
    integer(data["minor_unit_exponent"], 4)
    threshold = linear_break_even(data["fixed_cost_minor"], data["benefit_per_unit_minor"],
                                  data["cost_per_unit_minor"])
    return {**threshold, "currency": data["currency"], "minor_unit_exponent": data["minor_unit_exponent"],
            "model": "LINEAR_UNDISCOUNTED", "evidence_authenticity": "NOT_VERIFIED",
            "decision_authorized": False}


def scenario_document(data):
    results = compare_scenarios(data)
    complete = all(row["status"] == "CALCULATED" for row in results.values())
    return {"status": "CALCULATED" if complete else "INSUFFICIENT_DATA",
            "scenarios": results, "decision_authorized": False}


def price_document(data):
    """Total price for one cost ID at zero net cash flow over the horizon."""
    fields(data, {"scenario", "cost_effect_id"})
    scenario = data["scenario"]
    key = data["cost_effect_id"]
    require(type(key) is str and ID.fullmatch(key), "EFFECT_INVALID")
    key = key.casefold()
    calculate(scenario)  # Validate even the price entries before excluding them.
    selected = []

    def other_costs(items):
        kept = []
        for item in items:
            if item["effect_id"].casefold() == key:
                selected.append(item)
            else:
                kept.append(item)
        return kept

    opening = other_costs(scenario["opening_costs"])
    months = [{**row, "costs": other_costs(row["costs"])} for row in scenario["months"]]
    require(selected, "PRICE_NOT_FOUND")
    require(len({item["kind"] for item in selected}) == 1
            and all(item["effect_id"].casefold() != key for row in months for item in row["benefits"]),
            "PRICE_AMBIGUOUS")
    result = calculate({**scenario, "opening_costs": opening, "months": months})
    financial = result["financial"]
    other = ceiling = None
    status = result["status"]
    if status == "CALCULATED":
        other = financial["tco_minor"]
        ceiling = financial["net_minor"]
        if ceiling < 0:
            status, ceiling = "UNREACHABLE", None
    return {"status": status, "currency": result["currency"],
            "minor_unit_exponent": result["minor_unit_exponent"], "months": len(scenario["months"]),
            "other_costs_minor": other, "max_total_price_minor": ceiling,
            "price_entries": len(selected), "overlap_review": "NOT_VERIFIED",
            "assumption_present": result["assumption_present"], "evidence_authenticity": "NOT_VERIFIED",
            "decision_authorized": False}


def contribution_document(data):
    """Estimate demand-constrained incremental contribution for one declared period."""
    fields(data, {"schema_version", "currency", "minor_unit_exponent", "period", "unit",
                  "capacity", "demand", "margin_per_unit_minor"})
    require(type(data["schema_version"]) is int and data["schema_version"] == 1, "SCHEMA_INVALID")
    require(type(data["currency"]) is str and CURRENCY.fullmatch(data["currency"]), "CURRENCY_INVALID")
    integer(data["minor_unit_exponent"], 4)
    evidence(data["period"])
    evidence(data["unit"])
    assumed = False
    values = {}
    for key in ("capacity", "demand", "margin_per_unit_minor"):
        item = data[key]
        fields(item, {"value", "basis", "evidence_ref"})
        evidence(item["evidence_ref"])
        value, basis = item["value"], item["basis"]
        require(basis in ("MEASURED", "ASSUMPTION", "UNKNOWN")
                and (basis == "UNKNOWN") == (value is None), "BASIS_INVALID")
        if value is not None:
            if key == "margin_per_unit_minor":
                require(type(value) is int and abs(value) <= MAX_AMOUNT, "NUMBER_INVALID")
            else:
                integer(value, 10**9)
        assumed |= basis == "ASSUMPTION"
        values[key] = value
    complete = all(value is not None for value in values.values())
    units = min(values["capacity"], values["demand"]) if complete else None
    contribution = units * values["margin_per_unit_minor"] if complete else None
    return {"status": "CALCULATED" if complete else "INSUFFICIENT_DATA",
            "currency": data["currency"], "minor_unit_exponent": data["minor_unit_exponent"],
            "period": data["period"], "unit": data["unit"], "incremental_units": units,
            "contribution_minor": contribution, "assumption_present": assumed,
            "evidence_authenticity": "NOT_VERIFIED", "cashflow_posted": False,
            "decision_authorized": False}


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "DUPLICATE_KEY")
        result[key] = value
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--compare-scenarios", action="store_true")
    modes.add_argument("--linear-break-even", action="store_true")
    modes.add_argument("--incremental-contribution", action="store_true")
    modes.add_argument("--price-ceiling", action="store_true")
    args = parser.parse_args()
    try:
        raw = sys.stdin.buffer.read(MAX_BYTES + 1)
        require(len(raw) <= MAX_BYTES, "INPUT_LIMIT")
        data = json.loads(raw.decode("utf-8"), object_pairs_hook=unique)
        if args.price_ceiling:
            result = price_document(data)
        elif args.incremental_contribution:
            result = contribution_document(data)
        elif args.linear_break_even:
            result = break_even_document(data)
        elif args.compare_scenarios:
            result = scenario_document(data)
        else:
            result = calculate(data)
        code = 1 if result["status"] == "INSUFFICIENT_DATA" else 0
    except ValueErrorInput as exc:
        result, code = {"status": "BLOCKED", "reason": str(exc), "decision_authorized": False}, 2
    except (ValueError, UnicodeError, RecursionError, OSError):
        result, code = {"status": "BLOCKED", "reason": "INPUT_INVALID", "decision_authorized": False}, 2
    print(json.dumps(result, sort_keys=True))
    return code


if __name__ == "__main__":
    sys.exit(main())
