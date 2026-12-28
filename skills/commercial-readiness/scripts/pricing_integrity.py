#!/usr/bin/env python3
"""Compare a declared order quote against a separately supplied catalog snapshot."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

LIMIT = 65536
MAX_AMOUNT = 10**12
SKU = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}\Z")
CURRENCY = re.compile(r"[A-Z]{3}\Z")


def amount(value):
    if type(value) is not int or not 0 <= value <= MAX_AMOUNT:
        raise ValueError("invalid amount")
    return value


def evaluate(data):
    fields = {"schema_version", "currency", "catalog", "lines",
              "discount_minor", "shipping_minor", "total_minor"}
    if not isinstance(data, dict) or set(data) != fields:
        raise ValueError("invalid contract")
    if type(data["schema_version"]) is not int or data["schema_version"] != 1:
        raise ValueError("invalid version")
    currency = data["currency"]
    if not isinstance(currency, str) or not CURRENCY.fullmatch(currency):
        raise ValueError("invalid currency")
    catalog, lines = data["catalog"], data["lines"]
    if not isinstance(catalog, dict) or not 1 <= len(catalog) <= 1000:
        raise ValueError("invalid catalog")
    for sku, price in catalog.items():
        if not isinstance(sku, str) or not SKU.fullmatch(sku):
            raise ValueError("invalid sku")
        amount(price)
    if not isinstance(lines, list) or not 1 <= len(lines) <= 1000:
        raise ValueError("invalid lines")
    seen, findings = set(), []
    subtotal = 0
    complete = True
    for line in lines:
        if not isinstance(line, dict) or set(line) != {"sku", "quantity", "unit_minor"}:
            raise ValueError("invalid line")
        sku, quantity = line["sku"], line["quantity"]
        if not isinstance(sku, str) or not SKU.fullmatch(sku) or sku in seen:
            raise ValueError("invalid or duplicate sku")
        seen.add(sku)
        if type(quantity) is not int or not 1 <= quantity <= 1000:
            raise ValueError("invalid quantity")
        quoted = amount(line["unit_minor"])
        if sku not in catalog:
            findings.append({"code": "SKU_NOT_IN_CATALOG", "sku": sku})
            complete = False
        else:
            if quoted != catalog[sku]:
                findings.append({"code": "UNIT_PRICE_MISMATCH", "sku": sku})
            subtotal += catalog[sku] * quantity
    discount = amount(data["discount_minor"])
    shipping = amount(data["shipping_minor"])
    total = amount(data["total_minor"])
    expected = None
    if complete:
        if discount > subtotal:
            findings.append({"code": "DISCOUNT_EXCEEDS_SUBTOTAL"})
        else:
            expected = subtotal - discount + shipping
            if total != expected:
                findings.append({"code": "TOTAL_MISMATCH"})
    return {"status": "MISMATCH_RECORDED" if findings else "MATCH_RECORDED",
            "currency": currency, "expected_total_minor": expected,
            "findings": findings, "source_authenticity": "NOT_VERIFIED",
            "discount_authorization": "NOT_VERIFIED"}


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate key")
        result[key] = value
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.input.is_symlink() or not args.input.is_file():
            raise ValueError("invalid file")
        with args.input.open("rb") as stream:
            raw = stream.read(LIMIT + 1)
        if len(raw) > LIMIT:
            raise ValueError("input limit")
        result = evaluate(json.loads(raw.decode("utf-8"), object_pairs_hook=unique))
        result["input_sha256"] = hashlib.sha256(raw).hexdigest()
        print(json.dumps(result, sort_keys=True))
        return 0 if result["status"] == "MATCH_RECORDED" else 1
    except (OSError, ValueError, TypeError, RecursionError):
        print("BLOCKED: INVALID_INPUT", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
