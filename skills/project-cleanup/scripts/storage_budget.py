"""Read-only comparison of supplied inventory totals, never deletion authority."""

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
