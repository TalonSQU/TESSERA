#!/usr/bin/env python3
"""Bind a supplied profile ceiling to a supplied catalog resolution. Never execute."""
import json
import sys

from plan_profile_composition import compose
from plan_resolved_components import bind
from plan_release_manager import CompositionError, MAX_BYTES, fields, require, unique


def plan(data):
    fields(data, {"schema_version", "profile", "components"})
    require(type(data["schema_version"]) is int and data["schema_version"] == 1, "SCHEMA_INVALID")
    components = data["components"]
    fields(components, {"schema_version", "catalog", "resolution", "contracts", "roots"})
    # The profile is the single source of the supplied host ceiling.
    ceiling = compose(data["profile"])
    result = bind({**components, "host_capabilities": ceiling["effective_capabilities"]})
    return {"status": "PLAN_PREPARED", "profile": ceiling,
            "component_plan": result, "host_capabilities_verified": False,
            "source_authenticity": "NOT_VERIFIED", "execution": "NOT_RUN",
            "authorization_granted": False}


def main():
    try:
        raw = sys.stdin.buffer.read(MAX_BYTES + 1)
        require(len(raw) <= MAX_BYTES, "INPUT_LIMIT")
        result = plan(json.loads(raw.decode("utf-8"), object_pairs_hook=unique))
        code = 0
    except CompositionError as exc:
        result, code = {"status": "BLOCKED", "reason": str(exc), "authorization_granted": False}, 2
    except (ValueError, UnicodeError, RecursionError, OSError, TypeError):
        result, code = {"status": "BLOCKED", "reason": "INPUT_INVALID", "authorization_granted": False}, 2
    print(json.dumps(result, sort_keys=True))
    return code


if __name__ == "__main__":
    sys.exit(main())
