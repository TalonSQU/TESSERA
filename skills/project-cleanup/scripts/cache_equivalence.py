"""Compare supplied cache manifests without following links or deleting files."""
from __future__ import annotations

import json
import sys

from cleanup_plan import path_parts
from recovery_manifest import SHA, digest, identity, require, unique

MAX_INPUT = 4 * 1024 * 1024
MAX_ENTRIES = 4096
MAX_PREFIXES = 65536
MAX_PREFIX_BYTES = 8 * 1024 * 1024


def manifest(rows, allow_empty=False):
    require(type(rows) is list and (allow_empty or bool(rows)) and len(rows) <= MAX_ENTRIES, "ENTRY_LIMIT")
    entries, prefixes, prefix_bytes = {}, {}, 0
    for row in rows:
        require(type(row) is dict and "type" in row and "path" in row, "ENTRY_INVALID")
        kind = row["type"]
        fields = {"type", "path"} | ({"size", "sha256"} if kind == "file" else
                                   {"target"} if kind in ("symlink", "junction") else set())
        require(kind in ("file", "directory", "symlink", "junction") and set(row) == fields, "ENTRY_INVALID")
        require(type(row["path"]) is str, "PATH_INVALID")
        original, key = path_parts(row["path"].encode("utf-8"))
        require(key not in entries, "PATH_ALIAS")
        if kind == "file":
            require(type(row["size"]) is int and 0 <= row["size"] <= 2**63 - 1
                    and type(row["sha256"]) is str and SHA.fullmatch(row["sha256"]), "FILE_INVALID")
        elif kind in ("symlink", "junction"):
            require(type(row["target"]) is str, "LINK_INVALID")
            path_parts(row["target"].encode("utf-8"))
        components = key.split("/")
        for i in range(1, len(components) + 1):
            normalized, spelling = "/".join(components[:i]), "/".join(original[:i])
            if normalized in prefixes:
                require(prefixes[normalized] == spelling, "PATH_ALIAS")
            else:
                prefix_bytes += len(normalized.encode()) + len(spelling.encode())
                require(len(prefixes) < MAX_PREFIXES and prefix_bytes <= MAX_PREFIX_BYTES, "PREFIX_LIMIT")
                prefixes[normalized] = spelling
        entries[key] = row
    for key in entries:
        parts = key.split("/")
        require(all(entries.get("/".join(parts[:i]), {}).get("type", "directory") == "directory"
                    for i in range(1, len(parts))), "ENTRY_PARENT_CONFLICT")
    return entries


def compare(value):
    require(type(value) is dict and set(value) == {"schema_version", "canonical", "canonical_sha256",
            "observed", "observed_complete", "observed_source_id", "recovery_verified"}
            and type(value["schema_version"]) is int and value["schema_version"] == 1, "SCHEMA_INVALID")
    canonical = value["canonical"]
    require(type(canonical) is dict and set(canonical) == {"source_id", "entries"}, "CANONICAL_INVALID")
    identity(canonical["source_id"], SHA)
    identity(value["canonical_sha256"], SHA)
    require(digest(canonical) == value["canonical_sha256"], "CANONICAL_PIN")
    identity(value["observed_source_id"], SHA, nullable=True)
    require(all(v is None or type(v) is bool for v in
                (value["observed_complete"], value["recovery_verified"])), "EVIDENCE_INVALID")
    expected, observed = manifest(canonical["entries"]), manifest(value["observed"], allow_empty=True)
    shared = expected.keys() & observed.keys()
    delta = {"missing": len(expected.keys() - observed.keys()), "extra": len(observed.keys() - expected.keys()),
             "changed": sum(expected[k] != observed[k] for k in shared)}
    same_source = canonical["source_id"] == value["observed_source_id"]
    if value["observed_complete"] is not True or value["observed_source_id"] is None:
        status = "UNKNOWN"
    elif any(delta.values()) or not same_source:
        status = "DIFFERENT"
    elif value["recovery_verified"] is not True:
        status = "RECOVERY_UNVERIFIED"
    else:
        status = "SUPPLIED_EQUIVALENT"
    return {"status": status, "difference": delta, "source_matches": same_source,
            "provenance": "NOT_VERIFIED", "live_completeness": "NOT_VERIFIED",
            "deletion_authorized": False}


def main():
    try:
        raw = sys.stdin.buffer.read(MAX_INPUT + 1)
        require(len(raw) <= MAX_INPUT, "INPUT_LIMIT")
        result = compare(json.loads(raw.decode("utf-8"), object_pairs_hook=unique))
        code = 0 if result["status"] == "SUPPLIED_EQUIVALENT" else 1
    except (ValueError, UnicodeError, RecursionError, TypeError):
        result, code = {"status": "BLOCKED", "deletion_authorized": False}, 2
    print(json.dumps(result, sort_keys=True))
    return code


if __name__ == "__main__":
    sys.exit(main())
