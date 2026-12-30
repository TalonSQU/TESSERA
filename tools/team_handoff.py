#!/usr/bin/env python3
"""Check a supplied collaboration brief and receipt against a team snapshot."""
from __future__ import annotations

import json
import sys
import unicodedata

from plan_team_work import fingerprint, plan_team_work, path_scope, identifiers, require
from plan_release_manager import unique

MAX_BYTES = 262144


def text(value):
    return (type(value) is str and 0 < len(value) <= 256 and value.strip() == value
            and not any(unicodedata.category(c).startswith("C") for c in value))


def fields(value, expected):
    require(type(value) is dict and set(value) == set(expected), "HANDOFF_SCHEMA")


def covers(parent, child):
    return parent == "." or parent == child or child.startswith(parent + "/")


def review(snapshot, brief, receipt=None):
    plan_team_work(snapshot)
    fields(brief, ("schema_version", "snapshot_sha256", "task_id", "sender", "recipient",
                   "read_scope", "write_scope", "outputs", "checks", "deadline", "budget"))
    require(type(brief["schema_version"]) is int and brief["schema_version"] == 1
            and brief["snapshot_sha256"] == fingerprint(snapshot), "HANDOFF_SNAPSHOT")
    task_id, sender, recipient = (identifiers([brief[k]])[0] for k in ("task_id", "sender", "recipient"))
    tasks = {r["id"]: r for r in snapshot["plan"]["tasks"]}
    require(task_id in tasks and sender == snapshot["actor"] and sender != recipient
            and snapshot["assignments"][task_id] == recipient, "HANDOFF_ASSIGNMENT")
    task = tasks[task_id]
    require(task["status"] in {"READY", "IN_PROGRESS", "WAIT_CI", "WAIT_OWNER", "BLOCKED", "CI_FAILED"},
            "HANDOFF_STATE")
    allowed = {"read_scope": snapshot["live_read_scope"][task_id], "write_scope": task["write_scope"]}
    for key, parents in allowed.items():
        values = brief[key]
        require(type(values) is list and len(values) <= 32, "HANDOFF_SCOPE")
        normalized = [path_scope(p) for p in values]
        require(len(set(normalized)) == len(normalized)
                and all(any(covers(path_scope(p), child) for p in parents) for child in normalized),
                "HANDOFF_SCOPE")
    require(bool(brief["read_scope"] or brief["write_scope"]), "HANDOFF_SCOPE")
    for key in ("outputs", "checks"):
        values = brief[key]
        require(type(values) is list and 0 < len(values) <= 16 and all(text(v) for v in values),
                "HANDOFF_DETAILS")
    require(all(brief[k] is None or text(brief[k]) for k in ("deadline", "budget")), "HANDOFF_DETAILS")
    digest = fingerprint(brief)
    state = "NO_RECEIPT"
    if receipt is not None:
        fields(receipt, ("actor", "brief_sha256", "state", "evidence_ref"))
        require(receipt["actor"] == recipient and receipt["brief_sha256"] == digest
                and receipt["state"] in ("ACKNOWLEDGED", "DECLINED") and text(receipt["evidence_ref"]),
                "HANDOFF_RECEIPT")
        state = receipt["state"] + "_RECORDED"
    return {"brief_sha256": digest, "receipt": state, "communication": "NOT_PERFORMED",
            "identity_verified": False, "assignment_changed": False, "execution_authorized": False}


def main():
    try:
        raw = sys.stdin.buffer.read(MAX_BYTES + 1)
        require(len(raw) <= MAX_BYTES, "HANDOFF_LIMIT")
        data = json.loads(raw.decode("utf-8"), object_pairs_hook=unique)
        fields(data, ("snapshot", "brief", "receipt"))
        result = review(data["snapshot"], data["brief"], data["receipt"])
        code = 0
    except (ValueError, TypeError, KeyError, UnicodeError, RecursionError, OSError):
        result, code = {"status": "BLOCKED", "reason": "HANDOFF_INPUT_INVALID",
                        "execution_authorized": False}, 2
    print(json.dumps(result, sort_keys=True))
    return code


if __name__ == "__main__":
    sys.exit(main())
