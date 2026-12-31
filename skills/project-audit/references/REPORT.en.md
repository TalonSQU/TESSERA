# Report template

[Русский — оригинал](REPORT.md) | **English — translation**

## R1. Context
Goal, source, snapshot, profile, mode, authorization, limitations, initial and final state.

## R2. Coverage
For each direction: applicability (reason), inspected scope, status (checked/partial/not checked/not applicable), evidence, remaining work. Fully checked directions / applicable directions; partial separately. If denominator unknown do not calculate a percentage. Coverage is not readiness.

## R3. Requirement matrix
ID, source, criterion, implementation, test, evidence, status, confidence, remainder. A test file is not a run result. A component without a trace to the goal warrants investigation, not an automatic defect.

## R4. Findings
ID, priority (P0 critical/blocking, P1 material, P2 improvement), scope, observation, evidence, consequence, confidence, challenge, recommendation, correction criterion. Separate hypotheses and refuted findings.

## R5. Checks and risks
Commands, actual results, skips, environment and snapshot; historical reports separately. Include risks, blockers, unverified areas and owner actions.

## R6. Plan
Task, priority, dependencies, acceptance criterion, access, independent work. Do not invent features. An audit is not a completed fix. Identify release-blocking criteria separately.

If authorized to save separate reports, use Markdown and JSON/JSONL. The bounded renderer is described below.

## Bounded renderer

`python scripts/audit_report.py --format json|markdown` reads up to 2 MiB of JSON from stdin and writes to stdout. Input contains schema_version=1, register following [Evidence Core](EVIDENCE_CORE.en.md), links following [Requirement Trace](REQUIREMENT_TRACE.en.md), coverage as [Coverage Ledger](COVERAGE_LEDGER.en.md) input or null, findings and tasks. The script does not read the target project or save reports.

A finding has id, priority (P0/P1/P2), status (CONFIRMED/HYPOTHESIS/REFUTED), criterion, description and acceptance. CONFIRMED requires FAIL_RECORDED for the criterion. A task has id, finding, depends_on and acceptance. Unknown references, duplicates and cycles block processing. Exit 2 means BLOCKED. Independently assess sources and check quality. Remove secrets and personal data from finding and task text before supplying it.

When coverage is supplied, the register snapshot fingerprint must match the
verified ledger inventory_sha256. A missing or different fingerprint returns
REPORT_SNAPSHOT_MISMATCH. With coverage=null the denominator remains unknown.

JSON retains Evidence Core states and coverage summaries. Markdown explicitly shows an unknown denominator. REPORT_PREPARED confirms input processing only. Actual check execution and audit completeness remain unverified.

An optional `expected_requirements` list adds declared requirement coverage to
JSON and Markdown. Missing, incomplete and unexpected IDs are shown separately.
Without the list the denominator is unknown. This does not verify semantics.
