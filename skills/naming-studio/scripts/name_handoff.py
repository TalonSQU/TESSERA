#!/usr/bin/env python3
"""Check a supplied naming handoff without changing identifiers."""
from __future__ import annotations

import hashlib
import json
import re
import sys

from screen_names import InputError, MAX_BYTES, require, fields, visible, unique, slug_valid

LANG = re.compile(r"[a-z]{2,3}(?:-[A-Za-z0-9]{2,8})*\Z")
PLATFORM = re.compile(r"[a-z][a-z0-9-]{0,31}\Z")


def fingerprint(target, identity):
    data = {"target_ref": target, "identity": identity}
    raw = json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def handoff(document):
    fields(document, {"schema_version", "target_ref", "identity", "decision"})
    require(type(document["schema_version"]) is int and document["schema_version"] == 1, "HANDOFF_VERSION")
    target = visible(document["target_ref"], 256)
    identity = document["identity"]
    fields(identity, {"display_name", "identifiers", "language_forms", "parent_ref", "evidence_refs"})
    visible(identity["display_name"], 128)
    identifiers = identity["identifiers"]
    require(type(identifiers) is dict and 0 < len(identifiers) <= 16, "HANDOFF_IDENTIFIERS")
    for platform, value in identifiers.items():
        require(type(platform) is str and PLATFORM.fullmatch(platform), "HANDOFF_PLATFORM")
        visible(value, 256)
        if platform == "agent-skill":
            require(slug_valid(value), "HANDOFF_SKILL_ID")
    forms = identity["language_forms"]
    require(type(forms) is dict and 0 < len(forms) <= 16, "HANDOFF_FORMS")
    for language, value in forms.items():
        require(type(language) is str and LANG.fullmatch(language), "HANDOFF_LANGUAGE")
        visible(value, 128)
    if identity["parent_ref"] is not None:
        visible(identity["parent_ref"], 256)
    refs = identity["evidence_refs"]
    require(type(refs) is list and len(refs) <= 32, "HANDOFF_EVIDENCE")
    for ref in refs:
        visible(ref, 256)
    require(len(set(refs)) == len(refs), "HANDOFF_EVIDENCE")
    digest = fingerprint(target, identity)
    decision = document["decision"]
    fields(decision, {"status", "identity_sha256", "approval_ref"})
    require(decision["status"] in ("WORKING_NAME", "APPROVAL_REPORTED"), "HANDOFF_DECISION")
    if decision["status"] == "WORKING_NAME":
        require(decision["identity_sha256"] is None and decision["approval_ref"] is None, "HANDOFF_DECISION")
    else:
        visible(decision["approval_ref"], 256)
        require(decision["identity_sha256"] == digest, "HANDOFF_APPROVAL_MISMATCH")
        require(bool(refs), "HANDOFF_EVIDENCE")
    return {"status": "HANDOFF_RECONCILED", "decision": decision["status"],
            "identity_sha256": digest, "platform_count": len(identifiers),
            "language_count": len(forms), "evidence_count": len(refs),
            "approval_authenticity": "NOT_VERIFIED", "external_availability": "NOT_VERIFIED",
            "authorization_granted": False}


def main():
    try:
        raw = sys.stdin.buffer.read(MAX_BYTES + 1)
        require(len(raw) <= MAX_BYTES, "HANDOFF_LIMIT")
        result = handoff(json.loads(raw.decode("utf-8"), object_pairs_hook=unique))
        code = 0
    except InputError as exc:
        result, code = {"status": "BLOCKED", "reason": str(exc), "authorization_granted": False}, 2
    except (ValueError, UnicodeError, TypeError, RecursionError, OSError):
        result, code = {"status": "BLOCKED", "reason": "HANDOFF_INPUT_INVALID",
                        "authorization_granted": False}, 2
    print(json.dumps(result, sort_keys=True))
    return code


if __name__ == "__main__":
    sys.exit(main())
