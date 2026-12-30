"""Bounded classification of observed GitHub HTTP response headers.

Caller must supply headers from the failing response, not a quota probe.
No retry authority, raw values, or response body are returned.
"""
import re

RATE_RESOURCES = frozenset({"core", "search", "graphql", "code_search"})

def classify(status, headers):
    result = {"classification": "UNKNOWN", "retry_authorized": False}
    if type(status) is not int or status not in (403, 429):
        return result
    if type(headers) is not list or len(headers) > 128:
        return result
    allowed = {"x-ratelimit-remaining": "remaining", "x-ratelimit-reset": "reset",
               "x-ratelimit-resource": "resource",
               "x-ratelimit-limit": "limit", "x-ratelimit-used": "used",
               "retry-after": "retry_after"}
    seen = set()
    counters = {}
    resource_seen = False
    resource = None
    extras = {}
    for pair in headers:
        if type(pair) not in (list, tuple) or len(pair) != 2:
            return result
        name, value = pair
        if type(name) is not str or len(name) > 128:
            return result
        key = allowed.get(name.lower())
        if key is None:
            continue
        if key == "resource":
            resource = value if not resource_seen and type(value) is str and value in RATE_RESOURCES else None
            resource_seen = True
            continue
        if key in ("limit", "used"):
            # Optional observations must not change the existing failure classification.
            valid = type(value) is str and re.fullmatch(r"[0-9]{1,10}", value)
            extras[key] = int(value) if key not in extras and valid else None
            continue
        if key in seen or type(value) is not str:
            return result
        if not re.fullmatch(r"[0-9]{1,10}", value):
            return result
        seen.add(key)
        counters[key] = int(value)
    result.update(counters)
    result.update({key: value for key, value in extras.items() if value is not None})
    if resource is not None:
        result["resource"] = resource
    if counters.get("remaining") == 0:
        result["classification"] = "PRIMARY_LIMIT_REPORTED"
    elif status == 429:
        result["classification"] = "RATE_LIMIT_REPORTED"
    elif "retry_after" in counters:
        result["classification"] = "COOLDOWN_REPORTED"
    else:
        result["classification"] = "RATE_OR_ACCESS_UNKNOWN"
    return result


def reported_cli_rate_reason(stderr):
    """Classify only bounded, explicitly reported CLI messages. Never authorize a retry."""
    if isinstance(stderr, bytes) and len(stderr) <= 65536:
        stderr = stderr.decode("ascii", errors="replace")
    if not isinstance(stderr, str) or len(stderr) > 65536:
        return "UNKNOWN"
    text = stderr.casefold()
    markers = {
        "SECONDARY_LIMIT_REPORTED": "secondary rate limit",
        "PRIMARY_LIMIT_REPORTED": "api rate limit exceeded",
        "ACCESS_REPORTED": "resource not accessible by integration",
    }
    found = [category for category, marker in markers.items() if marker in text]
    return found[0] if len(found) == 1 else "UNKNOWN"
