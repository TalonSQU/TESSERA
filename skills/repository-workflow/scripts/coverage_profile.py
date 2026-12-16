#!/usr/bin/env python3
"""Compare supplied coverage records against an independently selected profile."""
from __future__ import annotations

import hashlib
import json
import re
import sys

MAX_BYTES = 256 * 1024
MAX_STAGES = 64
MAX_CASES = 256
MAX_TOTAL_CASES = 2048
ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,95}\Z")
VERSION = re.compile(r"(0|[1-9][0-9]{0,11})\.(0|[1-9][0-9]{0,11})\.(0|[1-9][0-9]{0,11})\Z")
COMMIT = re.compile(r"(?:[a-f0-9]{40}|[a-f0-9]{64})\Z")
DIGEST = re.compile(r"[a-f0-9]{64}\Z")
OUTCOMES = {"PASS", "FAIL", "SKIPPED", "NOT_RUN", "UNKNOWN", "BLOCKED"}
IDENTITY_KEYS = ("scope", "version", "commit", "run", "attempt")


class CoverageError(ValueError):
    pass


def require(condition, code):
    if not condition:
        raise CoverageError(code)


def fields(obj, keys):
    require(type(obj) is dict and set(obj) == set(keys), "COVERAGE_SCHEMA")


def token(value, pattern=ID):
    require(type(value) is str and pattern.fullmatch(value) is not None, "COVERAGE_TOKEN")
    return value


def sequence(value, limit, *, nonempty=True):
    require(type(value) is list and len(value) <= limit and
            (not nonempty or len(value) > 0), "COVERAGE_LIMIT")
    return value


def version(value):
    return tuple(map(int, token(value, VERSION).split(".")))


def unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "COVERAGE_DUPLICATE_KEY")
        result[key] = value
    return result


def outcome(value):
    require(type(value) is str and value in OUTCOMES, "COVERAGE_OUTCOME")
    return value


def identity(row):
    fields(row, IDENTITY_KEYS)
    token(row["scope"])
    version(row["version"])
    token(row["commit"], COMMIT)
    token(row["run"])
    require(type(row["attempt"]) is int and 1 <= row["attempt"] <= 1000000,
            "COVERAGE_ATTEMPT")
    return row


def profile_rows(rows, *, observed=False):
    stages = {}
    total = 0
    for row in sequence(rows, MAX_STAGES, nonempty=not observed):
        fields(row, ("id", "contract_sha256", "cases", "status") if observed
               else ("id", "contract_sha256", "cases"))
        key = token(row["id"])
        require(key not in stages, "COVERAGE_DUPLICATE_STAGE")
        token(row["contract_sha256"], DIGEST)
        cases = {}
        for case in sequence(row["cases"], MAX_CASES, nonempty=not observed):
            if observed:
                fields(case, ("id", "status", "evidence_sha256"))
                case_id = token(case["id"])
                status = outcome(case["status"])
                if status == "PASS":
                    token(case["evidence_sha256"], DIGEST)
                elif case["evidence_sha256"] is not None:
                    token(case["evidence_sha256"], DIGEST)
                cases_value = status
            else:
                case_id = token(case)
                cases_value = None
            require(case_id not in cases, "COVERAGE_DUPLICATE_CASE")
            cases[case_id] = cases_value
            total += 1
            require(total <= MAX_TOTAL_CASES, "COVERAGE_LIMIT")
        stages[key] = (row["contract_sha256"], cases,
                       outcome(row["status"]) if observed else None)
    return stages


def report(status, problems, **details):
    return {"schema_version": 1, "status": status, "problems": problems,
            "scope": "SUPPLIED_PROFILE_ONLY", "source_authority": "NOT_VERIFIED",
            "actual_execution": "NOT_VERIFIED", "semantic_equivalence": "NOT_VERIFIED",
            "release_readiness": "NOT_VERIFIED", "write_authorized": False, **details}


def evaluate(data):
    fields(data, ("schema_version", "baseline", "target", "observed"))
    require(type(data["schema_version"]) is int and data["schema_version"] == 1,
            "COVERAGE_VERSION")
    base, target, observed = data["baseline"], identity(data["target"]), data["observed"]
    fields(base, ("scope", "version", "commit", "stages"))
    token(base["scope"])
    token(base["commit"], COMMIT)
    before, after = version(base["version"]), version(target["version"])
    require(base["scope"] == target["scope"], "COVERAGE_SCOPE_MISMATCH")
    require(after > before and base["commit"] != target["commit"],
            "COVERAGE_TRANSITION_INVALID")
    fields(observed, (*IDENTITY_KEYS, "stages"))
    actual = identity({key: observed[key] for key in IDENTITY_KEYS})
    require(actual == target, "COVERAGE_TARGET_MISMATCH")
    expected = profile_rows(base["stages"])
    seen = profile_rows(observed["stages"], observed=True)
    problems = []
    missing_stages = sorted(set(expected) - set(seen))
    if missing_stages:
        problems.append("COVERAGE_STAGE_MISSING")
    results = []
    for key in sorted(expected):
        contract, cases, _ = expected[key]
        found = seen.get(key)
        missing = sorted(set(cases) - set(found[1])) if found else sorted(cases)
        failed = sorted(k for k in cases if found and k in found[1] and found[1][k] != "PASS")
        changed = found is not None and found[0] != contract
        if changed:
            problems.append("COVERAGE_CONTRACT_CHANGED")
        if missing:
            problems.append("COVERAGE_CASE_MISSING")
        if failed:
            problems.append("COVERAGE_CASE_NOT_PASS")
        results.append({"id": key, "required_cases": len(cases),
                        "missing_cases": missing, "nonpassing_cases": failed,
                        "contract_changed": changed,
                        "observed_status": found[2] if found else "MISSING"})
    # Even extra reported stages cannot silently fail or report success with zero cases.
    if any(status != "PASS" or not cases or any(v != "PASS" for v in cases.values())
           for _, cases, status in seen.values()):
        problems.append("COVERAGE_OBSERVED_STAGE_NOT_PASS")
    raw = json.dumps(base, sort_keys=True, ensure_ascii=True,
                     separators=(",", ":"), allow_nan=False).encode("ascii")
    return report("BLOCKED" if problems else "COVERAGE_RECORDS_MATCH",
                  sorted(set(problems)), baseline_sha256=hashlib.sha256(raw).hexdigest(),
                  baseline_version=base["version"], candidate_version=target["version"],
                  required_stages=len(expected), observed_stages=len(seen),
                  missing_stages=missing_stages,
                  required_cases=sum(len(x[1]) for x in expected.values()),
                  stages=results)


def main():
    try:
        raw = sys.stdin.buffer.read(MAX_BYTES + 1)
        require(0 < len(raw) <= MAX_BYTES, "COVERAGE_LIMIT")
        result = evaluate(json.loads(raw, object_pairs_hook=unique_pairs))
    except (CoverageError, OSError, UnicodeError, ValueError, RecursionError) as exc:
        result = report("BLOCKED", [str(exc) if isinstance(exc, CoverageError)
                                    else "COVERAGE_INPUT_INVALID"])
        print(json.dumps(result, sort_keys=True))
        return 2
    print(json.dumps(result, sort_keys=True))
    return 0 if result["status"] == "COVERAGE_RECORDS_MATCH" else 1


if __name__ == "__main__":
    sys.exit(main())
