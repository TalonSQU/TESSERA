"""Read-only assessment of supplied root entries and project policy.

Evidence and consumer status are caller assertions, not independently verified.
"""

CLASSES = frozenset({"REQUIRED_ROOT", "JUSTIFIED_ROOT", "MOVE_CANDIDATE",
                     "REPRODUCIBLE", "PRIVATE", "UNKNOWN"})


def _output_path(value):
    if not isinstance(value, str):
        return False
    reserved = {"con", "prn", "aux", "nul"} | {
        f"{prefix}{n}" for prefix in ("com", "lpt") for n in range(1, 10)}
    return all(_component(part) and not part.endswith((".", " "))
               and not any(c in '<>"|?*' for c in part)
               and part.split(".")[0].casefold() not in reserved
               for part in value.split("/"))


def review_outputs(outputs, allowed):
    """Compare supplied producer outputs to exact project policy paths."""
    if not isinstance(outputs, list) or not isinstance(allowed, dict):
        raise ValueError("INVALID_OUTPUT_INPUT")
    owners = {}
    for producer, paths in allowed.items():
        if (not isinstance(producer, str) or not producer.strip()
                or not isinstance(paths, list) or not all(_output_path(p) for p in paths)):
            raise ValueError("INVALID_OUTPUT_POLICY")
        for path in paths:
            owners.setdefault(path.casefold(), set()).add(producer)
    seen = {}
    for row in outputs:
        if (not isinstance(row, dict) or not isinstance(row.get("producer"), str)
                or not row["producer"].strip() or not _output_path(row.get("path"))):
            raise ValueError("INVALID_OUTPUT")
        key = row["path"].casefold()
        seen[key] = seen.get(key, 0) + 1
    rows = []
    for row in outputs:
        producer, path = row["producer"], row["path"]
        match = (path in allowed.get(producer, []) and seen[path.casefold()] == 1
                 and len(owners.get(path.casefold(), set())) == 1)
        rows.append({"producer": producer, "path": path, "decision": "MATCH" if match else "REVIEW"})
    return {"outputs": rows, "mutation_authorized": False,
            "filesystem_verification": "NOT_VERIFIED"}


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
