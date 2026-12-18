"""Check declared requirement-to-evidence links without inferring coverage."""
import hashlib
import json
from evidence_core import evaluate, ident, require

def trace(register, links):
    report = evaluate(register)
    criteria = {row["id"]: row for row in report["criteria"]}
    require(type(links) is list and 0 < len(links) <= 2000, "TRACE_SIZE")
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
