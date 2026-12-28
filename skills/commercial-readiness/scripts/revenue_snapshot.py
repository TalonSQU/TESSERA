#!/usr/bin/env python3
"""Compare declared revenue and variable contribution for two cohorts."""
import argparse
from datetime import date
import hashlib
import json
import re
import sys

LIMIT = 65536
MAX_AMOUNT = 10**15


def fields(obj, names):
    if type(obj) is not dict or set(obj) != set(names.split()):
        raise ValueError("invalid fields")


def number(value):
    if type(value) is not int or not 0 <= value <= MAX_AMOUNT:
        raise ValueError("invalid number")
    return value


def day(value):
    if type(value) is not str or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        raise ValueError("invalid date")
    return date.fromisoformat(value)


def evaluate(data):
    fields(data, "schema_version currency period cohorts")
    if type(data["schema_version"]) is not int or data["schema_version"] != 1:
        raise ValueError("invalid version")
    currency = data["currency"]
    if type(currency) is not str or not re.fullmatch(r"[A-Z]{3}", currency):
        raise ValueError("invalid currency")
    fields(data["period"], "start end")
    if day(data["period"]["start"]) >= day(data["period"]["end"]):
        raise ValueError("invalid period")
    fields(data["cohorts"], "baseline variant")
    cohorts = {}
    for name in ("baseline", "variant"):
        row = data["cohorts"][name]
        fields(row, "orders gross_minor refund_minor variable_cost_minor source")
        orders, gross, refund = (number(row[k]) for k in ("orders", "gross_minor", "refund_minor"))
        cost = row["variable_cost_minor"]
        if cost is not None:
            number(cost)
        source = row["source"]
        if type(source) is not str or not source.strip() or len(source) > 256 or not source.isprintable():
            raise ValueError("invalid source")
        if refund > gross or (orders == 0 and gross != 0):
            raise ValueError("inconsistent totals")
        net = gross - refund
        cohorts[name] = {"orders": orders, "net_minor": net,
                         "contribution_minor": None if cost is None else net - cost,
                         "net_per_order_minor": None if not orders else
                         {"numerator": net, "denominator": orders}}
    base, variant = cohorts["baseline"], cohorts["variant"]
    a, b = base["contribution_minor"], variant["contribution_minor"]
    return {"status": "CALCULATED_FROM_DECLARED_TOTALS", "currency": currency,
            "period": data["period"], "cohorts": cohorts,
            "net_delta_minor": variant["net_minor"] - base["net_minor"],
            "contribution_delta_minor": None if a is None or b is None else b - a,
            "evidence": "NOT_VERIFIED", "causality": "NOT_ESTABLISHED"}


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate key")
        result[key] = value
    return result


def invalid_constant(_):
    raise ValueError("invalid number")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    try:
        raw = sys.stdin.buffer.read(LIMIT + 1)
        if len(raw) > LIMIT:
            raise ValueError("input limit")
        result = evaluate(json.loads(raw.decode("utf-8"), object_pairs_hook=unique,
                                     parse_constant=invalid_constant))
        result["input_sha256"] = hashlib.sha256(raw).hexdigest()
        status = 0
    except (ValueError, UnicodeError, TypeError, RecursionError):
        result, status = {"status": "INVALID"}, 2
    print(json.dumps(result, sort_keys=True))
    return status


if __name__ == "__main__":
    sys.exit(main())
