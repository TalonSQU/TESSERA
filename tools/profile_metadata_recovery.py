"""Pure forward-layout model for same-version metadata migration.

Inputs are supplied observations, not independently verified evidence. No
filesystem access, journal writes, authorization, resume or rollback.
"""
from __future__ import annotations

from catalog_index import LEGACY_REPO, NAME, REPO, REPO_ID, oid, require, version
from profile_recovery import PHASES, classify_layout, digest


def validate_same_version_record(record):
    """Check supplied historical identity and distinct file digests, not authenticity."""
    require(isinstance(record, dict)
            and record.get("kind") == "SAME_VERSION_METADATA_REVIEW",
            "METADATA_RECOVERY_KIND")
    name = record.get("id")
    require(isinstance(name, str) and len(name) <= 64 and NAME.fullmatch(name),
            "METADATA_RECOVERY_ID")
    installed, old, new = (record.get(k) for k in ("installed", "old_proof", "new_proof"))
    require(all(isinstance(x, dict) for x in (installed, old, new)),
            "METADATA_RECOVERY_PROOF")
    v = installed.get("version")
    version(v)
    tree = oid(installed.get("tree"))
    require(all(p.get("id") == name and p.get("version") == v
                and oid(p.get("tree")) == tree for p in (old, new))
            and old.get("ref") == installed.get("ref")
            and new.get("ref") == "refs/tags/" + name + "/v" + v,
            "METADATA_RECOVERY_IDENTITY")
    pin = new["ref"]
    require(installed.get("source") in (REPO, LEGACY_REPO)
            and installed.get("repository_id") in (None, REPO_ID),
            "METADATA_RECOVERY_SOURCE")
    old_tag, old_commit = oid(old.get("tag_object")), oid(old.get("commit"))
    new_tag, new_commit = oid(new.get("tag_object")), oid(new.get("commit"))
    kind = installed.get("metadata_kind")
    if kind == "PINNED_METADATA":
        require(installed.get("ref") == installed.get("pin") == pin
                and (old_tag, old_commit) == (new_tag, new_commit),
                "METADATA_RECOVERY_PIN")
    elif kind == "FLOATING_MAIN_METADATA":
        anchor = record.get("historical_anchor")
        require(installed.get("ref") in ("main", "refs/heads/main")
                and "pin" in installed and installed["pin"] is None
                and isinstance(anchor, dict)
                and isinstance(anchor.get("ref"), str)
                and anchor["ref"].startswith("refs/tags/v"),
                "METADATA_RECOVERY_FLOATING")
        version(anchor["ref"][len("refs/tags/v"):])
        require((oid(anchor.get("tag_object")), oid(anchor.get("commit"))) ==
                (old_tag, old_commit), "METADATA_RECOVERY_FLOATING")
        oid(record.get("observed_main_commit"))
    else:
        require(False, "METADATA_RECOVERY_METADATA_KIND")
    old_raw, new_raw = digest(old.get("raw_sha256")), digest(new.get("raw_sha256"))
    old_bytes, new_bytes = digest(old.get("stage_sha256")), digest(new.get("stage_sha256"))
    require(old_raw == new_raw and old_bytes != new_bytes, "METADATA_RECOVERY_DIGESTS")
    return name, v, old_bytes, new_bytes


def _classify_inputs(record, phase, snapshots):
    """Validate supplied evidence shape and label the original root positions."""
    name, v, old_bytes, new_bytes = validate_same_version_record(record)
    require(isinstance(phase, str) and phase in PHASES, "METADATA_RECOVERY_INPUT")
    return name, _classify_pairs((v, old_bytes), (v, new_bytes), snapshots)


