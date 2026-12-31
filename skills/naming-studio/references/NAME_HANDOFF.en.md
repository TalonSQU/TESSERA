# Naming decision handoff

[Русский — оригинал](NAME_HANDOFF.md) | **English — translation**

`python -B scripts/name_handoff.py < handoff.json` reconciles a supplied contract, up to 1 MiB UTF-8. Top-level fields are schema_version (1), target_ref, identity and decision. identity contains display_name, identifiers (platform key to stable ID), language_forms (language tag to name), parent_ref (string or null), and evidence_refs (up to 32 unique references). agent-skill uses the existing portable ID profile. Other IDs are checked as strings only. Language tags use a limited syntax check without registry validation.

For WORKING_NAME, identity_sha256 and approval_ref are null. For APPROVAL_REPORTED, supply a decision reference, at least one evidence reference and the SHA-256 of the exact target_ref and identity. Obtain the fingerprint by first running with WORKING_NAME. The algorithm uses UTF-8 JSON with sorted keys, compact separators and Unicode preserved. Any change to the target or identity requires a new fingerprint and decision. List order matters.

Exit 0 HANDOFF_RECONCILED means only that supplied fields agree. Exit 2 BLOCKED indicates invalid input. Approval authenticity, external availability and authority are unverified. The script does not rename objects, screen collisions or authorize writes. Use [name screening](NAME_SCREEN.en.md) for collisions and separately research external marks. Check authority and dependencies before migration.
