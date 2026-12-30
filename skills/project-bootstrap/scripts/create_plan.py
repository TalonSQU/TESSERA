#!/usr/bin/env python3
"""Check a bounded supplied create-only plan; no project I/O or authority."""
from __future__ import annotations

import argparse
import base64
import binascii
import hashlib
import json
import re
import sys

MAX_BYTES = 256 * 1024
MAX_EXISTING = 4096
MAX_CREATE = 256
MAX_ARTIFACT_BYTES = 64 * 1024
PART = re.compile(r"[A-Za-z0-9._-]{1,128}\Z")
DEVICES = {"con", "prn", "aux", "nul"} | {
    f"{prefix}{n}" for prefix in ("com", "lpt") for n in range(1, 10)
}


class PlanError(ValueError):
    pass


def require(condition, reason):
    if not condition:
        raise PlanError(reason)


def parts(value, existing=False):
    require(type(value) is str and 0 < len(value) <= 512, "PATH_INVALID")
    result = value.split("/")
    require(len(result) <= 64, "PATH_INVALID")
    for item in result:
        require(PART.fullmatch(item) and item not in {".", ".."}
                and not item.endswith(".")
                and item.split(".")[0].lower() not in DEVICES, "PATH_INVALID")
    if any(item.lower() == ".git" for item in result):
        require(existing and result == [".git"], "GIT_METADATA")
    return tuple(result)


def ancestors(path):
    return (path[:length] for length in range(1, len(path)))


def normalized(path):
    return tuple(item.lower() for item in path)


def check(document):
    keys = {"schema_version", "mode", "snapshot_complete", "existing", "create"}
    require(type(document) is dict and set(document) in (keys, keys | {"artifacts"}),
            "SCHEMA_INVALID")
    require(type(document["schema_version"]) is int
            and document["schema_version"] == 1, "SCHEMA_INVALID")
    require(document["mode"] in ("NEW", "EXTENSION"), "MODE_INVALID")
    require(document["snapshot_complete"] is True, "SNAPSHOT_INCOMPLETE")
    existing = document["existing"]
    create = document["create"]
    require(type(existing) is list and len(existing) <= MAX_EXISTING
            and type(create) is list and 0 < len(create) <= MAX_CREATE, "LIMIT_OR_TYPE")
    require(document["mode"] != "NEW" or not existing, "NEW_ROOT_NOT_EMPTY")

    observed = {}
    for entry in existing:
        require(type(entry) is dict and set(entry) == {"path", "kind"}, "ENTRY_INVALID")
        path = parts(entry["path"], existing=True)
        kind = entry["kind"]
        require(kind in ("file", "dir", "other"), "ENTRY_INVALID")
        require(path != (".git",) or kind == "other", "GIT_METADATA")
        key = normalized(path)
        require(key not in observed, "OBSERVED_ALIAS")
        observed[key] = (path, kind)

    for path, _ in observed.values():
        for parent in ancestors(path):
            require(observed.get(normalized(parent)) == (parent, "dir"),
                    "OBSERVED_PARENT_INVALID")

    desired = {}
    planned_parents = {}
    for raw in create:
        path = parts(raw)
        key = normalized(path)
        require(key not in desired, "TARGET_ALIAS")
        require(key not in observed, "TARGET_EXISTS")
        require(key not in planned_parents, "TARGET_PARENT_CONFLICT")
        for parent in ancestors(path):
            parent_key = normalized(parent)
            require(parent_key not in desired, "TARGET_PARENT_CONFLICT")
            previous = planned_parents.setdefault(parent_key, parent)
            require(previous == parent, "TARGET_ALIAS")
            if parent_key in observed:
                require(observed[parent_key] == (parent, "dir"), "TARGET_PARENT_CONFLICT")
        desired[key] = path

    snapshot = {"schema_version": 1, "mode": document["mode"], "snapshot_complete": True,
                "existing": sorted(existing, key=lambda row: row["path"])}
    plan = {"snapshot": snapshot, "create": create}
    extra = {}
    if "artifacts" in document:
        artifacts = document["artifacts"]
        require(type(artifacts) is dict and set(artifacts) == set(create), "ARTIFACT_SET")
        manifest = []
        total = 0
        for path in create:
            encoded = artifacts[path]
            require(type(encoded) is str and len(encoded) <= 4 * ((MAX_ARTIFACT_BYTES + 2) // 3),
                    "ARTIFACT_INVALID")
            try:
                raw = base64.b64decode(encoded, validate=True)
            except (ValueError, binascii.Error):
                raise PlanError("ARTIFACT_INVALID") from None
            require(len(raw) <= MAX_ARTIFACT_BYTES and base64.b64encode(raw).decode("ascii") == encoded,
                    "ARTIFACT_INVALID")
            total += len(raw)
            manifest.append({"path": path, "size": len(raw), "sha256": hashlib.sha256(raw).hexdigest()})
        plan["artifacts"] = manifest
        extra = {"artifact_manifest_sha256": digest(manifest), "artifact_bytes": total,
                 "artifact_content": "SUPPLIED_BYTES_ONLY"}
    return report("NO_COLLISION_IN_SUPPLIED_SNAPSHOT", planned_files=len(desired),
                  snapshot_sha256=digest(snapshot), plan_sha256=digest(plan), **extra)


def digest(value):
    raw = json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":"),
                     allow_nan=False).encode("ascii")
    return hashlib.sha256(raw).hexdigest()


def report(status, **extra):
    return {"status": status, "authorization_granted": False,
            "live_state": "NOT_VERIFIED", "execution": "NOT_RUN", **extra}


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "DUPLICATE_KEY")
        result[key] = value
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expect-plan-sha256", help="Require a previously observed plan fingerprint")
    args = parser.parse_args()
    try:
        if args.expect_plan_sha256 is not None:
            require(bool(re.fullmatch(r"[0-9a-f]{64}", args.expect_plan_sha256)), "FINGERPRINT_INVALID")
        raw = sys.stdin.buffer.read(MAX_BYTES + 1)
        require(len(raw) <= MAX_BYTES, "INPUT_LIMIT")
        document = json.loads(raw.decode("utf-8"), object_pairs_hook=unique)
        result = check(document)
        if args.expect_plan_sha256 is not None:
            require(result["plan_sha256"] == args.expect_plan_sha256, "PLAN_CHANGED")
        code = 0
    except PlanError as exc:
        result, code = report("BLOCKED", reason=str(exc)), 2
    except (UnicodeError, ValueError, RecursionError, OSError):
        result, code = report("BLOCKED", reason="INPUT_INVALID"), 2
    print(json.dumps(result, sort_keys=True))
    return code


if __name__ == "__main__":
    sys.exit(main())
