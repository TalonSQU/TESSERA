"""Advisory classification of a supplied GitHub REST failure (#176).

No HTTP access, header parsing, credential inference, retries or scheduling.
An adapter must obtain normalized evidence from the failed response itself,
not from a different rate_limit request or arbitrary debug logs.
"""
from __future__ import annotations

MAX_EPOCH = 2**53 - 1
RATE_STATUS = (403, 429)


def _number(value, label, minimum=0, maximum=MAX_EPOCH):
    if type(value) is not int or not minimum <= value <= maximum:
        raise ValueError(label)
    return value


def classify_failure(*, status, evidence, observed_at, now, read_only,
                     remaining=None, reset=None, retry_after=None,
                     secondary_reported=False):
    """Return one bounded advisory diagnosis, never authority to retry.

    All numeric inputs are already normalized; retry_after is delta seconds.
    secondary_reported means a trusted adapter recognized GitHub's explicit
    secondary-limit indication in this same response, not a guessed cause.
    Supplied response provenance and credential scope are not established here.
    """
    _number(status, "RATE_STATUS", 400, 599)
    _number(observed_at, "RATE_OBSERVED_AT")
    _number(now, "RATE_NOW", observed_at)
    if type(read_only) is not bool or type(secondary_reported) is not bool:
        raise ValueError("RATE_BOOLEAN")
    if evidence not in ("HTTP_RESPONSE", "CLI_REPORTED"):
        raise ValueError("RATE_EVIDENCE")
    for value, label in ((remaining, "RATE_REMAINING"), (reset, "RATE_RESET"),
                         (retry_after, "RATE_RETRY_AFTER")):
        if value is not None:
            _number(value, label)
    if evidence == "CLI_REPORTED" and (any(
            value is not None for value in (remaining, reset, retry_after))
            or secondary_reported):
        raise ValueError("RATE_RESPONSE_REQUIRED")
    if secondary_reported and status not in RATE_STATUS:
        raise ValueError("RATE_SECONDARY_STATUS")
    if retry_after is not None and observed_at + retry_after > MAX_EPOCH:
        raise ValueError("RATE_DEADLINE")

    deadline = None
    if evidence == "CLI_REPORTED":
        classification = "REPORTED_STATUS_ONLY"
    elif status in RATE_STATUS and remaining == 0:
        classification = "PRIMARY_EXHAUSTED"
        if reset is not None:
            deadline = max(observed_at, reset)
        if retry_after is not None:
            deadline = max(deadline or observed_at, observed_at + retry_after)
        elif secondary_reported:
            # Independent explicit secondary evidence: honor its minimum too.
            deadline = max(deadline or observed_at, observed_at + 60)
    elif status in RATE_STATUS and secondary_reported:
        classification = "SECONDARY_REPORTED"
        deadline = observed_at + (retry_after if retry_after is not None else 60)
    elif status == 429:
        classification = "RATE_UNSPECIFIED"
        deadline = observed_at + (retry_after if retry_after is not None else 60)
    elif status == 403:
        classification = "RATE_OR_ACCESS_UNKNOWN"
        # A wait header is timing evidence, not proof of the cause of 403.
        if retry_after is not None:
            deadline = observed_at + retry_after
    elif status == 503 and retry_after is not None:
        classification = "SERVICE_UNAVAILABLE"
        deadline = observed_at + retry_after
    else:
        classification = "OTHER_HTTP_FAILURE"

    if deadline is not None:
        _number(deadline, "RATE_DEADLINE")
    # Expired cooldown does not prove availability. Unknown writes are never
    # replayed on the basis of HTTP status or an elapsed timer.
    decision = ("WAIT_COOLDOWN" if deadline is not None and deadline > now
                else "REOBSERVE_OR_DIAGNOSE" if read_only
                else "RECONCILE_WRITE_OUTCOME")
    return {"classification": classification, "decision": decision,
            "not_before_epoch": deadline,
            "secondary_reported": secondary_reported,
            "scope": "UNKNOWN", "evidence": "CALLER_SUPPLIED_NOT_VERIFIED",
            "retry_authorized": False, "execution_authorized": False,
            "automatic_retry": False, "requires_fresh_observation": True,
            "requires_write_reconciliation": not read_only}
