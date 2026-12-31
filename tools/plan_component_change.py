#!/usr/bin/env python3
"""Compare supplied offline component plans and identify dependent reviews."""
import json
import sys
from plan_resolved_components import bind
from plan_profiled_components import plan as plan_profiled
from plan_release_manager import CompositionError, MAX_BYTES, fields, require, unique


def compare(data):
    fields(data, {"schema_version", "before", "after"})
    require(type(data["schema_version"]) is int and data["schema_version"] == 1, "SCHEMA_INVALID")
    before, after = data["before"], data["after"]
    if any(isinstance(side, dict) and "profile" in side for side in (before, after)):
        # Both sides must use the profile contract. Validate each ceiling before
        # comparing components, including when the component pins are unchanged.
        old_profile, new_profile = plan_profiled(before), plan_profiled(after)
        old_caps = old_profile["profile"]["effective_capabilities"]
        new_caps = new_profile["profile"]["effective_capabilities"]
        def resolved(side, caps):
            return {**side["components"], "host_capabilities": caps}
        result = compare({"schema_version": 1, "before": resolved(before, old_caps),
                          "after": resolved(after, new_caps)})
        return {**result, "capabilities_added": sorted(set(new_caps) - set(old_caps)),
                "capabilities_removed": sorted(set(old_caps) - set(new_caps)),
                "profile_review_required": before["profile"] != after["profile"],
                "host_capabilities_verified": False}
    old, new = bind(before), bind(after)
    require(before["catalog"]["repository"] == after["catalog"]["repository"], "REPOSITORY_MISMATCH")

    def index(plan):
        return {row["id"]: {**row, **plan["supplied_trees"][row["id"]]}
                for row in plan["components"]}

    a, b = index(old), index(new)
    added, removed = set(b) - set(a), set(a) - set(b)
    changed = {name for name in set(a) & set(b) if a[name] != b[name]}
    affected = added | removed | changed
    while True:
        dependents = {name for graph in (a, b) for name, row in graph.items()
                      if set(row["depends_on"]) & affected}
        if dependents <= affected:
            break
        affected |= dependents
    return {"status": "REVIEW_PLAN_PREPARED", "added": sorted(added), "removed": sorted(removed),
            "changed": sorted(changed), "review_order": [name for name in b if name in affected],
            "retirement_order": [name for name in reversed(a) if name in removed],
            "before_resolution_sha256": old["resolution_sha256"],
            "after_resolution_sha256": new["resolution_sha256"],
            "source_authenticity": "NOT_VERIFIED", "execution": "NOT_RUN",
            "authorization_granted": False}


def main():
    try:
        raw = sys.stdin.buffer.read(MAX_BYTES + 1)
        require(0 < len(raw) <= MAX_BYTES, "INPUT_LIMIT")
        result = compare(json.loads(raw.decode("utf-8"), object_pairs_hook=unique))
        code = 0
    except CompositionError as exc:
        result, code = {"status": "BLOCKED", "reason": str(exc), "authorization_granted": False}, 2
    except (ValueError, UnicodeError, RecursionError, OSError, TypeError, KeyError):
        result, code = {"status": "BLOCKED", "reason": "INPUT_INVALID", "authorization_granted": False}, 2
    print(json.dumps(result, sort_keys=True))
    return code


if __name__ == "__main__":
    sys.exit(main())
