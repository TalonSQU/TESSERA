#!/usr/bin/env python3
"""Compare supplied backup manifests, without reading payloads or authorizing cleanup."""
from __future__ import annotations

import hashlib
import json
import re
import sys

from cleanup_plan import PlanError, path_parts

MAX_INPUT = 4 * 1024 * 1024
MAX_FILES = 4096
MAX_PREFIXES = 65536
MAX_PREFIX_BYTES = 8 * 1024 * 1024
SHA = re.compile(r"[0-9a-f]{64}\Z")
OID = re.compile(r"(?:[0-9a-f]{40}|[0-9a-f]{64})\Z")


def require(ok, reason):
    if not ok:
        raise PlanError(reason)


def digest(value):
    data = json.dumps(value, sort_keys=True, ensure_ascii=True,
                      separators=(",", ":")).encode("ascii")
    return hashlib.sha256(data).hexdigest()


def identity(value, pattern, nullable=False):
    if nullable and value is None:
        return
    require(type(value) is str and pattern.fullmatch(value)
            and set(value) != {"0"}, "IDENTITY_INVALID")


def records(rows, expected):
    require(type(rows) is list and len(rows) <= MAX_FILES
            and (not expected or bool(rows)), "FILE_LIST_INVALID")
    files = {}
    prefixes = {}
    prefix_bytes = 0
    for row in rows:
        require(type(row) is dict and set(row) == {"path", "size", "sha256"},
                "FILE_RECORD_INVALID")
        name, size, sha = row["path"], row["size"], row["sha256"]
        require(type(name) is str and len(name) <= 1024, "PATH_INVALID")
        try:
            raw = name.encode("utf-8")
        except UnicodeError as exc:
            raise PlanError("PATH_INVALID") from exc
        original, key = path_parts(raw)
        require(type(size) is int and 0 <= size <= 2**63 - 1
                and type(sha) is str and SHA.fullmatch(sha), "FILE_RECORD_INVALID")
        require(key not in files, "FILE_ALIAS")
        files[key] = (name, size, sha)
        components = key.split("/")
        for i in range(1, len(components) + 1):
            normalized = "/".join(components[:i])
            spelling = "/".join(original[:i])
            if normalized in prefixes:
                require(prefixes[normalized] == spelling, "PATH_ALIAS")
            else:
                prefix_bytes += len(normalized.encode("utf-8")) + len(spelling.encode("utf-8"))
                require(len(prefixes) < MAX_PREFIXES and prefix_bytes <= MAX_PREFIX_BYTES,
                        "PREFIX_LIMIT")
                prefixes[normalized] = spelling
    for key in files:
        components = key.split("/")
        require(not any("/".join(components[:i]) in files
                        for i in range(1, len(components))), "FILE_PARENT_CONFLICT")
    return files


def manifest(value, expected):
    require(type(value) is dict and set(value) == {
        "runtime_id", "recovery_commit", "runtime", "recovery"
    }, "MANIFEST_INVALID")
    identity(value["runtime_id"], SHA, nullable=not expected)
    legacy = value["recovery"] is None
    require(not legacy or (not expected and value["recovery_commit"] is None),
            "RECOVERY_INVALID")
    if not legacy:
        identity(value["recovery_commit"], OID)
    return (records(value["runtime"], expected),
            None if legacy else records(value["recovery"], expected))


def difference(expected, observed):
    shared = expected.keys() & observed.keys()
    return {"missing": len(expected.keys() - observed.keys()),
            "extra": len(observed.keys() - expected.keys()),
            "changed": sum(expected[key] != observed[key] for key in shared),
            "matching": sum(expected[key] == observed[key] for key in shared)}


def matches(delta):
    return not any(delta[k] for k in ("missing", "extra", "changed"))


def id_status(expected, observed):
    return "UNKNOWN" if observed is None else ("MATCH" if expected == observed else "DIFFERENT")


def report(status, **extra):
    return {"status": status, "deletion_authorized": False,
            "provenance": "NOT_VERIFIED", "live_completeness": "NOT_VERIFIED",
            "recovery_exercise": "NOT_VERIFIED", **extra}


def check(value):
    require(type(value) is dict and set(value) == {
        "schema_version", "expected_sha256", "observed_complete", "expected", "observed"
    } and type(value["schema_version"]) is int and value["schema_version"] == 1,
            "SCHEMA_INVALID")
    require(value["observed_complete"] is True, "OBSERVATION_INCOMPLETE")
    identity(value["expected_sha256"], SHA)
    expected, observed = value["expected"], value["observed"]
    er, ec = manifest(expected, True)
    require(digest(expected) == value["expected_sha256"], "EXPECTED_PIN_MISMATCH")
    ar, ac = manifest(observed, False)
    runtime = difference(er, ar)
    runtime_id = id_status(expected["runtime_id"], observed["runtime_id"])
    recovery_id = id_status(expected["recovery_commit"], observed["recovery_commit"])
    recovery = None if ac is None else difference(ec, ac)
    if ac is None and matches(runtime):
        status = "LEGACY_RUNTIME_ONLY"
    elif (matches(runtime) and recovery is not None and matches(recovery)
          and runtime_id == recovery_id == "MATCH"):
        status = "SUPPLIED_MANIFESTS_MATCH"
    else:
        status = "DIFFERENT"
    return report(status, runtime=runtime, recovery=recovery,
                  runtime_identity=runtime_id, recovery_identity=recovery_id)


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "DUPLICATE_KEY")
        result[key] = value
    return result


def main():
    try:
        raw = sys.stdin.buffer.read(MAX_INPUT + 1)
        require(len(raw) <= MAX_INPUT, "INPUT_LIMIT")
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=unique)
        result = check(value)
        code = 0 if result["status"] == "SUPPLIED_MANIFESTS_MATCH" else 1
    except PlanError as exc:
        result, code = report("BLOCKED", reason=str(exc)), 2
    except (UnicodeError, ValueError, RecursionError, OSError):
        result, code = report("BLOCKED", reason="INPUT_INVALID"), 2
    print(json.dumps(result, sort_keys=True))
    return code


if __name__ == "__main__":
    sys.exit(main())
