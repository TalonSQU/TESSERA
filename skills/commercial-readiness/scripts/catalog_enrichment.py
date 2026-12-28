#!/usr/bin/env python3
"""Compare declared catalog enrichment evidence with an independent inventory."""
import argparse
from datetime import date
import hashlib
import json
from pathlib import Path
import re
import sys

LIMIT = 65536
ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}\Z")
HASH = re.compile(r"[a-f0-9]{64}\Z")


def fields(row, names):
    if not isinstance(row, dict) or set(row) != set(names.split()):
        raise ValueError("invalid fields")


def identifier(value):
    if not isinstance(value, str) or not ID.fullmatch(value):
        raise ValueError("invalid identifier")
    return value


def optional_text(value):
    if value is not None and (not isinstance(value, str) or not value.strip() or len(value) > 256):
        raise ValueError("invalid text")
    return value


def day(value):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        raise ValueError("invalid date")
    return date.fromisoformat(value)


def pair(row):
    return identifier(row["sku"]), identifier(row["variant"])


def evaluate(data):
    fields(data, "schema_version as_of max_age_days expected attributes images")
    if type(data["schema_version"]) is not int or data["schema_version"] != 1:
        raise ValueError("invalid version")
    today = day(data["as_of"])
    age = data["max_age_days"]
    if type(age) is not int or not 0 <= age <= 3650:
        raise ValueError("invalid age")
    for group in ("expected", "attributes", "images"):
        if not isinstance(data[group], list) or len(data[group]) > 1000:
            raise ValueError("invalid list")
    if not data["expected"]:
        raise ValueError("empty inventory")
    expected, required = set(), set()
    for row in data["expected"]:
        fields(row, "sku variant attributes")
        key = pair(row)
        if key in expected:
            raise ValueError("duplicate inventory")
        expected.add(key)
        attrs = row["attributes"]
        if not isinstance(attrs, list) or not 1 <= len(attrs) <= 100:
            raise ValueError("invalid attributes")
        for attr in attrs:
            item = (*key, identifier(attr))
            if item in required:
                raise ValueError("duplicate attribute")
            required.add(item)
    findings, seen, covered = [], set(), set()

    def finding(code, key, attr=None):
        entry = {"code": code, "sku": key[0], "variant": key[1]}
        if attr is not None:
            entry["attribute"] = attr
        findings.append(entry)

    for row in data["attributes"]:
        fields(row, "sku variant attribute value unit source observed_on verification")
        key = pair(row)
        attr = identifier(row["attribute"])
        item = (*key, attr)
        if item in seen:
            raise ValueError("duplicate attribute record")
        seen.add(item)
        value = optional_text(row["value"])
        optional_text(row["unit"])
        source = optional_text(row["source"])
        observed = None if row["observed_on"] is None else day(row["observed_on"])
        if observed is not None and observed > today:
            raise ValueError("future observation")
        if row["verification"] not in ("VERIFIED", "UNKNOWN", "CONFLICT"):
            raise ValueError("invalid verification")
        if key not in expected:
            finding("UNEXPECTED_VARIANT", key, attr)
        elif item not in required:
            finding("UNEXPECTED_ATTRIBUTE", key, attr)
        elif not value or not source or observed is None or row["verification"] != "VERIFIED":
            finding("UNVERIFIED_ATTRIBUTE", key, attr)
        elif (today - observed).days > age:
            finding("STALE_ATTRIBUTE", key, attr)
        else:
            covered.add(item)
    for item in sorted(required - seen):
        finding("MISSING_ATTRIBUTE", item[:2], item[2])

    images, accepted = set(), 0
    for row in data["images"]:
        fields(row, "sku variant asset_id sha256 rights rights_source")
        key = pair(row)
        identifier(row["asset_id"])
        digest = optional_text(row["sha256"])
        if digest is not None and not HASH.fullmatch(digest):
            raise ValueError("invalid digest")
        source = optional_text(row["rights_source"])
        if row["rights"] not in ("VERIFIED", "UNKNOWN", "DENIED"):
            raise ValueError("invalid rights")
        if key in images:
            raise ValueError("duplicate image record")
        images.add(key)
        if key not in expected:
            finding("UNEXPECTED_VARIANT", key)
        elif not digest:
            finding("IMAGE_DIGEST_UNKNOWN", key)
        elif row["rights"] != "VERIFIED" or not source:
            finding("IMAGE_RIGHTS_UNKNOWN", key)
        else:
            accepted += 1
    for key in sorted(expected - images):
        finding("MISSING_IMAGE", key)
    return {"status": "INCOMPLETE_RECORDED" if findings else "COMPLETE_RECORDED",
            "attributes_expected": len(required), "attributes_covered": len(covered),
            "variants_expected": len(expected), "images_covered": accepted,
            "findings": findings, "source_authenticity": "NOT_VERIFIED",
            "publication_authorization": "NOT_VERIFIED"}


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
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
        return 0 if result["status"] == "COMPLETE_RECORDED" else 1
    except (OSError, ValueError, TypeError, RecursionError):
        print("BLOCKED: INVALID_INPUT", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
