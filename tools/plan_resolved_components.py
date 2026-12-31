#!/usr/bin/env python3
"""Bind a supplied catalog resolution to an offline component plan."""
from __future__ import annotations

import hashlib
import json
import sys

from plan_component_dependencies import resolve
from plan_release_manager import (CompositionError, MAX_BYTES, SHA, VERSION, catalog_index,
                                  fields, require, unique, valid)


def bind(data):
    fields(data, {"schema_version", "catalog", "resolution", "contracts", "roots", "host_capabilities"})
    require(type(data["schema_version"]) is int and data["schema_version"] == 1, "SCHEMA_INVALID")
    catalog = catalog_index(data["catalog"])
    observed = data["resolution"]
    fields(observed, {"status", "repository", "catalog_ref", "catalog_tag_object", "catalog_commit",
                      "skills", "operation", "selection", "catalog_skill_count", "selected_count",
                      "unselected_count", "install_authorized", "local_state", "publication",
                      "snapshot_atomic", "api_calls"})
    require(observed["status"] == "RESOLVED" and observed["repository"] == data["catalog"]["repository"]
            and observed["operation"] in ("install", "update")
            and observed["selection"] in ("ALL", "EXPLICIT")
            and observed["install_authorized"] is False and observed["local_state"] == "NOT_VERIFIED"
            and observed["publication"] == "NOT_VERIFIED" and observed["snapshot_atomic"] is False,
            "RESOLUTION_INVALID")
    ref = observed["catalog_ref"]
    require(type(ref) is str and ref.startswith("refs/tags/v")
            and valid(ref[len("refs/tags/v"):], VERSION, 32), "CATALOG_REF_INVALID")

    def oid(value):
        return valid(value, SHA, 40) and value != "0" * 40

    require(oid(observed["catalog_tag_object"]) and oid(observed["catalog_commit"]), "RESOLUTION_PIN")
    rows = observed["skills"]
    require(type(rows) is list and 0 < len(rows) <= len(catalog), "RESOLUTION_SKILLS")
    for key in ("catalog_skill_count", "selected_count", "unselected_count", "api_calls"):
        require(type(observed[key]) is int and observed[key] >= 0, "RESOLUTION_COUNTS")
    require(observed["catalog_skill_count"] == len(catalog)
            and observed["selected_count"] == len(rows)
            and observed["unselected_count"] == len(catalog) - len(rows)
            and (observed["selection"] != "ALL" or len(rows) == len(catalog)), "RESOLUTION_COUNTS")
    pins, trees = {}, {}
    for row in rows:
        fields(row, {"id", "path", "version", "ref", "tag_object", "commit", "tree"})
        name = row["id"]
        require(type(name) is str and name in catalog and name not in pins, "RESOLUTION_SKILLS")
        require(all(row[key] == catalog[name][key] for key in ("path", "version", "ref"))
                and all(oid(row[key]) for key in ("tag_object", "commit", "tree")),
                "RESOLUTION_PIN")
        pins[name] = {"ref": row["ref"], "commit": row["commit"]}
        trees[name] = {"tag_object": row["tag_object"], "tree": row["tree"]}
    require(type(data["contracts"]) is dict and set(data["contracts"]) == set(pins),
            "RESOLUTION_CONTRACTS")
    plan = resolve({"schema_version": 1, "catalog": data["catalog"], "pins": pins,
                    "contracts": data["contracts"], "roots": data["roots"],
                    "host_capabilities": data["host_capabilities"]})
    raw = json.dumps(observed, sort_keys=True, ensure_ascii=True, separators=(",", ":"),
                     allow_nan=False).encode("ascii")
    return {**plan, "resolution_sha256": hashlib.sha256(raw).hexdigest(),
            "catalog_commit": observed["catalog_commit"], "catalog_ref": ref,
            "supplied_trees": trees, "resolution_authenticity": "NOT_VERIFIED"}


def main():
    try:
        raw = sys.stdin.buffer.read(MAX_BYTES + 1)
        require(0 < len(raw) <= MAX_BYTES, "INPUT_LIMIT")
        result = bind(json.loads(raw.decode("utf-8"), object_pairs_hook=unique))
        code = 0
    except CompositionError as exc:
        result, code = {"status": "BLOCKED", "reason": str(exc), "authorization_granted": False}, 2
    except (ValueError, UnicodeError, RecursionError, OSError, TypeError):
        result, code = {"status": "BLOCKED", "reason": "INPUT_INVALID", "authorization_granted": False}, 2
    print(json.dumps(result, sort_keys=True))
    return code


if __name__ == "__main__":
    sys.exit(main())
