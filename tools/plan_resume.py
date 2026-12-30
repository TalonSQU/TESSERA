#!/usr/bin/env python3
"""Compare a supplied continuity checkpoint with a fresh advisory task snapshot."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "repository-workflow" / "scripts"))
from task_snapshot import build, digest, positive, sha
from plan_tasks import MAX_BYTES, PlanError, require, unique_pairs

HEX = re.compile(r"[0-9a-f]{64}\Z")
FIELDS = {"schema_version", "goal_sha256", "policy_sha256", "repository_id", "head",
          "snapshot_sha256", "observation_sha256"}


def checkpoint(data):
    require(type(data) is dict and set(data) == {"goal", "policy", "observations", "checkpoint"},
            "CONTINUITY_SCHEMA")
    goal, policy, saved = data["goal"], data["policy"], data["checkpoint"]
    require(type(goal) is str and 0 < len(goal) <= 8192 and bool(goal.strip()),
            "CONTINUITY_GOAL")
    require(type(policy) is dict and set(policy) == {"max_active", "research_stream"},
            "CONTINUITY_POLICY")
    current = build(data["observations"], policy["max_active"], policy["research_stream"])
    subject = {"schema_version": 1, "goal_sha256": hashlib.sha256(goal.encode("utf-8")).hexdigest(),
               "policy_sha256": digest(policy), "repository_id": current["repository_id"],
               "head": current["head"], "snapshot_sha256": current["snapshot_sha256"],
               "observation_sha256": current["observation_sha256"]}
    if saved is not None:
        require(type(saved) is dict and set(saved) == FIELDS and
                type(saved["schema_version"]) is int and saved["schema_version"] == 1 and
                positive(saved["repository_id"]) and sha(saved["head"]) and
                all(type(saved[k]) is str and HEX.fullmatch(saved[k]) for k in
                    ("goal_sha256", "policy_sha256", "snapshot_sha256", "observation_sha256")),
                "CONTINUITY_CHECKPOINT_INVALID")
        changed = sorted(k for k in FIELDS if saved[k] != subject[k])
        if changed:
            return {"status": "RECONCILE", "changed": changed, "next_action": None,
                    "execution_authorized": False, "checkpoint_authenticity": "NOT_VERIFIED"}
    return {"status": "CHECKPOINT_PREPARED" if saved is None else "CHECKPOINT_MATCHES",
            "checkpoint": subject, "next_action": current["cycle"]["next_action"],
            "execution_authorized": False, "checkpoint_authenticity": "NOT_VERIFIED",
            "reobserve_before_action": True}


def main():
    try:
        raw = sys.stdin.buffer.read(MAX_BYTES + 1)
        require(len(raw) <= MAX_BYTES, "CONTINUITY_SIZE")
        result = checkpoint(json.loads(raw.decode("utf-8"), object_pairs_hook=unique_pairs))
        code = 0 if result["status"] != "RECONCILE" else 3
    except (PlanError, ValueError, UnicodeError, TypeError, RecursionError, KeyError) as exc:
        result, code = {"status": "BLOCKED", "reason": str(exc) if isinstance(exc, PlanError)
                        else "CONTINUITY_INPUT_INVALID", "execution_authorized": False}, 2
    print(json.dumps(result, sort_keys=True))
    return code


if __name__ == "__main__":
    sys.exit(main())