def _classify_pairs(old, new, snapshots):
    """Classify exact version/digest pairs, retaining forward meanings."""
    require(isinstance(snapshots, (list, tuple)) and len(snapshots) == 3,
            "METADATA_RECOVERY_INPUT")
    labels = []
    for value in snapshots:
        if value is None:
            labels.append("ABSENT")
            continue
        require(isinstance(value, (tuple, list)) and len(value) == 2,
                "METADATA_RECOVERY_SNAPSHOT")
        observed_version, observed_digest = value
        version(observed_version)
        digest(observed_digest)
        pair = (observed_version, observed_digest)
        labels.append("OLD" if pair == old else "NEW" if pair == new else "OTHER")
    return labels


def _receipt(status, name, phase, labels, state):
    return {"status": status, "id": name, "phase": phase,
            "state": state, "layout": dict(zip(("profile", "stage", "backup"), labels)),
            "decision": "BLOCKED", "apply_authorized": False,
            "evidence": "CALLER_SUPPLIED_NOT_VERIFIED",
            "lock_ownership": "NOT_VERIFIED", "journal_authenticity": "NOT_VERIFIED",
            "exclusive_access": "NOT_VERIFIED", "snapshot_atomic": False}


def classify_forward(record, phase, snapshots):
    """Model the original profile/stage/backup positions without authorization."""
    name, labels = _classify_inputs(record, phase, snapshots)
    # Reuse only the ordinary two-rename layout table, never its journal
    # parser, manifest or write entry points.
    return _receipt("METADATA_FORWARD_MODEL_ONLY", name, phase, labels,
                    classify_layout("update", phase, labels))


def classify_reverse(record, forward_phase, reverse_phase, snapshots):
    """Model rollback only after a supplied VERIFIED forward boundary.

    The original stage receives the displaced new copy; the original backup
    provides the old copy. All labels in the result retain their original
    forward meanings. No reverse journal or actual restoration is created.
    """
    require(forward_phase == "VERIFIED", "METADATA_REVERSE_FORWARD_PHASE")
    name, labels = _classify_inputs(record, reverse_phase, snapshots)
    result = _receipt("METADATA_REVERSE_MODEL_ONLY", name, reverse_phase,
                      labels, _reverse_state(reverse_phase, labels))
    return {**result, "forward_phase": forward_phase,
            "forward_journal_preservation": "REQUIRED_NOT_VERIFIED"}


def _reverse_state(phase, labels):
    # In reverse orientation, "OLD" means the copy being displaced and
    # "NEW" means the copy being restored. Swap staging and backup roles.
    swap = {"OLD": "NEW", "NEW": "OLD", "ABSENT": "ABSENT", "OTHER": "OTHER"}
    reverse_layout = [swap[labels[i]] for i in (0, 2, 1)]
    observed = classify_layout("rollback", phase, reverse_layout)
    return {"NOT_STARTED": "ROLLBACK_NOT_STARTED",
            "OLD_IN_BACKUP": "DISPLACED_NEW_RETAINED",
            "NEW_PRESENT_OLD_RETAINED": "OLD_RESTORED_NEW_RETAINED",
            "AMBIGUOUS": "AMBIGUOUS"}[observed]


def classify_cancel(record, forward_phase, cancel_phase, snapshots):
    """Model cancellation before the new copy is installed.

    The original old copy must remain or be restored into profile; the new
    copy remains staged. A completed forward move requires reverse modeling.
    No cancellation journal or move is executed.
    """
    require(forward_phase in ("PREPARED", "OLD_MOVED"), "METADATA_CANCEL_FORWARD_PHASE")
    require(cancel_phase in ("PREPARED", "VERIFIED"), "METADATA_CANCEL_PHASE")
    name, labels = _classify_inputs(record, cancel_phase, snapshots)
    observed = classify_layout("cancel-update", cancel_phase, labels)
    result = _receipt("METADATA_CANCEL_MODEL_ONLY", name, cancel_phase,
                      labels, observed)
    return {**result, "forward_phase": forward_phase,
            "forward_journal_preservation": "REQUIRED_NOT_VERIFIED"}
