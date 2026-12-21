#!/usr/bin/env python3
"""Check a supplied research citation map; never fetch or authenticate sources."""
from __future__ import annotations

from collections import Counter
from datetime import date
import hashlib
import json
import re
import sys

MAX_BYTES = 256 * 1024
MAX_ROWS = 512
MAX_REFS = 64
ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,95}\Z")
DAY = re.compile(r"\d{4}-\d{2}-\d{2}\Z")
ACCESS = frozenset({"FULL", "PARTIAL", "UNAVAILABLE"})


class MapError(ValueError):
    pass


def require(ok, code):
    if not ok:
        raise MapError(code)


def fields(obj, keys):
    require(type(obj) is dict and set(obj) == set(keys), "MAP_SCHEMA")


def ident(value):
    require(type(value) is str and ID.fullmatch(value), "MAP_ID")
    return value


def day(value):
    require(type(value) is str and DAY.fullmatch(value), "MAP_DATE")
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise MapError("MAP_DATE") from None


def text(value):
    require(type(value) is str and 0 < len(value) <= 1024 and value.strip()
            and not any(ord(c) < 32 or 0x7f <= ord(c) <= 0x9f
                        or 0xd800 <= ord(c) <= 0xdfff for c in value), "MAP_TEXT")
    return value


def rows(value, *, allow_empty=False):
    require(type(value) is list and (allow_empty or len(value) > 0)
            and len(value) <= MAX_ROWS, "MAP_ROWS")
    return value


def unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "MAP_DUPLICATE_KEY")
        result[key] = value
    return result


def refs(value, sources):
    require(type(value) is list and len(value) <= MAX_REFS, "MAP_REFS")
    ids = [ident(item) for item in value]
    require(len(set(ids)) == len(ids) and all(item in sources for item in ids),
            "MAP_REFS")
    return ids


def evaluate(data, max_age_days=None):
    require(max_age_days is None or (type(max_age_days) is int and 0 <= max_age_days <= 36500),
            "MAP_AGE_POLICY")
    fields(data, ("schema_version", "as_of", "sources", "claims"))
    require(type(data["schema_version"]) is int and data["schema_version"] == 1,
            "MAP_VERSION")
    as_of = day(data["as_of"])
    sources = {}
    locators = set()
    stale = set()
    for row in rows(data["sources"], allow_empty=True):
        fields(row, ("id", "origin", "locator", "access", "observed_on"))
        key = ident(row["id"])
        require(key not in sources, "MAP_DUPLICATE_SOURCE")
        ident(row["origin"])
        locator = text(row["locator"])
        require(locator not in locators, "MAP_DUPLICATE_LOCATOR")
        locators.add(locator)
        require(type(row["access"]) is str and row["access"] in ACCESS, "MAP_ACCESS")
        observed = day(row["observed_on"])
        require(observed <= as_of, "MAP_FUTURE_OBSERVATION")
        if max_age_days is not None and (as_of - observed).days > max_age_days:
            stale.add(key)
        sources[key] = row
    seen = set()
    claims = []
    for row in rows(data["claims"]):
        fields(row, ("id", "support", "counter"))
        key = ident(row["id"])
        require(key not in seen, "MAP_DUPLICATE_CLAIM")
        seen.add(key)
        support = refs(row["support"], sources)
        counter = refs(row["counter"], sources)
        require(not set(support) & set(counter), "MAP_AMBIGUOUS_RELATION")
        full_support = sorted(k for k in support if sources[k]["access"] == "FULL" and k not in stale)
        full_counter = sorted(k for k in counter if sources[k]["access"] == "FULL" and k not in stale)
        unresolved = sorted(k for k in support + counter if sources[k]["access"] != "FULL" or k in stale)
        # Access and origin are supplied observations, not independent evidence.
        if full_support and full_counter:
            state = "CONFLICT_RECORDED"
        elif full_counter:
            state = "COUNTER_RECORDED"
        elif full_support:
            state = "SUPPORT_RECORDED"
        else:
            state = "NO_FULL_SOURCE_RECORDED"
        claims.append({
            "id": key, "state": state,
            "full_support": full_support, "full_counter": full_counter,
            "unresolved": unresolved,
            "stale": sorted(set(support + counter) & stale),
            "declared_support_origins": len({sources[k]["origin"] for k in full_support}),
            "declared_counter_origins": len({sources[k]["origin"] for k in full_counter}),
        })
    claims.sort(key=lambda row: row["id"])
    canonical = json.dumps(data, sort_keys=True, ensure_ascii=True,
                           separators=(",", ":"), allow_nan=False).encode("ascii")
    return {
        "schema_version": 1, "status": "MAP_VALIDATED",
        "map_sha256": hashlib.sha256(canonical).hexdigest(),
        "counts": dict(sorted(Counter(row["state"] for row in claims).items())),
        "claims": claims, "max_age_days": max_age_days, "coverage_scope": "SUPPLIED_CLAIMS_ONLY",
        "source_authenticity": "NOT_VERIFIED",
        "claim_support": "NOT_VERIFIED",
        "source_independence": "NOT_VERIFIED",
        "search_completeness": "NOT_VERIFIED",
        "execution_authorized": False,
    }


def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--max-age-days", type=int, help="Optional age limit relative to supplied as_of")
    args = parser.parse_args()
    try:
        raw = sys.stdin.buffer.read(MAX_BYTES + 1)
        require(0 < len(raw) <= MAX_BYTES, "MAP_SIZE")
        result = evaluate(json.loads(raw, object_pairs_hook=unique_pairs), args.max_age_days)
    except (MapError, OSError, UnicodeError, ValueError, RecursionError) as exc:
        print(str(exc) if isinstance(exc, MapError) else "MAP_INPUT_INVALID", file=sys.stderr)
        return 2
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
