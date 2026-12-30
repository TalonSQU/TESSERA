#!/usr/bin/env python3
"""Reconcile declared per-file review against a supplied metadata inventory."""
from __future__ import annotations

from collections import Counter
import hashlib
import json
import re
import sys

MAX_BYTES = 16 * 1024 * 1024
MAX_FILES = 50_000
SHA = re.compile(r"[0-9a-f]{64}\Z")
PAYLOAD = ("files", "directories", "gaps", "excluded_names", "max_entries", "max_depth")
KINDS = ("CONTENT_REVIEW", "BINARY_REVIEW", "METADATA_ONLY", "EXCLUDED", "NOT_VERIFIED")
REASONS = {
    "CONTENT_REVIEW": {None}, "BINARY_REVIEW": {None},
    "METADATA_ONLY": {"METADATA_SCOPE", "SIZE_LIMIT", "TOOL_UNAVAILABLE"},
    "EXCLUDED": {"PRIVATE", "OUT_OF_SCOPE", "POLICY"},
    "NOT_VERIFIED": {"NOT_REVIEWED", "TOOL_UNAVAILABLE", "CHANGED", "SIZE_LIMIT"},
}


class LedgerError(ValueError):
    pass


def require(ok, code):
    if not ok:
        raise LedgerError(code)


def fields(value, expected):
    require(type(value) is dict and set(value) == expected, "SCHEMA_INVALID")


def digest(value):
    return type(value) is str and SHA.fullmatch(value) is not None and value != "0" * 64


def path_valid(value):
    return (type(value) is str and 0 < len(value) <= 4096 and "\\" not in value and ":" not in value
            and all(part not in ("", ".", "..") for part in value.split("/"))
            and all(ord(c) >= 32 and ord(c) != 127 for c in value))


def count(value):
    return type(value) is int and value >= 0


def metadata_digest(payload):
    return hashlib.sha256(json.dumps(payload, ensure_ascii=True, sort_keys=True,
                                     separators=(",", ":")).encode("ascii")).hexdigest()


def inventory_payload(inv):
    payload = {key: inv[key] for key in PAYLOAD}
    # Inventory adds this flag only when nested Git exclusion is enabled.
    if "exclude_nested_git" in inv:
        require(inv["exclude_nested_git"] is True, "INVENTORY_INVALID")
        payload["exclude_nested_git"] = True
    return payload


def reconcile(data):
    fields(data, {"schema_version", "inventory", "inventory_sha256", "reviews"})
    require(type(data["schema_version"]) is int and data["schema_version"] == 1, "SCHEMA_INVALID")
    inv = data["inventory"]
    require(type(inv) is dict and type(inv.get("schema_version")) is int
            and inv["schema_version"] == 1 and inv.get("scope") == "METADATA_ONLY"
            and inv.get("content_integrity") == "NOT_VERIFIED", "INVENTORY_INVALID")
    require(all(key in inv for key in PAYLOAD), "INVENTORY_INVALID")
    witness = data["inventory_sha256"]
    require(digest(witness) and witness == inv.get("metadata_sha256")
            and witness == metadata_digest(inventory_payload(inv)), "SNAPSHOT_MISMATCH")
    files, gaps = inv["files"], inv["gaps"]
    require(type(files) is list and len(files) <= MAX_FILES and type(gaps) is list
            and len(gaps) <= MAX_FILES, "INVENTORY_LIMIT")
    indexed = {}
    for row in files:
        fields(row, {"path", "kind", "bytes", "mtime_ns"})
        path = row["path"]
        require(path_valid(path) and row["kind"] == "file" and count(row["bytes"])
                and type(row["mtime_ns"]) is int and path not in indexed, "FILE_INVALID")
        indexed[path] = row["bytes"]
    excluded = 0
    for gap in gaps:
        fields(gap, {"path", "reason"})
        require((gap["path"] == "." or path_valid(gap["path"]))
                and type(gap["reason"]) is str and bool(gap["reason"]), "GAP_INVALID")
        excluded += int(gap["reason"] in ("DEFAULT_EXCLUSION", "NESTED_GIT_EXCLUSION"))
    unresolved = len(gaps) - excluded
    expected = {"regular_files": len(indexed), "regular_file_bytes": sum(indexed.values()),
                "excluded_subtrees": excluded, "unresolved_gaps": unresolved}
    require(all(count(inv.get(k)) and inv[k] == v for k, v in expected.items())
            and count(inv.get("pending_directories")), "INVENTORY_COUNTER_MISMATCH")
    complete = unresolved == 0 and inv["pending_directories"] == 0
    require(inv.get("status") == ("SCOPED_COMPLETE" if complete else "PARTIAL"), "INVENTORY_STATUS_MISMATCH")
    reviews = data["reviews"]
    require(type(reviews) is list and len(reviews) <= len(indexed), "REVIEW_LIMIT")
    declared = {}
    for row in reviews:
        fields(row, {"path", "kind", "reason", "content_sha256", "evidence_sha256"})
        path, kind, reason = row["path"], row["kind"], row["reason"]
        require(path_valid(path) and path in indexed and path not in declared, "REVIEW_PATH_INVALID")
        require(type(kind) is str and kind in KINDS and (reason is None or type(reason) is str)
                and reason in REASONS[kind], "REVIEW_KIND_INVALID")
        content, evidence = row["content_sha256"], row["evidence_sha256"]
        if kind in ("CONTENT_REVIEW", "BINARY_REVIEW"):
            require(digest(content) and digest(evidence), "REVIEW_DIGEST_REQUIRED")
        else:
            require(content is None and evidence is None, "REVIEW_DIGEST_UNEXPECTED")
        declared[path] = kind
    missing = indexed.keys() - declared.keys()
    totals = Counter(declared.values())
    totals["NOT_VERIFIED"] += len(missing)
    return {"schema_version": 1, "status": "LEDGER_RECONCILED" if not missing else "MISSING_DECLARATIONS",
            "inventory_sha256": witness, "observed_files": len(indexed),
            "scoped_denominator": len(indexed) if complete else None,
            "excluded_subtrees": excluded, "unresolved_gaps": unresolved,
            "pending_directories": inv["pending_directories"],
            "missing_declarations": len(missing),
            "missing_ordinals": [i for i, path in enumerate(indexed, 1) if path in missing],
            "reviews_sha256": metadata_digest(reviews),
            "counts": {kind: totals[kind] for kind in KINDS},
            "declared_reviewed_files": totals["CONTENT_REVIEW"] + totals["BINARY_REVIEW"],
            "source_authenticity": "NOT_VERIFIED", "content_integrity": "NOT_VERIFIED",
            "review_execution": "NOT_VERIFIED", "audit_status": "NOT_VERIFIED"}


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
        result = reconcile(json.loads(raw.decode("utf-8"), object_pairs_hook=unique))
        code = 1 if result["missing_declarations"] or result["scoped_denominator"] is None else 0
    except LedgerError as exc:
        result, code = {"status": "BLOCKED", "reason": str(exc)}, 2
    except (ValueError, UnicodeError, RecursionError, OSError):
        result, code = {"status": "BLOCKED", "reason": "INPUT_INVALID"}, 2
    print(json.dumps(result, sort_keys=True))
    return code


if __name__ == "__main__":
    sys.exit(main())
