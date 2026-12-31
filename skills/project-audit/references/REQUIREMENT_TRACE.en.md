# Requirement links

[Русский](REQUIREMENT_TRACE.md)

`requirement_trace.trace(register, links)` reuses Evidence Core. Each row contains requirement, implementation, tests, criteria: a requirement ID and three ID lists. Criteria must exist in the register. DECLARED means links were supplied; MISSING indicates a gap. Criterion states including CONFLICTING and STALE are preserved. Implementation and test IDs are not resolved to files; semantics, completeness and execution remain unverified. Do not put secrets in identifiers.

## Reconciliation against a requirement inventory

`python -B skills/project-audit/scripts/requirement_trace.py` reads JSON with
`register`, `links`, and `expected` from stdin. The last field contains a
separate list of unique requirement IDs. The output separates missing links,
incomplete rows, and unexpected IDs. `declared_count` counts only expected
requirements with all three link lists populated. The inventory fingerprint is
independent of ID order.

Exit 0 means reconciliation ran, including any gaps found. Exit 2 means invalid
input. Inventory completeness, link semantics, and test execution remain
NOT_VERIFIED. Keep secrets out of identifiers.

[NASA SWE-052](https://swehb.nasa.gov/spaces/SWEHBVD/pages/102695427/SWE-052%2B-%2BBidirectional%2BTraceability) describes traceability between requirements, design, implementation, and tests in both directions. This check compares supplied IDs only and does not establish matrix completeness.


## Links bound to a requirement revision

Instead of expected, supply baseline, observed and links_baseline_sha256 with
register and links. The first two are maps from ID to SHA-256 of the requirement
text. Use the same text encoding for both. The baseline digest uses JSON with
sorted keys, ASCII escaping and separators comma and colon without spaces. Pin it
when reviewing the links. A mismatch blocks reconciliation. Changed and removed
requirements appear in stale_links, new ones in added_requirements.
current_declared contains only unchanged declared links. Text authenticity and
link semantics require separate verification. Exit 0 can include discovered gaps.

## File byte bindings

`python -B scripts/trace_artifact_bindings.py < input.json` combines requirement revision checks with supplied byte verification. The register, links, baseline, observed and links_baseline_sha256 fields retain their meanings. Add ledger and contents for verify_coverage_bytes.py and artifacts, a mapping from implementation or test IDs to relative inventory paths. The register snapshot fingerprint must match inventory_sha256.

BYTES_MATCH means supplied bytes match the ledger hash. UNMAPPED, NOT_IN_INVENTORY, NOT_REVIEWED and BYTES_MISSING identify gaps. The report omits paths. Semantic linkage, source authenticity, test execution and audit completeness remain unverified. Inventory metadata does not replace content hashes.
