#!/usr/bin/env python3
"""Evaluate recorded checkout scenarios for one exact application snapshot."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys

COMMON = ("server_recalculates", "order_review", "invalid_input", "duplicate_submit")
PAYMENT = ("payment_verified", "payment_replay", "payment_amount_currency")
LIMIT = 65536
REVISION = re.compile(r"(?:[0-9a-f]{40}|[0-9a-f]{64})\Z")


def evaluate(data):
    if not isinstance(data, dict) or set(data) != {"schema_version", "snapshot", "mode", "observations"}:
        raise ValueError("invalid contract")
    if type(data["schema_version"]) is not int or data["schema_version"] != 1:
        raise ValueError("invalid version")
    snapshot, mode = data["snapshot"], data["mode"]
    if not isinstance(snapshot, str) or not REVISION.fullmatch(snapshot):
        raise ValueError("invalid snapshot")
    if mode not in ("manual_order", "online_payment"):
        raise ValueError("invalid mode")
    required = COMMON + (PAYMENT if mode == "online_payment" else ())
    observations = data["observations"]
    if not isinstance(observations, dict) or set(observations) - set(required):
        raise ValueError("invalid observations")
    results = {}
    for case in required:
        row = observations.get(case)
        if row is None:
            results[case] = "NOT_VERIFIED"
            continue
        if not isinstance(row, dict) or set(row) != {"snapshot", "result", "evidence"}:
            raise ValueError("invalid observation")
        if (not isinstance(row["snapshot"], str) or not REVISION.fullmatch(row["snapshot"])
                or row["result"] not in ("PASS", "FAIL", "UNKNOWN")
                or not isinstance(row["evidence"], str) or len(row["evidence"]) > 500):
            raise ValueError("invalid observation")
        if row["snapshot"] != snapshot:
            results[case] = "STALE"
        elif not row["evidence"].strip() or row["result"] == "UNKNOWN":
            results[case] = "NOT_VERIFIED"
        else:
            results[case] = row["result"] + "_RECORDED"
    states = set(results.values())
    status = ("FAIL_RECORDED" if "FAIL_RECORDED" in states else
              "NOT_VERIFIED" if states - {"PASS_RECORDED"} else "PASS_RECORDED")
    return {"status": status, "snapshot": snapshot, "mode": mode, "cases": results,
            "execution": "NOT_RUN", "evidence_authenticity": "NOT_VERIFIED",
            "release_authorized": False}


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate key")
        result[key] = value
    return result


def read_input(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError("invalid file")
    flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_NOFOLLOW", 0)
    with os.fdopen(os.open(path, flags), "rb") as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_size > LIMIT:
            raise ValueError("invalid file")
        raw = stream.read(LIMIT + 1)
    if len(raw) > LIMIT:
        raise ValueError("input limit")
    return raw


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    args = parser.parse_args()
    try:
        raw = read_input(args.input)
        result = evaluate(json.loads(raw.decode("utf-8"), object_pairs_hook=unique))
        result["input_sha256"] = hashlib.sha256(raw).hexdigest()
        print(json.dumps(result, sort_keys=True))
        return {"PASS_RECORDED": 0, "FAIL_RECORDED": 1, "NOT_VERIFIED": 2}[result["status"]]
    except (OSError, ValueError, TypeError, RecursionError):
        print("BLOCKED: INVALID_INPUT", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
