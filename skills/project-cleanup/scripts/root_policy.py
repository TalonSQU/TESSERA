"""Read-only assessment of supplied root entries and project policy.

Evidence and consumer status are caller assertions, not independently verified.
"""

CLASSES = frozenset({"REQUIRED_ROOT", "JUSTIFIED_ROOT", "MOVE_CANDIDATE",
                     "REPRODUCIBLE", "PRIVATE", "UNKNOWN"})


def _component(value):
    return (isinstance(value, str) and bool(value.strip())
            and value not in (".", "..") and not any(
                c in "/\\:" or ord(c) < 32 for c in value))


def _destination(value):
    return (isinstance(value, str) and "/" in value
            and all(_component(part) for part in value.split("/")))


def evaluate(entries, policy):
    """Compare an explicit root listing with supplied policy; never mutate."""
    if not isinstance(entries, list) or not isinstance(policy, dict):
        raise ValueError("INVALID_INPUT")
    if not all(_component(name) for name in entries):
        raise ValueError("INVALID_ENTRY")
    if len({name.casefold() for name in entries}) != len(entries):
        raise ValueError("AMBIGUOUS_ENTRY")
    if not set(policy).issubset(entries):
        raise ValueError("STALE_POLICY")
    rows = []
    for name in entries:
        row = policy.get(name, {})
        if not isinstance(row, dict):
            raise ValueError("INVALID_POLICY")
        kind = row.get("class", "UNKNOWN")
        if not isinstance(kind, str) or kind not in CLASSES:
            raise ValueError("INVALID_CLASS")
        evidence = row.get("evidence")
        supported = (isinstance(evidence, list) and bool(evidence)
                     and all(isinstance(item, str) and item.strip() for item in evidence))
        decision = "REVIEW"
        if supported and kind in ("REQUIRED_ROOT", "JUSTIFIED_ROOT", "PRIVATE"):
            decision = "KEEP"
        elif supported and row.get("consumers") == "VERIFIED":
            if kind == "MOVE_CANDIDATE" and _destination(row.get("destination")):
                decision = "REVIEW_MOVE"
            elif kind == "REPRODUCIBLE":
                decision = "REVIEW_REPRODUCIBLE"
        rows.append({"name": name, "class": kind, "decision": decision})
    return {"entries": rows, "mutation_authorized": False,
            "evidence_verification": "NOT_VERIFIED",
            "inventory_completeness": "NOT_VERIFIED"}
