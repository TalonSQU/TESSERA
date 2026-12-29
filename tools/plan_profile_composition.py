#!/usr/bin/env python3
"""Compose supplied execution restrictions without granting authority."""
import json
import sys

from plan_component_dependencies import names
from plan_release_manager import CompositionError, MAX_BYTES, fields, require, unique

LIMIT = 128


def compose(data):
    fields(data, {"schema_version", "host_capabilities", "selected", "profiles"})
    require(type(data["schema_version"]) is int and data["schema_version"] == 1, "SCHEMA_INVALID")
    host = names(data["host_capabilities"], LIMIT)
    selected = names(data["selected"], LIMIT)
    profiles = data["profiles"]
    require(type(profiles) is dict and 0 < len(profiles) <= LIMIT, "PROFILES_INVALID")
    names(list(profiles), LIMIT)
    require(selected and selected <= profiles.keys(), "PROFILE_UNKNOWN")
    parsed = {}
    for name in sorted(profiles):
        row = profiles[name]
        fields(row, {"allow", "deny", "requires", "conflicts_with"})
        allow, deny, requires, conflicts = (names(row[key], LIMIT)
                                           for key in ("allow", "deny", "requires", "conflicts_with"))
        require(conflicts <= profiles.keys(), "PROFILE_UNKNOWN")
        require(name not in conflicts, "PROFILE_CONFLICT")
        parsed[name] = allow, deny, requires, conflicts
    effective, required = set(host), set()
    for name in sorted(selected):
        allow, deny, requires, conflicts = parsed[name]
        require(not conflicts & selected, "PROFILE_CONFLICT")
        effective &= allow
        required |= requires
    for name in selected:
        effective -= parsed[name][1]
    require(required <= effective, "CAPABILITY_DENIED")
    return {"status": "PLAN_PREPARED", "profiles": sorted(selected),
            "effective_capabilities": sorted(effective), "host_capabilities_verified": False,
            "execution": "NOT_RUN", "authorization_granted": False}


def main():
    try:
        raw = sys.stdin.buffer.read(MAX_BYTES + 1)
        require(len(raw) <= MAX_BYTES, "INPUT_LIMIT")
        result = compose(json.loads(raw.decode("utf-8"), object_pairs_hook=unique))
        code = 0
    except CompositionError as exc:
        result, code = {"status": "BLOCKED", "reason": str(exc), "authorization_granted": False}, 2
    except (ValueError, UnicodeError, RecursionError, OSError, TypeError):
        result, code = {"status": "BLOCKED", "reason": "INPUT_INVALID", "authorization_granted": False}, 2
    print(json.dumps(result, sort_keys=True))
    return code


if __name__ == "__main__":
    sys.exit(main())
