"""Pure next-boundary model for a historical same-version reverse batch.

No filesystem or network access, no journal writer, no execution authority.
Inputs remain caller-supplied evidence. Never retry a mutation automatically.
"""
from __future__ import annotations

from catalog_index import require
from profile_migration import _same_version_lock_contract, _reverse_batch_result
from profile_recovery import digest

# These transitions name exactly one next boundary, not commands.
FILE_STEPS = {
    (None, "ROLLBACK_NOT_STARTED"): "RECORD_REVERSE_PREPARED",
    ("PREPARED", "ROLLBACK_NOT_STARTED"): "MOVE_NEW_TO_STAGE",
    ("PREPARED", "DISPLACED_NEW_RETAINED"): "RECORD_REVERSE_OLD_MOVED",
    ("OLD_MOVED", "DISPLACED_NEW_RETAINED"): "MOVE_OLD_TO_PROFILE",
    ("OLD_MOVED", "OLD_RESTORED_NEW_RETAINED"): "RECORD_REVERSE_NEW_MOVED",
    ("NEW_MOVED", "OLD_RESTORED_NEW_RETAINED"): "RECORD_REVERSE_VERIFIED",
}


def plan_next_reverse_step(plan_raw, expected_plan_sha256, before, incoming,
                           lock_snapshots, lock_receipt, file_observations):
    """Select one advisory boundary after validating the existing phase model.

    The expected plan digest must be independently retained. Prefer the
    single already-started incomplete skill, otherwise lexical ID order.
    Refuse multiple incomplete started skills: this scheduler supports a
    serial recovery policy, not all layouts the observer can classify.
    Neither supplied nor observed consistency permits writes.
    """
    digest(expected_plan_sha256)
    report, names, desired = _same_version_lock_contract(plan_raw, before, incoming)
    require(report["plan_sha256"] == expected_plan_sha256, "METADATA_JOURNAL_PLAN")
    model = _reverse_batch_result(report, names, before, desired, lock_snapshots,
                                  lock_receipt, file_observations)
    return _step_result(model, lock_receipt is not None)


def _step_result(model, receipt_present):
    """Private selector, only after the caller validates the phase model."""
    pending = sorted((row for row in model["file_observations"]
                      if row["reverse_phase"] != "VERIFIED"), key=lambda row: row["id"])
    active = [row for row in pending if row["reverse_phase"] is not None]
    require(len(active) <= 1, "METADATA_STEP_MULTIPLE_ACTIVE")
    phase = model["lock_phase"]
    skill = None
    if phase == "PREPARE":
        step = "RECORD_REVERSE_LOCK_INTENT" if not receipt_present else "STAGE_ORIGINAL_LOCK"
    elif phase == "MOVED":
        step = "MOVE_ORIGINAL_LOCK_TO_CURRENT"
    elif phase == "APPLIED":
        step = "NO_FURTHER_ACTION_OBSERVED"
    elif pending:
        require(phase in ("PREPARED", "NOOP"), "METADATA_STEP_LOCK_PHASE")
        row = active[0] if active else pending[0]
        skill = row["id"]
        key = (row["reverse_phase"], row["state"])
        require(key in FILE_STEPS, "METADATA_STEP_FILE_STATE")
        step = FILE_STEPS[key]
    else:
        require(phase in ("PREPARED", "NOOP"), "METADATA_STEP_LOCK_PHASE")
        step = ("MOVE_CURRENT_LOCK_TO_REVERSE_BACKUP" if phase == "PREPARED"
                else "NO_FURTHER_ACTION_OBSERVED")
    return {"status": "METADATA_REVERSE_STEP_MODEL_ONLY",
            "plan_sha256": model["plan_sha256"], "selected_count": model["selected_count"],
            "lock_phase": phase, "next_step": step, "id": skill,
            "supplied_files_complete": model["supplied_files_complete"],
            "decision": "BLOCKED", "apply_authorized": False,
            "write_action_performed": False, "automatic_retry": False,
            "requires_fresh_observation": True, "requires_independent_authority": True,
            "evidence": "CALLER_SUPPLIED_NOT_VERIFIED",
            "lock_ownership": "NOT_VERIFIED", "journal_authenticity": "NOT_VERIFIED",
            "exclusive_access": "NOT_VERIFIED", "durability": "NOT_VERIFIED",
            "file_recovery": "NOT_VERIFIED", "snapshot_atomic": False}
