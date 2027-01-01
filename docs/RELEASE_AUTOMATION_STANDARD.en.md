# Unified GitHub project release standard

[Русский — оригинал](RELEASE_AUTOMATION_STANDARD.md) | **English — translation**

Status: owner approved the semi-automatic standard on 2026-12-09; TESSERA v0.3.2 publication was owner-reported and its immutable metadata verified; see [runbook](RELEASE_AUTOMATION.en.md). AI prepares; owner performs final publication. Applies to all owner projects hosted on GitHub, adapted to each stack and release product. This does not mean every repository already has the workflow.

## Mandatory contract

Ordinary public release preparation requires an annotated `X.Y.99` tag in the target commit's history. The next `X.(Y+1).0` uses the preceding `X.Y.99`; `(X+1).0.0` uses `X.99.99`. Intermediate microtags do not start a release. An explicit manual owner request may select an earlier exact tag. All CI and artifact checks and separate owner publication confirmation remain required.

1. **Explicit release decision.** A verified release intent change in a protected PR, not arbitrary issue/comment text, any push or any tag. Microversions without publication intent remain tags only. Bind a current release to accepted post-merge HEAD and exact tag; bind an earlier release to explicit SHA, tag object and CI run.
2. **Acceptance.** Exact main SHA, workflow identity, push event, required jobs, latest outcome, annotated tag and VERSION match. Refuse missing or ambiguous evidence, changed main/ref or unverified environment. Never weaken branch/tag protection or scanners.
3. **Build.** Separate job/workflow on the verified tag; project-specific build matrix and artifacts. Pinned actions/dependencies, SHA-256, reproducibility where the project supports it, manifest and attestation of exact source-ref/commit and signer. Never execute PR artifacts in a privileged workflow.
4. **Privilege separation.** Read-only gate; actions:write for dispatch only; signing id-token/attestations:write without contents:write; preparation contents/actions/attestations:read with no draft or Release creation. Ordinary CI tagging does not grant release write access to preparation workflow. No new PAT, GitHub App, additional key or secret for releases. Sole owner operation is an approved local command using existing gh auth; Administration: Read for settings GET checked in the same trusted process. Never extract credentials or use CI token. Security settings require separate approval.
5. **Publication.** AI provides verified receipt (repo, version, exact CI/tag/commit, signer/artifact ID, outer/inner digest/size, notes digest, project manifest). Operator read-only by default; writes require explicit owner command for exact tag, never Actions or agent execution. Verify immutable before draft and publication; check exact IDs/bytes, signature, SHA-256, notes, independently download and verify draft. Publish only verified draft ID; confirm immutable=true, release attestation and verify-asset, download and confirm bytes. Repeat published immutable Release is read-only verify; collision/leftover draft BLOCKED, no automatic write retry or deletion. Each project requires its adapter and live acceptance.
6. **Evidence.** Record tag object, source SHA, CI/run/attempt, signer, digest, manifest, release/asset IDs, immutable check and publication outcome. READY/IN_PROGRESS/WAITING/REVIEW/BLOCKED/DEFERRED/DONE are task statuses; RELEASED requires evidence, not VERSION.
7. **Safe execution.** Protected main, one release writer, repository concurrency, no arbitrary shell from inputs, force-push, disabled tests or automatic removal/overwrite. Never substitute a self-signed local file for GitHub attestation. Local Codex only for necessary native checks.

## Project adapters

- TESSERA: deterministic skill ZIP, exact pins, Windows/Linux checks; [runbook](RELEASE_AUTOMATION.en.md).
- Native applications: signed/attested binary distribution and exact native trials; build does not authorize production deployment.
- Web projects: verified source/build artifact, separate deployment gate and production smoke; no automatic VPS, firewall, DNS or secret changes.
- Local-only projects: apply the same local acceptance contract; GitHub publication NOT_APPLICABLE until owner establishes a repository. Never create repositories or publish private projects without separate approval.

## Rollout

TESSERA first: negative tests, exact PR/main CI, actual signing and immutable release. Then one repository at a time through separate PRs with its own version, build, security and permission rules. Do not blindly copy TESSERA workflow names, paths or IDs or transfer evidence across projects. A shared reusable workflow requires an exact reviewed SHA, minimal secret forwarding and separate caller/adapter acceptance. Stricter project gates prevail.
