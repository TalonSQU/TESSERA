#!/usr/bin/env python3
"""Check supplied GitHub commit/tree metadata without accessing a repository."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys

from coverage_ledger import LedgerError, MAX_BYTES, MAX_FILES, count, fields, path_valid, require, unique

OID = re.compile(r"[0-9a-f]{40}\Z")
MODES = {"100644": "blob", "100755": "blob", "120000": "blob",
         "040000": "tree", "160000": "commit"}


def oid(value):
    return type(value) is str and OID.fullmatch(value) is not None and value != "0" * 40


def verify_tree_objects(indexed, root_sha):
    """Rebuild Git tree objects from child metadata and compare their object IDs."""
    children = {"": []}
    for path, row in indexed.items():
        parent, _, name = path.rpartition("/")
        children.setdefault(parent, []).append((name, row))
        if row["type"] == "tree":
            children.setdefault(path, [])
    for parent, rows in children.items():
        try:
            def sort_key(pair):
                name, row = pair
                return name.encode("utf-8") + (b"/" if row["type"] == "tree" else b"")

            body = bytearray()
            for name, row in sorted(rows, key=sort_key):
                mode = "40000" if row["mode"] == "040000" else row["mode"]
                body.extend((mode + " " + name).encode("utf-8") + b"\0")
                body.extend(bytes.fromhex(row["sha"]))
        except UnicodeError:
            raise LedgerError("ENTRY_ENCODING_INVALID") from None
        header = ("tree " + str(len(body))).encode("ascii") + b"\0"
        actual = hashlib.sha1(header + bytes(body), usedforsecurity=False).hexdigest()
        expected = indexed[parent]["sha"] if parent else root_sha
        require(actual == expected, "TREE_OBJECT_MISMATCH")


def inspect(data, include_paths=False):
    fields(data, {"schema_version", "commit_sha", "commit", "tree"})
    require(type(data["schema_version"]) is int and data["schema_version"] == 1, "SCHEMA_INVALID")
    commit, tree = data["commit"], data["tree"]
    require(type(commit) is dict and type(commit.get("tree")) is dict
            and oid(data["commit_sha"]) and commit.get("sha") == data["commit_sha"]
            and oid(commit["tree"].get("sha")), "COMMIT_INVALID")
    require(type(tree) is dict and tree.get("sha") == commit["tree"]["sha"], "TREE_MISMATCH")
    require(tree.get("truncated") is False, "TREE_INCOMPLETE")
    rows = tree.get("tree")
    require(type(rows) is list and len(rows) <= MAX_FILES, "TREE_LIMIT")
    indexed = {}
    for row in rows:
        require(type(row) is dict, "ENTRY_INVALID")
        path, mode, kind, sha = (row.get(k) for k in ("path", "mode", "type", "sha"))
        require(path_valid(path) and path not in indexed and type(mode) is str
                and mode in MODES and MODES[mode] == kind and oid(sha), "ENTRY_INVALID")
        size = row.get("size")
        require(count(size) if kind == "blob" else size is None, "ENTRY_SIZE_INVALID")
        indexed[path] = {"path": path, "mode": mode, "type": kind, "sha": sha, "size": size}
    for path in indexed:
        parent = path.rpartition("/")[0]
        require(not parent or (parent in indexed and indexed[parent]["type"] == "tree"), "PARENT_MISSING")
    verify_tree_objects(indexed, tree["sha"])
    normalized = [indexed[path] for path in sorted(indexed)]
    payload = {"commit_sha": data["commit_sha"], "tree_sha": tree["sha"], "entries": normalized}
    encoded = json.dumps(payload, sort_keys=True, ensure_ascii=True, separators=(",", ":")).encode("ascii")
    regular = [row for row in normalized if row["mode"] in ("100644", "100755")]
    result = {"schema_version": 1, "status": "TREE_METADATA_OBSERVED",
              "commit_sha": data["commit_sha"], "tree_sha": tree["sha"],
              "metadata_sha256": hashlib.sha256(encoded).hexdigest(),
              "regular_files": len(regular), "regular_file_bytes": sum(row["size"] for row in regular),
              "directories": sum(row["type"] == "tree" for row in normalized),
              "symlinks": sum(row["mode"] == "120000" for row in normalized),
              "gitlinks": sum(row["mode"] == "160000" for row in normalized),
              "tree_objects": "HASH_MATCHED", "blob_sizes": "NOT_VERIFIED", "source_authenticity": "NOT_VERIFIED", "content_integrity": "NOT_VERIFIED"}
    if include_paths:
        result["entries"] = normalized
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--include-paths", action="store_true", help="include supplied paths in output")
    args = parser.parse_args()
    try:
        raw = sys.stdin.buffer.read(MAX_BYTES + 1)
        require(len(raw) <= MAX_BYTES, "INPUT_LIMIT")
        result = inspect(json.loads(raw.decode("utf-8"), object_pairs_hook=unique), args.include_paths)
        code = 0
    except LedgerError as exc:
        result, code = {"status": "BLOCKED", "reason": str(exc)}, 2
    except (ValueError, UnicodeError, RecursionError, OSError):
        result, code = {"status": "BLOCKED", "reason": "INPUT_INVALID"}, 2
    print(json.dumps(result, sort_keys=True))
    return code


if __name__ == "__main__":
    sys.exit(main())
