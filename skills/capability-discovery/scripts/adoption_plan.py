#!/usr/bin/env python3
"""Prepare an empty Evidence Core register for a scoped adoption review."""
from __future__ import annotations

from datetime import datetime
import hashlib
import json
import re
import sys

MAX_BYTES = 65536
SHA = re.compile(r"[0-9a-f]{64}\Z")
UTC = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z\Z")
DIGESTS = ("baseline_sha256", "candidate_sha256", "context_sha256")
COMMON = ("capability_gap", "authorized_scope", "source_pin", "license_review",
          "dependency_review", "security_review", "compatibility", "isolation",
          "recovery_plan")
INTEGRATION = ("comparative_benefit", "integration_tests", "rollback_test")


class PlanError(ValueError):
    pass


def require(ok, code):
    if not ok:
        raise PlanError(code)


def canonical(value):
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":"),
                      allow_nan=False).encode("ascii")


def make_plan(data):
    require(type(data) is dict and set(data) == {"schema_version", "stage", "as_of", *DIGESTS},
            "SCHEMA_INVALID")
    require(type(data["schema_version"]) is int and data["schema_version"] == 1, "SCHEMA_INVALID")
    stage = data["stage"]
    require(stage in ("EXPERIMENT", "INTEGRATION"), "STAGE_INVALID")
    for key in DIGESTS:
        value = data[key]
        require(type(value) is str and SHA.fullmatch(value) and value != "0" * 64, "DIGEST_INVALID")
    stamp = data["as_of"]
    require(type(stamp) is str and UTC.fullmatch(stamp), "TIME_INVALID")
    try:
        datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    except ValueError:
        raise PlanError("TIME_INVALID") from None
    required = COMMON + (INTEGRATION if stage == "INTEGRATION" else ())
    subject = {"schema_version": 1, "stage": stage, **{key: data[key] for key in DIGESTS},
               "required_criteria": list(required)}
    fingerprint = hashlib.sha256(canonical(subject)).hexdigest()
    register = {"schema_version": 1,
                "snapshot": {"id": "adoption-" + fingerprint, "fingerprint": fingerprint, "as_of": stamp},
                "evidence": [],
                "criteria": [{"id": key, "scope": key, "evidence_ids": []} for key in required]}
    return {"status": "PLAN_PREPARED", "subject": subject, "register": register,
            "evidence_authenticity": "NOT_VERIFIED", "scope_and_pins": "NOT_VERIFIED",
            "acceptance": "NOT_VERIFIED", "execution": "NOT_RUN", "authorization_granted": False}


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
    except PlanError as exc:
        result, code = {"status": "BLOCKED", "reason": str(exc), "authorization_granted": False}, 2
    except (ValueError, UnicodeError, RecursionError, OSError):
        result, code = {"status": "BLOCKED", "reason": "INPUT_INVALID", "authorization_granted": False}, 2
    print(json.dumps(result, sort_keys=True))
    return code


if __name__ == "__main__":
    sys.exit(main())
