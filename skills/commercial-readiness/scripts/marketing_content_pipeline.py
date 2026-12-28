#!/usr/bin/env python3
"""Check declared marketing workflow evidence. Never publish or authorize."""
import argparse
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys

EXAMPLE_JSON = """{
  "schema_version": 1,
  "as_of": "2026-12-28T11:00:00Z",
  "expected": [
    {
      "id": "card",
      "claims": [
        "price"
      ]
    }
  ],
  "reviewers": [
    "reviewer"
  ],
  "approvers": [
    "owner"
  ],
  "publishers": [
    "publisher"
  ],
  "events": [
    {
      "item": "card",
      "stage": "PREPARE",
      "at": "2026-12-28T10:00:00Z",
      "actor": "writer",
      "content_sha256": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
    },
    {
      "item": "card",
      "stage": "VERIFY",
      "at": "2026-12-28T10:01:00Z",
      "actor": "reviewer",
      "content_sha256": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
      "evidence": [
        {
          "claim": "price",
          "source": "catalog",
          "source_sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
          "verdict": "VERIFIED"
        }
      ],
      "prepare_sha256": "0cb05df4f87c6b42dfc4e39731cb7cf1ef0e0e325e214ee42be74cedbcf85311"
    },
    {
      "item": "card",
      "stage": "APPROVE",
      "at": "2026-12-28T10:02:00Z",
      "actor": "owner",
      "content_sha256": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
      "decision": "APPROVED",
      "verification_sha256": "c84c6ea8b65e49ea3bd4e4744a5fc3fd373ab6ee63fb73065137c67b464906de"
    },
    {
      "item": "card",
      "stage": "PUBLISH",
      "at": "2026-12-28T10:03:00Z",
      "actor": "publisher",
      "content_sha256": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
      "approval_sha256": "374f9e624cddd833d8ab4beebe50c822e55327613640ad0a9850647ca36687a8"
    }
  ]
}
"""

LIMIT = 65536
ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}\Z")
HASH = re.compile(r"[a-f0-9]{64}\Z")
STAMP = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z\Z")
STAGES = ("PREPARE", "VERIFY", "APPROVE", "PUBLISH")
EXTRA = {"PREPARE": set(), "VERIFY": {"evidence", "prepare_sha256"},
         "APPROVE": {"decision", "verification_sha256"}, "PUBLISH": {"approval_sha256"}}


def fields(row, required):
    if not isinstance(row, dict) or set(row) != set(required):
        raise ValueError("invalid fields")


def identifier(value):
    if not isinstance(value, str) or not ID.fullmatch(value):
        raise ValueError("invalid identifier")
    return value


def digest(value):
    if not isinstance(value, str) or not HASH.fullmatch(value):
        raise ValueError("invalid digest")
    return value


def stamp(value):
    if not isinstance(value, str) or not STAMP.fullmatch(value):
        raise ValueError("invalid timestamp")
    return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ")


def canonical_digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def unique_ids(values):
    if not isinstance(values, list) or not 1 <= len(values) <= 100:
        raise ValueError("invalid identifiers")
    result = {identifier(value) for value in values}
    if len(result) != len(values):
        raise ValueError("duplicate identifier")
    return result


