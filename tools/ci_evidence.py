"""Read-only classification of declared same-attempt CI comparison evidence."""
from collections import Counter
import re

ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}\Z")
HEX = re.compile(r"[0-9a-f]{64}\Z")
SHA = re.compile(r"[0-9a-f]{40}\Z")
SCOPE = {"repository_id", "run_id", "attempt", "source_sha", "workflow_sha", "contract_sha"}
CATEGORIES = ("PRODUCT_FAILURE", "ARTIFACT_MISMATCH", "INFRASTRUCTURE_DRIFT", "INCOMPLETE_EVIDENCE")


def require(ok):
    if not ok:
        raise ValueError("CI_CONTRACT_INVALID")


def matches(pattern, value):
    return isinstance(value, str) and pattern.fullmatch(value) is not None


def ids(values, minimum=1):
    require(isinstance(values, list) and minimum <= len(values) <= 64
            and all(matches(ID, x) for x in values))
    require(len(set(values)) == len(values))
    return set(values)


def valid_scope(scope):
    return (isinstance(scope, dict) and set(scope) == SCOPE
            and all(type(scope[k]) is int and 0 < scope[k] < 2**53
                    for k in ("repository_id", "run_id", "attempt"))
            and all(matches(SHA, scope[k]) for k in ("source_sha", "workflow_sha"))
            and matches(HEX, scope["contract_sha"]))


def classify(contract, reports):
    """Compare only declared groups. Inputs are supplied records, not attested facts.

    product FAIL must mean an independently recorded failed product criterion,
    never merely a nonzero job exit. Only same-attempt contracts are supported.
    No Git, network, retry, execution or release authority is granted.
    """
    require(isinstance(contract, dict) and set(contract) == {
        "scope", "groups", "environment_fields", "artifact_ids", "max_attempts"})
    scope = contract["scope"]
    require(valid_scope(scope))
    cap = contract["max_attempts"]
    require(type(cap) is int and 1 <= cap <= 3)
    env_keys = ids(contract["environment_fields"])
    artifact_keys = ids(contract["artifact_ids"])
    groups = contract["groups"]
    require(isinstance(groups, dict) and 1 <= len(groups) <= 32
            and all(matches(ID, k) for k in groups))
    expected = set()
    for members in groups.values():
        names = ids(members, 2)
        require(not expected & names)
        expected.update(names)
    require(len(expected) <= 128)
    findings = set()
    if not isinstance(reports, list) or len(reports) > 256:
        reports = []
        findings.add("INCOMPLETE_EVIDENCE")
    counts = Counter(r["id"] for r in reports if isinstance(r, dict) and matches(ID, r.get("id")))
    if set(counts) != expected or any(n != 1 for n in counts.values()) or len(reports) != len(expected):
        findings.add("INCOMPLETE_EVIDENCE")
    valid = {}
    for row in reports:
        if (not isinstance(row, dict) or set(row) != {"id", "scope", "product", "environment", "artifacts"}
                or not matches(ID, row.get("id")) or row["id"] not in expected
                or counts[row["id"]] != 1 or not valid_scope(row["scope"]) or row["scope"] != scope):
            findings.add("INCOMPLETE_EVIDENCE")
            continue
        if row["product"] == "FAIL":
            findings.add("PRODUCT_FAILURE")
        elif row["product"] != "PASS":
            findings.add("INCOMPLETE_EVIDENCE")
        env, artifacts = row["environment"], row["artifacts"]
        if (not isinstance(env, dict) or set(env) != env_keys
                or not all(isinstance(v, str) and 1 <= len(v) <= 128 and v.isascii()
                           and all(33 <= ord(c) <= 126 for c in v) for v in env.values())
                or not isinstance(artifacts, dict) or set(artifacts) != artifact_keys
                or not all(matches(HEX, v) for v in artifacts.values())):
            findings.add("INCOMPLETE_EVIDENCE")
            continue
        valid[row["id"]] = row
    compared = 0
    for members in groups.values():
        if not all(name in valid for name in members):
            continue
        rows = [valid[name] for name in members]
        if any(r["environment"] != rows[0]["environment"] for r in rows[1:]):
            findings.add("INFRASTRUCTURE_DRIFT")
        if any(r["artifacts"] != rows[0]["artifacts"] for r in rows[1:]):
            findings.add("ARTIFACT_MISMATCH")
        compared += 1
    decision = "REVIEW_EVIDENCE"
    if findings == {"INFRASTRUCTURE_DRIFT"}:
        decision = "RECOMMEND_FULL_RERUN" if scope["attempt"] < cap else "RETRY_BUDGET_EXHAUSTED"
    elif not findings:
        decision = "DECLARED_COMPARISON_MATCH_RECORDED"
    return {"status": "BLOCKED" if findings else "MATCH_RECORDED",
            "classifications": [x for x in CATEGORIES if x in findings],
            "decision": decision, "expected_reports": len(expected),
            "comparable_groups": compared, "required_groups": len(groups),
            "attempt": scope["attempt"], "max_attempts": cap,
            "evidence_authenticity": "NOT_VERIFIED", "artifact_bytes_rehashed": False,
            "retry_authorized": False, "release_authorized": False,
            "automatic_retry": False, "execution_authorized": False}
