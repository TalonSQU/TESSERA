#!/usr/bin/env python3
"""Validate a supplied read-only release-manager composition; never execute it."""
from __future__ import annotations

import json
import re
import sys

MAX_BYTES = 262144
ID = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*\Z")
VERSION = re.compile(r"(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\Z")
SHA = re.compile(r"[0-9a-f]{40}\Z")
STEPS = (
    ("inventory", "project-audit", "inspect"),
    ("plan", "repository-workflow", "plan"),
    ("review", "project-cleanup", "review"),
    ("report", "microversion-release", "report"),
)


class CompositionError(ValueError):
    pass


def require(ok, code):
    if not ok:
        raise CompositionError(code)


def fields(value, expected):
    require(type(value) is dict and set(value) == expected, "SCHEMA_INVALID")


def valid(value, pattern, limit):
    return type(value) is str and len(value) <= limit and pattern.fullmatch(value) is not None


def catalog_index(catalog):
    fields(catalog, {"schema_version", "repository", "skills"})
    require(type(catalog["schema_version"]) is int and catalog["schema_version"] == 1
            and catalog["repository"] == "TalonSQU/TESSERA", "CATALOG_INVALID")
    rows = catalog["skills"]
    require(type(rows) is list and 0 < len(rows) <= 256, "CATALOG_INVALID")
    result = {}
    for row in rows:
        fields(row, {"id", "path", "version", "ref"})
        name, version = row["id"], row["version"]
        require(valid(name, ID, 64) and valid(version, VERSION, 32), "CATALOG_INVALID")
        require(name not in result and row["path"] == "skills/" + name
                and row["ref"] == "refs/tags/" + name + "/v" + version, "CATALOG_INVALID")
        result[name] = row
    return result


def make_plan(data):
    fields(data, {"schema_version", "profile", "catalog", "pins", "steps", "host_capabilities"})
    require(type(data["schema_version"]) is int and data["schema_version"] == 1
            and data["profile"] == "release-manager-readonly", "PROFILE_INVALID")
    catalog = catalog_index(data["catalog"])
    expected = {skill for _, skill, _ in STEPS}
    fields(data["pins"], expected)
    allowed = {capability for _, _, capability in STEPS}
    host = data["host_capabilities"]
    require(type(host) is list and len(host) <= len(allowed)
            and all(type(item) is str and item in allowed for item in host), "CAPABILITY_INVALID")
    require(len(set(host)) == len(host), "CAPABILITY_INVALID")
    rows = data["steps"]
    require(type(rows) is list and len(rows) == len(STEPS), "STEPS_INVALID")
    plan = []
    previous = []
    for row, (step, skill, capability) in zip(rows, STEPS):
        fields(row, {"id", "skill", "version", "depends_on", "capabilities"})
        require(row["id"] == step and row["skill"] == skill
                and row["depends_on"] == previous, "STEP_ORDER_INVALID")
        require(row["capabilities"] == [capability] and capability in host, "CAPABILITY_DENIED")
        require(skill in catalog and row["version"] == catalog[skill]["version"], "PIN_MISMATCH")
        pin = data["pins"][skill]
        fields(pin, {"ref", "commit"})
        require(pin["ref"] == catalog[skill]["ref"] and valid(pin["commit"], SHA, 40)
                and pin["commit"] != "0" * 40, "PIN_MISMATCH")
        plan.append({"id": step, "skill": skill, "version": row["version"],
                     "ref": pin["ref"], "commit": pin["commit"],
                     "depends_on": previous, "capabilities": [capability]})
        previous = [step]
    return {"status": "PLAN_PREPARED", "profile": data["profile"], "steps": plan,
            "source_authenticity": "NOT_VERIFIED", "host_capabilities_verified": False,
            "execution": "NOT_RUN", "authorization_granted": False}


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
        result = make_plan(json.loads(raw.decode("utf-8"), object_pairs_hook=unique))
        code = 0
    except CompositionError as exc:
        result, code = {"status": "BLOCKED", "reason": str(exc), "authorization_granted": False}, 2
    except (ValueError, UnicodeError, RecursionError, OSError):
        result, code = {"status": "BLOCKED", "reason": "INPUT_INVALID", "authorization_granted": False}, 2
    print(json.dumps(result, sort_keys=True))
    return code


if __name__ == "__main__":
    sys.exit(main())
