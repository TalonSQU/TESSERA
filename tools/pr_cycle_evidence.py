"""Measure explicit PR ready-to-merge intervals from supplied timeline events.

Read-only arithmetic. Missing events cannot establish readiness or acceptance.
A merge is a repository event and does not establish product acceptance.
"""
from datetime import datetime
import re

STAMP = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z\Z")
RELEVANT = {"ready_for_review", "convert_to_draft", "merged"}


def measure(events):
    if not isinstance(events, list) or len(events) > 10000:
        raise ValueError("TIMELINE_FORMAT")
    records, seen = [], set()
    for event in events:
        if not isinstance(event, dict):
            raise ValueError("TIMELINE_FORMAT")
        kind = event.get("event")
        if not isinstance(kind, str) or kind not in RELEVANT:
            continue
        ident, stamp = event.get("id"), event.get("created_at")
        if type(ident) is not int or ident <= 0 or ident in seen or not isinstance(stamp, str) or not STAMP.fullmatch(stamp):
            raise ValueError("TIMELINE_EVENT")
        seen.add(ident)
        try:
            when = datetime.strptime(stamp, "%Y-%m-%dT%H:%M:%SZ")
        except ValueError:
            raise ValueError("TIMELINE_TIMESTAMP") from None
        records.append((when, kind))
    records.sort()
    if any(a[0] == b[0] for a, b in zip(records, records[1:])):
        return {"status": "UNKNOWN", "reason": "AMBIGUOUS_EVENT_ORDER"}
    if any(kind == "merged" for _, kind in records[:-1]):
        return {"status": "UNKNOWN", "reason": "EVENT_AFTER_MERGE"}
    ready, merged = None, False
    for when, kind in records:
        if merged:
            return {"status": "UNKNOWN", "reason": "EVENT_AFTER_MERGE"}
        if kind == "convert_to_draft":
            ready = None
        elif kind == "ready_for_review":
            if ready is not None:
                return {"status": "UNKNOWN", "reason": "AMBIGUOUS_READY"}
            ready = when
        else:
            merged = True
            if ready is None:
                return {"status": "UNKNOWN", "reason": "READY_EVENT_MISSING"}
            return {"status": "OBSERVED", "ready_to_merge_seconds": int((when-ready).total_seconds()),
                    "scope": "EXPLICIT_TIMELINE_EVENTS", "acceptance": "NOT_VERIFIED"}
    return {"status": "UNKNOWN", "reason": "MERGE_EVENT_MISSING"}
