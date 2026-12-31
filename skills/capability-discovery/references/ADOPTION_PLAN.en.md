# Adoption review plan

[Русский — оригинал](ADOPTION_PLAN.md) | **English — translation**

Optional helper `scripts/adoption_plan.py` reads one UTF-8 JSON document from stdin, up to 64 KiB. It does not access the network, read the project, download or execute external software, or modify files. It prepares only an empty Evidence Core v1 register and separate subject. Use for one candidate and stage, not as a second register or mandatory installer.

Input contains exactly six fields:

| Field | Meaning |
| --- | --- |
| schema_version | Integer 1 |
| stage | EXPERIMENT or INTEGRATION |
| as_of | Supplied observation cutoff UTC, seconds, YYYY-MM-DDTHH:MM:SSZ format |
| baseline_sha256 | SHA-256 of separately retained baseline manifest |
| candidate_sha256 | SHA-256 of separately retained candidate manifest |
| context_sha256 | SHA-256 of separately retained context and criteria contract |

All three digests are nonzero 64 lowercase hexadecimal digits. Manifests must contain exact identities, source/ref/commit/tree and applicable artifact digest, model/harness/OS, limits, authorized scope and independent criteria. Do not hash an arbitrary string instead of actual manifests. The helper verifies neither contents, independence, authority nor existence of these materials.

EXPERIMENT creates nine required scopes: capability_gap, authorized_scope, source_pin, license_review, dependency_review, security_review, compatibility, isolation and recovery_plan. INTEGRATION adds comparative_benefit, integration_tests and rollback_test. No record receives PASS. Record additional project criteria in the existing context contract and Evidence Core; never remove base scopes. Each criterion requires independent observed checks; a scorecard or README is not a substitute. Stage and three digests with base criteria form the subject; its SHA-256 uses compact JSON with sorted keys, ASCII escaping, no spaces or trailing newline. The cutoff affects observation time, not subject identity. Changes to stage, source or context require distinct evidence; do not relabel old records as new CHECK.

Exit 0 PLAN_PREPARED means template prepared; pass the separate register object to existing Evidence Core from Project Audit. Retain the original subject and empty template independently; fill only actual evidence and preserve every FAIL, conflict and omission. Before a decision independently compare the original template, full criterion set, scope, fingerprint, freshness and authenticity. REGISTER_VALIDATED means valid structure, not adoption authority. Exit 2 BLOCKED means invalid input, duplicate key or exceeded limit. Always authorization_granted=false, acceptance=NOT_VERIFIED and execution=NOT_RUN; output contains only supplied digests, fixed fields and empty records. Do not put secrets in manifests or unnecessarily disclose internal digests.

Sources: [GitHub REST rate limits](https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api), [REST best practices](https://docs.github.com/en/rest/using-the-rest-api/best-practices-for-using-the-rest-api), [OpenSSF Scorecard](https://openssf.org/projects/scorecard/), [SLSA v1.2 artifact verification](https://slsa.dev/spec/v1.2/verifying-artifacts). Reuse applicable contracts and signals, not a new scanner or SLSA verifier; no compliance claim.

Targeted Linux fixture: 9/9 PASS, Python 3.13.5, 3.656 s. Additional composition test 6/6 PASS with exact accepted Evidence Core blob f57005206950aa4a4cc19e6ef463ba81b490cb44: for both stages an empty register reports only NOT_VERIFIED; synthetic stale fingerprint reports STALE, and paired PASS/FAIL remains CONFLICTING. Format and negative controls only, not actual external-tool evaluation. Windows, full CI, native, network acquisition and practical CD08 remain open. #166 #183.

## Bind the completed register

Keep the original `adoption_plan.py` output separate from the filled register.
Run `python -B scripts/adoption_binding.py --plan plan.json --register register.json`.
The helper regenerates the plan from its parameters, checks the snapshot,
complete criteria and scopes, and references to every evidence record.
Each record must be referenced once by its matching scope. Unreferenced or misassigned records are rejected to avoid hiding negative results.
Exit 0 means BINDING_VALIDATED only and returns the register SHA-256.
Exit 2 means BLOCKED. Then run the original register through the trusted
Evidence Core, for example `python -B skills/project-audit/scripts/evidence_core.py --register register.json`
from the repository root. Verify source authenticity and authorization separately.
This helper does not evaluate evidence or authorize integration.

## Public GitHub observation

`python -B scripts/github_public.py --repo owner/repository` reads metadata
and one commit/tree for an explicitly named public repository using anonymous
GETs. Add `--ref <branch-tag-or-sha>` to select a ref. A full SHA is checked
against the response. Redirects are rejected. Each response is limited to
1 MiB, the socket timeout is 10 seconds per request, and at most two requests
are made. Respect reset/retry-after without bypassing limits. Exit 2 means
NOT_VERIFIED. Private, deleted or renamed repositories are not confirmed by
this route. It does not inspect repository contents or verify license,
security or authorization.
[Repository metadata](https://docs.github.com/en/rest/repos/repos) ·
[Commits](https://docs.github.com/en/rest/commits/commits) ·
[Rate limits](https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api).

## Prepare an adoption review

Save the trusted Evidence Core JSON output for the same register as
`report.json`. Run `python -B scripts/adoption_review.py --plan plan.json --register register.json --report report.json`.
The helper checks the register hash, criteria, references and direct PASS
records. FAIL, conflict, stale, indirect or missing evidence produces
REVIEW_REQUIRED (exit 2). READY_FOR_REVIEW (exit 0) means ready for human
review only. The helper rejects invalid fields and observations after as_of. Verify the report and sources independently. No result grants
installation or integration authority.

## Live public pilot

The Linux catalog CI runs an opt-in read-only observation of the public
TalonSQU/TESSERA main ref using github_public.py without GitHub credentials.
The log records the observed commit and tree or PUBLIC_PILOT_NOT_VERIFIED
for unavailable network/access/quota. A skipped pilot is not a successful
observation. This covers metadata and one commit only, not licensing,
repository audit, adoption or client activation. Local test runs skip it
unless TESSERA_PUBLIC_PILOT=1 is set explicitly.