def evaluate(data):
    fields(data, "schema_version as_of expected reviewers approvers publishers events".split())
    if type(data["schema_version"]) is not int or data["schema_version"] != 1:
        raise ValueError("invalid version")
    end = stamp(data["as_of"])
    roles = {stage: unique_ids(data[key]) for stage, key in
             (("VERIFY", "reviewers"), ("APPROVE", "approvers"), ("PUBLISH", "publishers"))}
    if not isinstance(data["expected"], list) or not 1 <= len(data["expected"]) <= 100:
        raise ValueError("invalid expected items")
    expected = {}
    for row in data["expected"]:
        fields(row, ("id", "claims"))
        item = identifier(row["id"])
        if item in expected:
            raise ValueError("duplicate item")
        expected[item] = unique_ids(row["claims"])
    if not isinstance(data["events"], list) or len(data["events"]) > 400:
        raise ValueError("invalid events")
    events = {item: {} for item in expected}
    findings = []
    last = {}
    source_hashes = {}

    def finding(item, code, stage):
        findings.append({"item": item, "code": code, "stage": stage})

    for event in data["events"]:
        if not isinstance(event, dict) or event.get("stage") not in STAGES:
            raise ValueError("invalid stage")
        stage = event["stage"]
        fields(event, {"item", "stage", "at", "actor", "content_sha256"} | EXTRA[stage])
        item = identifier(event["item"])
        when = stamp(event["at"])
        identifier(event["actor"])
        digest(event["content_sha256"])
        if when > end:
            raise ValueError("future event")
        if stage == "VERIFY":
            if event["prepare_sha256"] is not None:
                digest(event["prepare_sha256"])
            evidence = event["evidence"]
            if not isinstance(evidence, list) or len(evidence) > 100:
                raise ValueError("invalid evidence")
            seen = set()
            for row in evidence:
                fields(row, ("claim", "source", "source_sha256", "verdict"))
                claim = identifier(row["claim"])
                if claim in seen:
                    raise ValueError("duplicate claim")
                seen.add(claim)
                if row["source"] is not None:
                    identifier(row["source"])
                if row["source_sha256"] is not None:
                    digest(row["source_sha256"])
                if row["source"] is not None and row["source_sha256"] is not None:
                    source_hashes.setdefault(row["source"], set()).add(row["source_sha256"])
                if row["verdict"] not in ("VERIFIED", "UNKNOWN", "CONFLICT"):
                    raise ValueError("invalid verdict")
        elif stage == "APPROVE":
            if event["decision"] not in ("APPROVED", "REJECTED", "UNKNOWN"):
                raise ValueError("invalid decision")
            if event["verification_sha256"] is not None:
                digest(event["verification_sha256"])
        elif stage == "PUBLISH" and event["approval_sha256"] is not None:
            digest(event["approval_sha256"])
        if item not in expected:
            finding(item, "UNEXPECTED_ITEM", stage)
            continue
        if stage in events[item]:
            raise ValueError("duplicate stage")
        if item in last and (STAGES.index(stage) <= last[item][0] or when <= last[item][1]):
            finding(item, "STAGE_ORDER", stage)
        last[item] = (STAGES.index(stage), when)
        events[item][stage] = event

    for item in sorted(expected):
        rows = events[item]
        prepared = rows.get("PREPARE")
        verified = rows.get("VERIFY")
        approved = rows.get("APPROVE")
        for stage in STAGES:
            event = rows.get(stage)
            if event is None:
                finding(item, "MISSING_STAGE", stage)
                continue
            if stage in roles and event["actor"] not in roles[stage]:
                finding(item, "ACTOR_NOT_LISTED", stage)
            if prepared is None or event["content_sha256"] != prepared["content_sha256"]:
                finding(item, "CONTENT_NOT_BOUND", stage)
            if stage == "VERIFY":
                if prepared is None or event["prepare_sha256"] != canonical_digest(prepared):
                    finding(item, "PREPARE_NOT_BOUND", stage)
                evidence = event["evidence"]
                claims = {r["claim"] for r in evidence}
                if claims != expected[item]:
                    finding(item, "CLAIM_COVERAGE", stage)
                if any(len(source_hashes.get(r["source"], ())) > 1 for r in evidence):
                    finding(item, "SOURCE_CONFLICT", stage)
                if any(r["verdict"] != "VERIFIED" or not r["source"] or
                       not r["source_sha256"] for r in evidence):
                    finding(item, "EVIDENCE_UNCONFIRMED", stage)
            elif stage == "APPROVE":
                if event["decision"] != "APPROVED":
                    finding(item, "APPROVAL_MISSING", stage)
                if verified is None or event["verification_sha256"] != canonical_digest(verified):
                    finding(item, "VERIFICATION_NOT_BOUND", stage)
            elif stage == "PUBLISH":
                if approved is None or event["approval_sha256"] != canonical_digest(approved):
                    finding(item, "APPROVAL_NOT_BOUND", stage)
    return {"status": "INCOMPLETE_RECORDED" if findings else "COMPLETE_RECORDED",
            "items_expected": len(expected), "findings": findings,
            "source_authenticity": "NOT_VERIFIED", "publication_execution": "NOT_VERIFIED",
            "publication_authorized": False}


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def open_file(path):
    if os.name != "nt":
        return os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)

    # Open the final component itself, including reparse points, then reject them.
    import ctypes
    from ctypes import wintypes
    import msvcrt

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    create = kernel.CreateFileW
    create.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,
                       wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    create.restype = wintypes.HANDLE
    close = kernel.CloseHandle
    close.argtypes = [wintypes.HANDLE]
    handle = create(str(path), 0x80000000, 1, None, 3, 0x00200000, None)
    if handle == wintypes.HANDLE(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        class AttributeTagInfo(ctypes.Structure):
            _fields_ = [("attributes", wintypes.DWORD), ("tag", wintypes.DWORD)]

        info = AttributeTagInfo()
        query = kernel.GetFileInformationByHandleEx
        query.argtypes = [wintypes.HANDLE, ctypes.c_int, wintypes.LPVOID, wintypes.DWORD]
        query.restype = wintypes.BOOL
        kernel.GetFileType.argtypes = [wintypes.HANDLE]
        kernel.GetFileType.restype = wintypes.DWORD
        if not query(handle, 9, ctypes.byref(info), ctypes.sizeof(info)):
            raise ctypes.WinError(ctypes.get_last_error())
        if info.attributes & 0x400 or kernel.GetFileType(handle) != 1:
            raise ValueError("invalid file")
        return msvcrt.open_osfhandle(handle, os.O_RDONLY | os.O_BINARY)
    except BaseException:
        close(handle)
        raise


def file_identity(info):
    if not stat.S_ISREG(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400 or not info.st_ino:
        raise ValueError("invalid file")
    # Windows path and handle stat may expose different ctime semantics.
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns,
            None if os.name == "nt" else info.st_ctime_ns)


def read_input(path):
    before = file_identity(path.lstat())
    with os.fdopen(open_file(path), "rb") as stream:
        if file_identity(os.fstat(stream.fileno())) != before:
            raise ValueError("file changed")
        raw = stream.read(LIMIT + 1)
        if file_identity(os.fstat(stream.fileno())) != before:
            raise ValueError("file changed")
    if file_identity(path.lstat()) != before or len(raw) > LIMIT:
        raise ValueError("file changed or input limit")
    return raw


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--input", type=Path)
    mode.add_argument("--example", action="store_true", help="Write the synthetic example as UTF-8 JSON")
    args = parser.parse_args()
    if args.example:
        sys.stdout.buffer.write(EXAMPLE_JSON.encode("utf-8"))
        return 0
    try:
        raw = read_input(args.input)
        result = evaluate(json.loads(raw.decode("utf-8"), object_pairs_hook=unique))
        result["input_sha256"] = hashlib.sha256(raw).hexdigest()
        print(json.dumps(result, sort_keys=True))
        return 0 if result["status"] == "COMPLETE_RECORDED" else 1
    except (OSError, ValueError, TypeError, RecursionError):
        print("BLOCKED: INVALID_INPUT", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
