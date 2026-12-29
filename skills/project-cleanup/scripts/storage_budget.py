"""Read-only comparison of supplied inventory totals, never deletion authority."""

from inventory import CATEGORIES


def review_retention(records, policies, now_seconds):
    """Review supplied retention observations. Expiry never authorizes removal."""
    if (not isinstance(records, list) or not isinstance(policies, dict)
            or not _count(now_seconds)):
        raise ValueError("INVALID_RETENTION_INPUT")
    if not all(isinstance(p, str) and p.strip() and _count(t) and t > 0
               for p, t in policies.items()):
        raise ValueError("INVALID_RETENTION_POLICY")
    seen = set()
    fields = {"object_id", "producer", "completed_at", "active", "protected",
              "ownership_verified", "recovery_verified"}
    for row in records:
        if not isinstance(row, dict) or set(row) != fields:
            raise ValueError("INVALID_RETENTION_RECORD")
        key, producer, completed = row["object_id"], row["producer"], row["completed_at"]
        if (not isinstance(key, str) or not key.strip() or key.casefold() in seen
                or not isinstance(producer, str) or not producer.strip()
                or (completed is not None and not _count(completed))
                or any(row[k] is not None and type(row[k]) is not bool
                       for k in ("active", "protected", "ownership_verified", "recovery_verified"))):
            raise ValueError("INVALID_RETENTION_RECORD")
        seen.add(key.casefold())
    results = []
    for row in records:
        duration = policies.get(row["producer"])
        completed = row["completed_at"]
        decision = "REVIEW"
        if row["active"] is True or row["protected"] is True:
            decision = "KEEP"
        elif duration is not None and completed is not None and completed <= now_seconds:
            if now_seconds - completed < duration:
                decision = "KEEP"
            elif (row["active"] is False and row["protected"] is False
                  and row["ownership_verified"] is True and row["recovery_verified"] is True):
                decision = "REVIEW_EXPIRED"
        results.append({"object_id": row["object_id"], "decision": decision})
    return {"objects": results, "mutation_authorized": False,
            "evidence_verification": "NOT_VERIFIED"}


def _count(value):
    return type(value) is int and 0 <= value <= 2**63 - 1


def review_staging_budget(free_bytes, reserve_bytes, additional_peak_bytes):
    """Review current free space against remaining estimated peak allocation."""
    if not _count(reserve_bytes) or any(v is not None and not _count(v)
                                         for v in (free_bytes, additional_peak_bytes)):
        raise ValueError("INVALID_STAGING_BUDGET")
    result = {"status": "UNKNOWN", "free_bytes": free_bytes, "reserve_bytes": reserve_bytes,
              "additional_peak_bytes": additional_peak_bytes, "projected_headroom_bytes": None,
              "estimate_guarantee": False, "mutation_authorized": False}
    if free_bytes is not None and additional_peak_bytes is not None:
        headroom = free_bytes - reserve_bytes - additional_peak_bytes
        result.update(status="INSUFFICIENT" if headroom < 0 else "ESTIMATED_FIT",
                      projected_headroom_bytes=headroom)
    elif free_bytes is not None and free_bytes < reserve_bytes:
        result.update(status="INSUFFICIENT")
    return result


def space_observation(logical_bytes, allocated_bytes, free_before, free_after):
    """Keep logical, allocated and observed volume deltas distinct."""
    if any(v is not None and not _count(v)
           for v in (logical_bytes, allocated_bytes, free_before, free_after)):
        raise ValueError("INVALID_SPACE_OBSERVATION")
    delta = None if free_before is None or free_after is None else free_after - free_before
    return {"logical_bytes": logical_bytes, "allocated_bytes": allocated_bytes,
            "observed_free_delta_bytes": delta, "reclaimable_bytes": None,
            "attribution": "NOT_VERIFIED", "mutation_authorized": False}


def _snapshot(value):
    if (not isinstance(value, dict) or type(value.get("schema_version")) is not int
            or value["schema_version"] != 1
            or value.get("status") not in ("OBSERVED", "PARTIAL")
            or value.get("scope") != "SELECTED_ROOT_METADATA_WITH_EXCLUSIONS"):
        raise ValueError("INVALID_INVENTORY")
    limits = value.get("limits")
    if (not isinstance(limits, dict) or set(limits) != {"entries", "depth", "seconds"}
            or not all(_count(n) and n > 0 for n in limits.values())):
        raise ValueError("INVALID_LIMITS")
    cats = value.get("categories")
    if not isinstance(cats, dict) or set(cats) != set(CATEGORIES):
        raise ValueError("INVALID_CATEGORIES")
    for row in cats.values():
        if (not isinstance(row, dict) or not _count(row.get("files"))
                or not _count(row.get("logical_bytes"))):
            raise ValueError("INVALID_CATEGORY_TOTAL")
    for field in ("files", "logical_bytes"):
        if (not _count(value.get(field))
                or sum(row[field] for row in cats.values()) != value[field]):
            raise ValueError("INCONSISTENT_TOTAL")


def compare_growth(baseline, current, baseline_workload, current_workload, budget_bytes=None):
    """Compare supplied PC01 observations for a caller-identified workload and scope."""
    for value in (baseline, current):
        _snapshot(value)
    if not all(isinstance(w, str) and w.strip() for w in (baseline_workload, current_workload)):
        raise ValueError("INVALID_WORKLOAD")
    result = {"status": "UNKNOWN", "logical_bytes_delta": None, "files_delta": None,
              "category_deltas": None, "budget": None, "mutation_authorized": False,
              "whole_project": "NOT_VERIFIED", "physical_bytes": "NOT_VERIFIED",
              "workload_identity": "NOT_VERIFIED"}
    if budget_bytes is not None:
        result["budget"] = evaluate(current, budget_bytes)
    if baseline_workload != current_workload or baseline["limits"] != current["limits"]:
        result["status"] = "INCOMPARABLE"
        return result
    if baseline["status"] != "OBSERVED" or current["status"] != "OBSERVED":
        return result
    delta = current["logical_bytes"] - baseline["logical_bytes"]
    result.update(status="GROWTH" if delta > 0 else "DECREASE" if delta < 0 else "UNCHANGED",
                  logical_bytes_delta=delta, files_delta=current["files"] - baseline["files"],
                  category_deltas={name: {field: current["categories"][name][field]
                                           - baseline["categories"][name][field]
                                           for field in ("files", "logical_bytes")}
                                   for name in CATEGORIES})
    return result

def evaluate(inventory, budget_bytes):
    if type(budget_bytes) is not int or not 0 < budget_bytes <= 2**63-1:
        raise ValueError("INVALID_BUDGET")
    if not isinstance(inventory, dict) or type(inventory.get("schema_version")) is not int or inventory["schema_version"] != 1:
        raise ValueError("INVALID_INVENTORY")
    status = inventory.get("status")
    if status not in ("OBSERVED", "PARTIAL"):
        raise ValueError("INVALID_STATUS")
    size = inventory.get("logical_bytes")
    if type(size) is not int or not 0 <= size <= 2**63-1:
        raise ValueError("INVALID_SIZE")
    return {
        "status": "OVER_BUDGET" if size > budget_bytes else
                  "WITHIN_OBSERVED_SCOPE" if status == "OBSERVED" else "UNKNOWN",
        "observed_logical_bytes": size,
        "budget_bytes": budget_bytes,
        "observed_excess_bytes": max(0, size-budget_bytes),
        "inventory_status": status,
        "whole_project": "NOT_VERIFIED",
        "physical_bytes": "NOT_VERIFIED",
        "deletion_authorized": False,
    }
