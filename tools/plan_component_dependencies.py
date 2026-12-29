#!/usr/bin/env python3
"""Resolve supplied skill dependency contracts against the existing catalog offline."""
from __future__ import annotations

from graphlib import CycleError, TopologicalSorter
import json
import sys

from plan_release_manager import (CompositionError, ID, MAX_BYTES, SHA, VERSION,
                                  catalog_index, fields, require, unique, valid)

MAX_COMPONENTS = 128
MAX_EDGES = 4096


def names(values, limit):
    require(type(values) is list and len(values) <= limit
            and all(valid(value, ID, 64) for value in values), "NAMES_INVALID")
    require(len(set(values)) == len(values), "NAMES_DUPLICATE")
    return set(values)


def resolve(data):
    fields(data, {"schema_version", "catalog", "pins", "contracts", "roots", "host_capabilities"})
    require(type(data["schema_version"]) is int and data["schema_version"] == 1, "SCHEMA_INVALID")
    catalog = catalog_index(data["catalog"])
    contracts, pins = data["contracts"], data["pins"]
    require(type(contracts) is dict and 0 < len(contracts) <= MAX_COMPONENTS
            and set(contracts) <= catalog.keys(), "CONTRACTS_INVALID")
    require(type(pins) is dict and set(pins) == set(contracts), "PINS_INVALID")
    roots = names(data["roots"], MAX_COMPONENTS)
    host = names(data["host_capabilities"], MAX_COMPONENTS)
    require(roots and roots <= contracts.keys(), "ROOTS_INVALID")
    graph, required, edges = {}, {}, 0
    for name in sorted(contracts):
        contract, pin = contracts[name], pins[name]
        fields(contract, {"depends_on", "requires"})
        fields(pin, {"ref", "commit"})
        require(pin["ref"] == catalog[name]["ref"] and valid(pin["commit"], SHA, 40)
                and pin["commit"] != "0" * 40, "PIN_MISMATCH")
        deps = contract["depends_on"]
        require(type(deps) is dict and set(deps) <= contracts.keys(), "DEPENDENCY_MISSING")
        edges += len(deps)
        require(edges <= MAX_EDGES, "DEPENDENCY_LIMIT")
        for dep, version in deps.items():
            require(valid(version, VERSION, 32) and version == catalog[dep]["version"],
                    "DEPENDENCY_VERSION_CONFLICT")
        graph[name] = sorted(deps)
        required[name] = names(contract["requires"], MAX_COMPONENTS)
    try:
        # Validate even unused declarations so a malformed contract cannot be hidden.
        order = list(TopologicalSorter(graph).static_order())
    except CycleError:
        raise CompositionError("DEPENDENCY_CYCLE") from None
    selected, pending = set(), list(roots)
    while pending:
        name = pending.pop()
        if name not in selected:
            selected.add(name)
            pending.extend(graph[name])
    require(all(required[name] <= host for name in selected), "CAPABILITY_DENIED")
    components = [{"id": name, "version": catalog[name]["version"], "ref": pins[name]["ref"],
                   "commit": pins[name]["commit"], "depends_on": graph[name],
                   "requires": sorted(required[name])} for name in order if name in selected]
    return {"status": "PLAN_PREPARED", "components": components, "source_authenticity": "NOT_VERIFIED",
            "host_capabilities_verified": False, "execution": "NOT_RUN", "authorization_granted": False}


def main():
    try:
        raw = sys.stdin.buffer.read(MAX_BYTES + 1)
        require(len(raw) <= MAX_BYTES, "INPUT_LIMIT")
        result = resolve(json.loads(raw.decode("utf-8"), object_pairs_hook=unique))
        code = 0
    except CompositionError as exc:
        result, code = {"status": "BLOCKED", "reason": str(exc), "authorization_granted": False}, 2
    except (ValueError, UnicodeError, RecursionError, OSError, TypeError):
        result, code = {"status": "BLOCKED", "reason": "INPUT_INVALID", "authorization_granted": False}, 2
    print(json.dumps(result, sort_keys=True))
    return code


if __name__ == "__main__":
    sys.exit(main())
