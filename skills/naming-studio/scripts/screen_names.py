#!/usr/bin/env python3
"""Screen proposed names against an explicitly supplied namespace, without writes."""
from __future__ import annotations

from collections import Counter
import json
import re
import sys
import unicodedata

MAX_BYTES = 1024 * 1024
MAX_RESERVED = 4096
MAX_CANDIDATES = 64
SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*\Z")
DEVICE = re.compile(r"(?:con|prn|aux|nul|com[1-9]|lpt[1-9]|conin|conout)\Z")


class InputError(ValueError):
    pass


def require(ok, code):
    if not ok:
        raise InputError(code)


def fields(row, expected):
    require(type(row) is dict and set(row) == expected, "SCHEMA_INVALID")


def visible(value, limit):
    require(type(value) is str and 0 < len(value) <= limit and value.isprintable()
            and value == value.strip(), "TEXT_INVALID")
    return value


def normalized(value):
    return unicodedata.normalize("NFKC", unicodedata.normalize("NFKC", value).casefold())


def display_key(value):
    return " ".join(normalized(value).split())


def slug_valid(value):
    return len(value) <= 64 and SLUG.fullmatch(value) is not None and DEVICE.fullmatch(value) is None


def names(row):
    fields(row, {"technical_id", "display_name"})
    technical = visible(row["technical_id"], 256)
    display = visible(row["display_name"], 128)
    return technical, display


def screen(document):
    fields(document, {"schema_version", "snapshot_complete", "snapshot_ref", "reserved", "candidates"})
    require(type(document["schema_version"]) is int and document["schema_version"] == 1
            and type(document["snapshot_complete"]) is bool, "SCHEMA_INVALID")
    visible(document["snapshot_ref"], 256)
    reserved, candidates = document["reserved"], document["candidates"]
    require(type(reserved) is list and len(reserved) <= MAX_RESERVED, "RESERVED_LIMIT")
    require(type(candidates) is list and 0 < len(candidates) <= MAX_CANDIDATES, "CANDIDATE_LIMIT")
    observed = [names(row) for row in reserved]
    require(len(set(observed)) == len(observed), "DUPLICATE_RESERVED_ROW")
    proposed = [names(row) for row in candidates]
    reserved_ids = Counter(normalized(t) for t, _ in observed)
    reserved_labels = Counter(display_key(d) for _, d in observed)
    shortlist_ids = Counter(normalized(t) for t, _ in proposed)
    shortlist_labels = Counter(display_key(d) for _, d in proposed)
    complete = document["snapshot_complete"]
    rows = []
    for index, (technical, display) in enumerate(proposed, 1):
        key, label = normalized(technical), display_key(display)
        checks = {"existing_technical": reserved_ids[key], "existing_display": reserved_labels[label],
                  "shortlist_technical": shortlist_ids[key] - 1,
                  "shortlist_display": shortlist_labels[label] - 1}
        valid = slug_valid(technical)
        status = ("INVALID_PORTABLE_ID" if not valid else
                  "COLLISION_IN_SUPPLIED_NAMES" if any(checks.values()) else
                  "NO_COLLISION_IN_SUPPLIED_SNAPSHOT" if complete else "INCOMPLETE_SNAPSHOT")
        rows.append({"index": index, "status": status, "portable_id_valid": valid, **checks})
    clear = all(row["status"] == "NO_COLLISION_IN_SUPPLIED_SNAPSHOT" for row in rows)
    return {"status": "NO_COLLISION_IN_SUPPLIED_SNAPSHOT" if clear else "REVIEW_REQUIRED",
            "reserved_count": len(observed), "candidates": rows,
            "supplied_snapshot_complete": complete,
            "snapshot_authenticity": "NOT_VERIFIED", "external_availability": "NOT_VERIFIED",
            "confusable_screening": "NOT_VERIFIED", "legal_clearance": "NOT_VERIFIED",
            "owner_approval": "NOT_VERIFIED", "authorization_granted": False}


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "DUPLICATE_KEY")
        result[key] = value
    return result


def main():
    try:
        raw = sys.stdin.buffer.read(MAX_BYTES + 1)
        require(len(raw) <= MAX_BYTES, "INPUT_LIMIT")
        result = screen(json.loads(raw.decode("utf-8"), object_pairs_hook=unique))
        code = 0 if result["status"] == "NO_COLLISION_IN_SUPPLIED_SNAPSHOT" else 1
    except InputError as exc:
        result, code = {"status": "BLOCKED", "reason": str(exc), "authorization_granted": False}, 2
    except (ValueError, UnicodeError, RecursionError, OSError):
        result, code = {"status": "BLOCKED", "reason": "INPUT_INVALID", "authorization_granted": False}, 2
    print(json.dumps(result, sort_keys=True))
    return code


if __name__ == "__main__":
    sys.exit(main())
