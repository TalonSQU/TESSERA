"""Check declared requirement-to-evidence links without inferring coverage."""
import hashlib
import json
from evidence_core import evaluate, ident, require

def trace(register, links):
    report = evaluate(register)
    criteria = {row["id"]: row for row in report["criteria"]}
    require(type(links) is list and len(links) <= 2000, "TRACE_SIZE")
    seen = set()
    rows = []
    for row in links:
        require(type(row) is dict and set(row) == {"requirement", "implementation", "tests", "criteria"}, "TRACE_SCHEMA")
        name = ident(row["requirement"])
        require(name not in seen, "TRACE_DUPLICATE")
        seen.add(name)
        for key in ("implementation", "tests", "criteria"):
            values = row[key]
            require(type(values) is list and len(values) <= 100, "TRACE_SIZE")
            for value in values:
                ident(value)
            require(len(set(values)) == len(values), "TRACE_DUPLICATE")
        require(all(k in criteria for k in row["criteria"]), "TRACE_UNKNOWN_CRITERION")
        states = [criteria[k]["state"] for k in row["criteria"]]
        complete = bool(row["implementation"] and row["tests"] and states)
        rows.append({"requirement": name, "links": "DECLARED" if complete else "MISSING",
                     "criteria": list(row["criteria"]), "criterion_states": states, "implementation_verified": False})
    digest = hashlib.sha256(json.dumps(links, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")).hexdigest()
    return {"register_sha256": report["register_sha256"], "links_sha256": digest, "requirements": rows,
            "semantic_trace": "NOT_VERIFIED", "audit_complete": False}


def reconcile_requirements(register, links, expected):
    """Compare declared links with a separately supplied requirement inventory."""
    require(type(expected) is list and 0 < len(expected) <= 2000, "REQUIREMENT_BASELINE_SIZE")
    expected = [ident(value) for value in expected]
    require(len(set(expected)) == len(expected), "REQUIREMENT_BASELINE_DUPLICATE")
    baseline = set(expected)
    result = trace(register, links)
    rows = {row["requirement"]: row for row in result["requirements"]}
    present = baseline & rows.keys()
    declared = sorted(name for name in present if rows[name]["links"] == "DECLARED")
    incomplete = sorted(present - set(declared))
    encoded = json.dumps(sorted(baseline), separators=(",", ":"), ensure_ascii=True).encode("ascii")
    return {"status": "DECLARATIONS_RECONCILED", "baseline_sha256": hashlib.sha256(encoded).hexdigest(),
            "register_sha256": result["register_sha256"], "links_sha256": result["links_sha256"],
            "expected_count": len(baseline), "declared_count": len(declared),
            "declared": declared, "missing": sorted(baseline - rows.keys()),
            "incomplete": incomplete, "unexpected": sorted(rows.keys() - baseline),
            "semantic_trace": "NOT_VERIFIED", "audit_complete": False}


def reconcile_bound_requirements(register, links, baseline, observed, links_baseline_sha256):
    """Compare declared requirement revisions with the baseline pinned to the links."""
    import re
    pattern = re.compile(r"[0-9a-f]{64}")

    def index(values):
        require(type(values) is dict and len(values) <= 2000, "TRACE_BASELINE_SIZE")
        for key, value in values.items():
            ident(key)
            require(type(value) is str and pattern.fullmatch(value) and value != "0" * 64,
                    "TRACE_BASELINE_DIGEST")
        return set(values)

    old, new = index(baseline), index(observed)
    require(bool(old), "TRACE_BASELINE_SIZE")
    encoded = json.dumps(baseline, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")
    baseline_sha = hashlib.sha256(encoded).hexdigest()
    require(links_baseline_sha256 == baseline_sha, "TRACE_BASELINE_MISMATCH")
    result = reconcile_requirements(register, links, sorted(old))
    changed = {key for key in old & new if baseline[key] != observed[key]}
    removed, added = old - new, new - old
    stale = changed | removed
    declared = set(result["declared"])
    return {**result, "links_baseline_sha256": baseline_sha,
            "changed_requirements": sorted(changed), "removed_requirements": sorted(removed),
            "added_requirements": sorted(added), "stale_links": sorted(declared & stale),
            "current_declared": sorted(declared - stale),
            "source_authenticity": "NOT_VERIFIED"}


def main():
    from evidence_core import EvidenceError, MAX_BYTES, fields, unique_pairs
    import sys
    try:
        raw = sys.stdin.buffer.read(MAX_BYTES + 1)
        require(len(raw) <= MAX_BYTES, "TRACE_INPUT_LIMIT")
        data = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_pairs)
        if isinstance(data, dict) and "baseline" in data:
            fields(data, ("register", "links", "baseline", "observed", "links_baseline_sha256"))
            result = reconcile_bound_requirements(data["register"], data["links"], data["baseline"],
                                                  data["observed"], data["links_baseline_sha256"])
        else:
            fields(data, ("register", "links", "expected"))
            result = reconcile_requirements(data["register"], data["links"], data["expected"])
        code = 0
    except EvidenceError as exc:
        result, code = {"status": "NOT_VERIFIED", "reason": str(exc), "audit_complete": False}, 2
    except (ValueError, UnicodeError, RecursionError, OSError):
        result, code = {"status": "NOT_VERIFIED", "reason": "TRACE_INPUT_INVALID", "audit_complete": False}, 2
    print(json.dumps(result, sort_keys=True))
    return code


if __name__ == "__main__":
    import sys
    sys.exit(main())
