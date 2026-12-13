"""Advisory primary REST budget assessment of a previously ordered queue.

No network, credential discovery, reservations, dispatch, retry, or runner
admission. Scope labels and complete outstanding estimates must be provided
by an independent coordinator. Unknown scope never becomes an independent
budget. Treat all output as supplied-evidence arithmetic, not authority.
"""
from __future__ import annotations

import re

MAX_EPOCH = 2**53 - 1
MAX_ITEMS = 256
MAX_AGE = 300  # policy ceiling, not a GitHub guarantee
MAX_COUNT = 10**9
LABEL = re.compile(r"[a-z][a-z0-9-]{0,63}\Z")
REPO_ID = re.compile(r"[1-9][0-9]{0,19}\Z")
SCOPES = frozenset({"USER", "ACTIONS_REPOSITORY", "APP_INSTALLATION", "ANONYMOUS_ORIGIN"})
RESOURCES = frozenset({"core", "search", "code_search"})
USER_CLASSES = frozenset({"PAT", "OAUTH_USER", "APP_USER"})
CLASSES = {**{k: "USER" for k in USER_CLASSES}, "GITHUB_TOKEN": "ACTIONS_REPOSITORY",
           "APP_INSTALLATION_TOKEN": "APP_INSTALLATION", "ANONYMOUS": "ANONYMOUS_ORIGIN"}


def need(ok, code):
    if not ok:
        raise ValueError(code)


def integer(value, code, lo=0, hi=MAX_COUNT):
    need(type(value) is int and lo <= value <= hi, code)
    return value


def shape(row, keys, code):
    need(type(row) is dict and set(row) == set(keys), code)


def label(value):
    need(type(value) is str and LABEL.fullmatch(value), "QUOTA_LABEL")
    return value


def bucket(scope, identity, resource):
    need(type(scope) is str and scope in SCOPES, "QUOTA_SCOPE")
    need(type(resource) is str and resource in RESOURCES, "QUOTA_RESOURCE")
    if scope == "ACTIONS_REPOSITORY":
        need(type(identity) is str and REPO_ID.fullmatch(identity), "QUOTA_REPOSITORY")
    else:
        label(identity)  # opaque coordinator alias, never a token or address
    return scope, identity, resource


def list_of(rows):
    need(type(rows) is list and len(rows) <= MAX_ITEMS, "QUOTA_SIZE")
    return rows


def assess(*, now, max_age, observations, outstanding, queue, outstanding_complete,
           unresolved_rate_failure):
    """Assess declared estimated requests, in caller-provided queue order.

    All routes known to share a scope/resource must use the SAME opaque scope
    identity, even with different credential classes. The coordinator supplies
    one observation per budget; where several routes have different ceilings,
    use a separately established conservative lower bound and refresh. This
    module refuses duplicate observations, not guesses about identity overlap.
    No unobserved reset refill; no exact-counter dependency for execution.
    A caller must declare unresolved unknown-scope/secondary failures globally;
    per-bucket cooldown is only for a known primary scope. A fresh response
    after cooldown is required. No claim that all failures are observable.
    """
    integer(now, "QUOTA_NOW", 0, MAX_EPOCH)
    integer(max_age, "QUOTA_AGE", 1, MAX_AGE)
    need(type(outstanding_complete) is bool, "QUOTA_COMPLETENESS")
    need(type(unresolved_rate_failure) is bool, "QUOTA_FAILURE_STATE")
    budgets = {}
    for row in list_of(observations):
        shape(row, ("scope", "identity", "resource", "limit", "remaining", "reset",
                    "observed_at", "reserve", "evidence", "cooldown_until"), "QUOTA_OBSERVATION")
        key = bucket(row["scope"], row["identity"], row["resource"])
        need(key not in budgets, "QUOTA_DUPLICATE_OBSERVATION")
        cap = integer(row["limit"], "QUOTA_LIMIT", 1)
        remaining = integer(row["remaining"], "QUOTA_REMAINING", 0, cap)
        reserve = integer(row["reserve"], "QUOTA_RESERVE", 0, cap)
        seen = integer(row["observed_at"], "QUOTA_OBSERVED", 0, now)
        reset = integer(row["reset"], "QUOTA_RESET", seen+1, MAX_EPOCH)
        cooldown = row["cooldown_until"]
        if cooldown is not None:
            integer(cooldown, "QUOTA_COOLDOWN", 0, MAX_EPOCH)
        need(type(row["evidence"]) is str and row["evidence"] in ("RESPONSE_HEADERS", "PERIODIC_OVERVIEW"), "QUOTA_EVIDENCE")
        reason = ("WAIT_COOLDOWN" if cooldown is not None and cooldown > now else
                  "WAIT_FRESH_RESPONSE" if row["evidence"] != "RESPONSE_HEADERS" or
                  now >= reset or now-seen > max_age or
                  (cooldown is not None and seen < cooldown) else None)
        budgets[key] = {"remaining": remaining, "reserve": reserve, "estimated": 0, "reason": reason}

    seen_ids = set()
    def request(row):
        shape(row, ("id", "credential_class", "scope_identity", "resource", "estimated_requests"), "QUOTA_REQUEST")
        rid = label(row["id"])
        need(rid not in seen_ids, "QUOTA_DUPLICATE_REQUEST")
        seen_ids.add(rid)
        kind = row["credential_class"]
        need(type(kind) is str and (kind in CLASSES or kind == "UNKNOWN"), "QUOTA_CREDENTIAL_CLASS")
        need(type(row["resource"]) is str and row["resource"] in RESOURCES, "QUOTA_RESOURCE")
        units = integer(row["estimated_requests"], "QUOTA_ESTIMATE", 1)
        if kind == "UNKNOWN":
            need(row["scope_identity"] is None, "QUOTA_UNKNOWN_SCOPE")
            return rid, None, units
        return rid, bucket(CLASSES[kind], row["scope_identity"], row["resource"]), units

    unknown_outstanding = False
    for row in list_of(outstanding):
        _, key, units = request(row)
        if key is None or key not in budgets:
            unknown_outstanding = True
        else:
            budgets[key]["estimated"] += units

    decisions = []
    for row in list_of(queue):
        rid, key, units = request(row)
        b = budgets.get(key)
        if unresolved_rate_failure:
            decision = "WAIT_RATE_RECONCILIATION"
        elif key is None:
            decision = "WAIT_SCOPE"
        elif not outstanding_complete or unknown_outstanding:
            decision = "WAIT_OUTSTANDING_RECONCILIATION"
        elif b is None:
            decision = "WAIT_OBSERVATION"
        elif b["reason"]:
            decision = b["reason"]
        elif b["remaining"] - b["reserve"] - b["estimated"] < units:
            decision = "WAIT_BUDGET"
        else:
            decision = "ESTIMATE_FITS"
            b["estimated"] += units
        # No scope identity is emitted; estimates are not observed consumption.
        decisions.append({"id": rid, "decision": decision, "estimated_requests": units})
    return {"decisions": decisions, "evidence": "CALLER_SUPPLIED_NOT_VERIFIED",
            "scope_identity": "NOT_VERIFIED", "secondary_limit": "NOT_VERIFIED",
            "reservation_acquired": False, "execution_authorized": False,
            "retry_authorized": False, "requires_fresh_observation": True,
            "runner_budget": "NOT_EVALUATED"}
