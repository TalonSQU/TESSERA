#!/usr/bin/env python3
"""Verify supplied bytes against declared Project Audit coverage digests."""
from __future__ import annotations

import base64
import binascii
import hashlib
import json
import sys

from coverage_ledger import (LedgerError, MAX_BYTES, MAX_FILES, digest, fields,
                             path_valid, reconcile, require, unique)

MAX_FILE_BYTES = 1024 * 1024
MAX_CONTENT_BYTES = 8 * 1024 * 1024


def decode_bytes(encoded):
    require(type(encoded) is str and len(encoded) <= 4 * ((MAX_FILE_BYTES + 2) // 3),
            "CONTENT_LIMIT")
    try:
        raw = base64.b64decode(encoded, validate=True)
    except (ValueError, binascii.Error):
        raise LedgerError("CONTENT_ENCODING_INVALID") from None
    require(len(raw) <= MAX_FILE_BYTES, "CONTENT_LIMIT")
    require(base64.b64encode(raw).decode("ascii") == encoded, "CONTENT_ENCODING_INVALID")
    return raw


def verify(data):
    with_evidence = type(data) is dict and "review_evidence" in data
    fields(data, {"ledger", "contents", "review_evidence"} if with_evidence else {"ledger", "contents"})
    ledger = data["ledger"]
    result = reconcile(ledger)
    contents = data["contents"]
    require(type(contents) is list and len(contents) <= MAX_FILES, "CONTENT_LIMIT")
    expected = {r["path"]: r["content_sha256"] for r in ledger["reviews"]
                if r["kind"] in ("CONTENT_REVIEW", "BINARY_REVIEW")}
    sizes = {r["path"]: r["bytes"] for r in ledger["inventory"]["files"]}
    seen = set()
    total = 0
    for row in contents:
        fields(row, {"path", "base64"})
        path, encoded = row["path"], row["base64"]
        require(path_valid(path) and path in expected and path not in seen, "CONTENT_PATH_INVALID")
        raw = decode_bytes(encoded)
        total += len(raw)
        require(len(raw) <= MAX_FILE_BYTES and total <= MAX_CONTENT_BYTES, "CONTENT_LIMIT")
        require(len(raw) == sizes[path] and digest(expected[path])
                and hashlib.sha256(raw).hexdigest() == expected[path], "CONTENT_MISMATCH")
        seen.add(path)
    missing = len(expected) - len(seen)
    output = {"schema_version": 1, "status": ("INCOMPLETE_LEDGER" if result["missing_declarations"] or result["scoped_denominator"] is None
                       else "NO_DECLARED_REVIEWS" if not expected
                       else "MISSING_BYTES" if missing else "BYTES_MATCH"),
            "inventory_sha256": result["inventory_sha256"], "declared_reviewed_files": len(expected),
            "matched_files": len(seen), "missing_bytes_files": missing, "matched_bytes": total,
            "source_authenticity": "NOT_VERIFIED", "review_execution": "NOT_VERIFIED",
            "audit_status": "NOT_VERIFIED"}
    if not with_evidence:
        return output
    evidence = data["review_evidence"]
    require(type(evidence) is list and len(evidence) <= MAX_FILES, "EVIDENCE_LIMIT")
    expected_evidence = {r["path"]: r["evidence_sha256"] for r in ledger["reviews"]
                         if r["kind"] in ("CONTENT_REVIEW", "BINARY_REVIEW")}
    matched, evidence_bytes = set(), 0
    for row in evidence:
        fields(row, {"path", "base64"})
        path = row["path"]
        require(path_valid(path) and path in expected_evidence and path not in matched, "EVIDENCE_PATH_INVALID")
        raw = decode_bytes(row["base64"])
        evidence_bytes += len(raw)
        require(total + evidence_bytes <= MAX_CONTENT_BYTES, "EVIDENCE_LIMIT")
        require(hashlib.sha256(raw).hexdigest() == expected_evidence[path], "EVIDENCE_MISMATCH")
        matched.add(path)
    missing_evidence = len(expected_evidence) - len(matched)
    status = output["status"]
    if status == "BYTES_MATCH":
        status = "MISSING_EVIDENCE_BYTES" if missing_evidence else "BYTES_AND_EVIDENCE_MATCH"
    return {**output, "status": status, "matched_evidence_files": len(matched),
            "missing_evidence_files": missing_evidence, "matched_evidence_bytes": evidence_bytes}


def main():
    try:
        raw = sys.stdin.buffer.read(MAX_BYTES + 1)
        require(len(raw) <= MAX_BYTES, "INPUT_LIMIT")
        result = verify(json.loads(raw.decode("utf-8"), object_pairs_hook=unique))
        code = 0 if result["status"] in ("BYTES_MATCH", "BYTES_AND_EVIDENCE_MATCH") else 1
    except LedgerError as exc:
        result, code = {"status": "BLOCKED", "reason": str(exc)}, 2
    except (ValueError, UnicodeError, RecursionError, OSError):
        result, code = {"status": "BLOCKED", "reason": "INPUT_INVALID"}, 2
    print(json.dumps(result, sort_keys=True))
    return code


if __name__ == "__main__":
    sys.exit(main())
