#!/usr/bin/env python3
"""Review a declared process plan without executing actions."""
import hashlib
import json
import sys

from conversion_snapshot import fields, identifier, invalid_constant, require, unique

LIMIT = 65536
MAX_STEPS = 32


def optional_id(value):
    if value is not None:
        identifier(value)


def ids(values):
    require(type(values) is list and len(values) <= MAX_STEPS, "ID_LIST")
    for value in values:
        identifier(value)
    require(len(set(values)) == len(values), "DUPLICATE_ID")
    return set(values)


def evaluate(data):
    fields(data, ("schema_version", "process", "trigger", "expected_steps", "steps", "grants"))
    require(type(data["schema_version"]) is int and data["schema_version"] == 1, "VERSION")
    identifier(data["process"])
    identifier(data["trigger"])
    expected = ids(data["expected_steps"])
    require(bool(expected), "EXPECTED_STEPS")
    require(type(data["steps"]) is list and len(data["steps"]) <= MAX_STEPS, "STEPS")
    require(type(data["grants"]) is list and len(data["grants"]) <= MAX_STEPS * 2, "GRANTS")
    grants, scopes = {}, {}
    for grant in data["grants"]:
        fields(grant, ("id", "process", "owner", "step", "resource", "action", "status"))
        for key in ("id", "process", "owner", "step", "resource"):
            identifier(grant[key])
        require(grant["id"] not in grants and grant["action"] in ("READ", "WRITE")
                and grant["status"] in ("APPROVED", "UNKNOWN", "DENIED"), "GRANT")
        grants[grant["id"]] = grant
        scope = tuple(grant[key] for key in ("process", "owner", "step", "resource", "action"))
        scopes.setdefault(scope, set()).add(grant["status"])
    steps, outputs = {}, set()
    for step in data["steps"]:
        fields(step, ("id", "owner", "depends_on", "input_from", "output", "action", "resource", "grant_ref",
                      "retry_limit", "on_failure", "on_uncertain", "idempotency_key", "readback"))
        for key in ("id", "owner", "output", "resource"):
            identifier(step[key])
        require(step["id"] not in steps and step["output"] not in outputs, "DUPLICATE_STEP_OR_OUTPUT")
        ids(step["depends_on"])
        ids(step["input_from"])
        optional_id(step["grant_ref"])
        optional_id(step["idempotency_key"])
        require(step["action"] in ("READ", "WRITE") and type(step["retry_limit"]) is int
                and 0 <= step["retry_limit"] <= 3 and step["on_failure"] in ("STOP", "RETRY", "CONTINUE")
                and step["on_uncertain"] in ("STOP", "RETRY", "RECONCILE"), "STEP_POLICY")
        readback = step["readback"]
        if readback is not None:
            fields(readback, ("resource", "procedure", "grant_ref"))
            identifier(readback["resource"])
            identifier(readback["procedure"])
            optional_id(readback["grant_ref"])
        steps[step["id"]] = step
        outputs.add(step["output"])
    findings = []

    def block(code, step=None):
        findings.append({"code": code, "step": step})

    def authorized(ref, step, resource, action):
        grant = grants.get(ref)
        scope = (data["process"], steps[step]["owner"], step, resource, action)
        statuses = scopes.get(scope, set())
        if "APPROVED" in statuses and statuses != {"APPROVED"}:
            block("GRANT_CONFLICT", step)
        return (grant is not None and tuple(grant[key] for key in
                ("process", "owner", "step", "resource", "action")) == scope
                and grant["status"] == "APPROVED" and statuses == {"APPROVED"})

    for name in sorted(expected - set(steps)):
        block("MISSING_STEP", name)
    for name in sorted(set(steps) - expected):
        block("UNEXPECTED_STEP", name)
    write_keys = set()
    for name, step in sorted(steps.items()):
        dependencies = set(step["depends_on"])
        if name in dependencies or not dependencies <= set(steps):
            block("DEPENDENCY_INVALID", name)
        if not set(step["input_from"]) <= dependencies:
            block("INPUT_NOT_DEPENDENCY", name)
        if not authorized(step["grant_ref"], name, step["resource"], step["action"]):
            block("ACTION_GRANT_MISSING_OR_MISMATCHED", name)
        if step["action"] == "WRITE":
            if step["retry_limit"] != 0 or step["on_failure"] != "STOP" or step["on_uncertain"] != "RECONCILE":
                block("WRITE_RETRY_OR_UNCERTAINTY_UNSAFE", name)
            if step["idempotency_key"] is None:
                block("WRITE_IDEMPOTENCY_REQUIRED", name)
            elif step["idempotency_key"] in write_keys:
                block("WRITE_IDEMPOTENCY_KEY_REUSED", name)
            else:
                write_keys.add(step["idempotency_key"])
            readback = step["readback"]
            if (readback is None or readback["resource"] != step["resource"]
                    or not authorized(readback["grant_ref"], name, step["resource"], "READ")):
                block("WRITE_READBACK_NOT_SCOPED", name)
        elif (step["on_uncertain"] != "STOP" or step["readback"] is not None
              or step["on_failure"] == "CONTINUE"
              or (step["on_failure"] == "RETRY") != (step["retry_limit"] > 0)):
            block("READ_POLICY_UNSAFE", name)
    remaining = set(steps)
    while remaining:
        ready = {name for name in remaining if not (set(steps[name]["depends_on"]) & remaining)}
        if not ready:
            block("DEPENDENCY_CYCLE")
            break
        remaining -= ready
    canonical = json.dumps(data, sort_keys=True, ensure_ascii=True, separators=(",", ":"), allow_nan=False)
    return {"status": "BLOCKED" if findings else "PLAN_REVIEWABLE", "findings": findings,
            "input_sha256": hashlib.sha256(canonical.encode()).hexdigest(), "execution_authorized": False,
            "permissions": "NOT_VERIFIED", "execution": "NOT_RUN", "evidence": "NOT_VERIFIED"}


def main():
    if len(sys.argv) != 1:
        print(json.dumps({"status": "INVALID"}))
        return 2
    try:
        raw = sys.stdin.buffer.read(LIMIT + 1)
        require(len(raw) <= LIMIT, "INPUT_SIZE")
        result = evaluate(json.loads(raw.decode("utf-8"), object_pairs_hook=unique,
                                     parse_constant=invalid_constant))
    except (ValueError, UnicodeError, TypeError, RecursionError):
        result, status = {"status": "INVALID"}, 2
    else:
        status = 1 if result["status"] == "BLOCKED" else 0
    print(json.dumps(result, sort_keys=True, allow_nan=False))
    return status


if __name__ == "__main__":
    sys.exit(main())
