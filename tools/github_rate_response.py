"""Normalize bounded, selected fields of one supplied failed REST response.

No network, credential handling, logging, retries, or authorization. The
caller must establish the actual response's provenance and observation time.
"""
from __future__ import annotations

from datetime import timezone
from email.message import Message
from email.utils import format_datetime, parsedate_to_datetime
import json
import re

from github_rate_failure import MAX_EPOCH, RATE_STATUS, classify_failure

FIELDS = frozenset({"x-ratelimit-remaining", "x-ratelimit-reset", "retry-after", "date"})
MAX_BODY = 64 * 1024
_SECONDARY = re.compile(r"You have exceeded a secondary rate limit(?:[ .,:;!]|$)", re.ASCII)


def _decimal(value):
    if not re.fullmatch(r"[0-9]{1,16}", value) or int(value) > MAX_EPOCH:
        raise ValueError("RATE_HEADER_NUMBER")
    return int(value)


def _date(value):
    # Deliberately support only canonical IMF-fixdate. Never guess a timezone
    # or silently accept an obsolete, malformed or conflicting timestamp.
    try:
        result = parsedate_to_datetime(value)
        if result.tzinfo is None or result.utcoffset().total_seconds() != 0:
            raise ValueError
        result = result.astimezone(timezone.utc)
        if format_datetime(result, usegmt=True) != value:
            raise ValueError
        epoch = int(result.timestamp())
        if not 0 <= epoch <= MAX_EPOCH:
            raise ValueError
        return epoch
    except (ValueError, TypeError, OverflowError, OSError):
        raise ValueError("RATE_HEADER_DATE") from None


def selected_header_pairs(headers):
    """Extract only fixed fields from stdlib HTTPMessage without flattening duplicates."""
    if not isinstance(headers, Message):
        raise ValueError("RATE_HEADER_SOURCE")
    result = []
    for count, (name, value) in enumerate(headers.raw_items(), 1):
        if count > 128:
            raise ValueError("RATE_HEADER_FIELDS")
        if name.lower() in FIELDS:
            result.append((name, value))
    _headers(result)
    return result


def _headers(pairs):
    if not isinstance(pairs, (list, tuple)) or len(pairs) > len(FIELDS):
        raise ValueError("RATE_HEADER_FIELDS")
    result = {}
    for item in pairs:
        if (not isinstance(item, (list, tuple)) or len(item) != 2 or
                not all(isinstance(v, str) for v in item)):
            raise ValueError("RATE_HEADER_FIELDS")
        key, value = item
        if not 0 < len(key) <= 64:
            raise ValueError("RATE_HEADER_FIELDS")
        key = key.lower()
        if key not in FIELDS or key in result:
            raise ValueError("RATE_HEADER_FIELDS")
        if not 0 < len(value) <= 128 or not all(32 <= ord(ch) <= 126 for ch in value):
            raise ValueError("RATE_HEADER_VALUE")
        result[key] = value.strip(" ")
    return result


def _unique(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError("RATE_BODY_DUPLICATE")
        result[key] = value
    return result


def _reject_constant(_):
    raise ValueError("RATE_BODY_CONSTANT")


def _secondary(status, raw):
    if raw is None:
        return False, "ABSENT"
    if type(raw) is not bytes or len(raw) > MAX_BODY:
        raise ValueError("RATE_BODY_SIZE")
    if status not in RATE_STATUS:
        return False, "NOT_APPLICABLE"
    try:
        obj = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique,
                         parse_constant=_reject_constant)
    except (ValueError, RecursionError):
        return False, "UNPARSED"
    message = obj.get("message") if isinstance(obj, dict) else None
    if not isinstance(message, str):
        return False, "UNPARSED"
    return bool(_SECONDARY.match(message)), "PARSED_MESSAGE"


def classify_response(*, status, header_pairs, body, observed_at, now, read_only):
    """Use only one response; allowlisted header pairs retain duplicate evidence.

    An HTTP-date cooldown uses the later of client-clock and response-Date
    interpretations when both are available. No clock synchronization claim.
    Raw response/body/header contents never appear in the result.
    """
    if type(observed_at) is not int or not 0 <= observed_at <= MAX_EPOCH:
        raise ValueError("RATE_OBSERVED_AT")
    headers = _headers(header_pairs)
    remaining = _decimal(headers["x-ratelimit-remaining"]) if "x-ratelimit-remaining" in headers else None
    reset = _decimal(headers["x-ratelimit-reset"]) if "x-ratelimit-reset" in headers else None
    retry = None
    retry_form = "ABSENT"
    if "retry-after" in headers:
        value = headers["retry-after"]
        if re.fullmatch(r"[0-9]+", value):
            retry, retry_form = _decimal(value), "DELTA_SECONDS"
        else:
            epoch = _date(value)
            retry, retry_form = max(0, epoch - observed_at), "HTTP_DATE"
            if "date" in headers:
                retry = max(retry, epoch - _date(headers["date"]))
                retry_form = "HTTP_DATE_WITH_RESPONSE_DATE"
    secondary, body_status = _secondary(status, body)
    result = classify_failure(status=status, evidence="HTTP_RESPONSE", observed_at=observed_at,
                              now=now, read_only=read_only, remaining=remaining, reset=reset,
                              retry_after=retry, secondary_reported=secondary)
    return {**result, "retry_after_form": retry_form, "body_observation": body_status,
            "primary_reset_observed": reset is not None, "response_authenticity": "NOT_VERIFIED"}
