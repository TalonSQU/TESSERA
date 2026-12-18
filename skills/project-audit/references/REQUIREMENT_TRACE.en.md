# Requirement links

[Русский](REQUIREMENT_TRACE.md)

`requirement_trace.trace(register, links)` reuses Evidence Core. Each row contains requirement, implementation, tests, criteria: a requirement ID and three ID lists. Criteria must exist in the register. DECLARED means links were supplied; MISSING indicates a gap. Criterion states including CONFLICTING and STALE are preserved. Implementation and test IDs are not resolved to files; semantics, completeness and execution remain unverified. Do not put secrets in identifiers.
