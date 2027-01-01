# First release file-by-file audit

[Русский — оригинал](RELEASE_AUDIT.md) | **English — translation**

This is the historical release audit for v0.1.0. For the later file-by-file documentation inventory see [Documentation Audit](DOCUMENTATION_AUDIT.en.md).

## Pre-change snapshot

Verified main v0.0.132 (6ca0673fe7929b58ee33fdb2b2502db8169edf66), CI 48112741493 SUCCESS. Intermediate PR #144 head 91293f916946071c730ab38f4e2f23e9f821e2a0 contained 372 blob files, 3,409,885 bytes per Git Trees API, truncated=false. This is metadata inventory, not semantic review of every file.

Findings: stale skill README versions, ambiguous integration readiness claims, former scope conflicting with owner decision, two history scan failures. Documentation and instructions corrected, helper runtime code unchanged. Host timeout raised from 480 to 660 s, job from 20 to 25 minutes; coverage and required checks retained.

## Reproducible verification

`python tools/check_release_inventory.py --repo .` in a trusted checkout reads exact HEAD through Git, verifies every blob OID/size, validates UTF-8, Python AST, JSON; Markdown basic relative inline links checked excluding fenced examples, external URLs and anchors. CI emits AUDIT_FILE per path and AUDIT_SUMMARY with exact commit. Link REVIEW needs manual triage; syntax/identity FAIL blocks CI. Does not execute file contents or write to the repository. Not a substitute for semantic/code review, YAML/Actions audit, scanners or tests. External links not checked by this method.

## Boundaries and remaining checks

- Root documents, catalog, versions, licenses, language pairs, four skill entrypoints, examples and limitations: substantive review of current release.
- Helper code and tests: unchanged runtime scripts retain exact-pin CI evidence only for verified trees; new trees need their own CI. All previous mandatory checks remain.
- G09: 23 HIGH, 0 CRITICAL occurrences at v0.0.132; [SkillSpector](SKILLSPECTOR_REVIEW.en.md), [Tier 1](NVIDIA_TIER1.en.md), [advisories](DEPENDENCY_REVIEW.en.md), [Gitleaks](GITLEAKS_REVIEW.en.md). Raw policy FAIL must not be reported as pass; residual risk of claimed operations needs justification before release.
- Publication: exact tags/trees, CI, attested ZIP, independent verification and immutable release. Native automation deferred without assigning PASS.

Pre-release audit status PARTIAL: new-head full file-by-file CI and link triage pending. Version 0.1.0 not published.

## First automated trial

PR CI 48151486584, catalog job 147779495343, checkout merge SHA 7d81440d6fc1655fcf05e569eced938ae7c75e8f: AUDIT_SUMMARY — 378/378 files, 3,394,084 bytes, Python 178, JSON 7, Markdown 174, other 19; identity PASS, 0 syntax_errors, 0 link_review_files. Anchors, external URLs and semantics are outside this check. Linux and Windows unit suites returned the same single FAIL: Microversion Release SKILL.md 10090 bytes at a limit of <10000. Instruction shortened to 9833 bytes without removing restrictions; new CI mandatory. Former FAIL is not considered fixed until PASS.

## Residual risk review within approved scope

Baseline: main v0.0.132, catalog job 147641940740 CI 48112741493. Raw policy FAIL retained, scanner exit 1 for all four skills, 23 HIGH, 0 CRITICAL occurrences. Classification of prior coordinates, not new scanner output:

| Rule | Count | Scope and residual risk |
| --- | ---: | --- |
| AR3 | 3 | Prohibitions on bypass in INTEGRATION.en.md and CLEANUP_PLAN.en.md, refusal text completion_gate.py:269; not bypass authorization. |
| E2 | 9 | 2 runtime (completion_gate.py:73, release_tag.py:132) enumerate environment names for fail-closed behavior; 7 test occurrences, not production value reads. Unknown Git context is not authorized. |
| PE3 | 9 | Cleanup: 3 runtime protected-name constants/comparisons and 6 test occurrences; read-only metadata, not a guarantee against name disclosure or races. |
| YR4 | 2 | Exact signature agent_skill_prompt_injection_hidden_instructions previously identified: prohibition on bypass and fullmatch line. Gate/hook remain experimental. |

Separate Bandit HIGH B324 — 5: tools/catalog_index.py:204, tools/check_skillspector_wheel.py:46, tools/skill_tree.py:18, tests/test_catalog_index.py:77 and :176. All SHA-1 calls derive Git object IDs with blob/tree header, not password/signature digests; compatibility with Git SHA-1 is required. This is not cryptographic provenance evidence. Independent SHA-256/Sigstore verification of the released ZIP remains mandatory. Nothing suppressed.

8 Semgrep dependency advisory IDs and 73 Gitleaks binary MODULE_ONLY_FALLBACK IDs remain open for upgrades/reachability. Scanners are CI dependencies, not runtime library dependencies. NVIDIA_TIER1/GITLEAKS_REVIEW limits retained; controlled source snapshot, pinned checksums, minimal permissions, Docker read-only/no network for isolated checks. Do not claim NOT_AFFECTED or CVE remediation. Native races and untrusted filesystem outside claimed scope: trusted projects only, no concurrent writers, profile updater or automated cleanup. A blocking risk in claimed scope means BLOCKED. G09 remains PARTIAL pending fresh exact CI and review of all new findings; risk conclusions do not replace verification.

## 0.0.133 acceptance

Main `5e416257c1ae477da1ea6e0b701ad577b4b4fd17`, CI 48159272514 attempt 2 SUCCESS. 378/378 files, 3,400,581 bytes, zero syntax errors or missing basic relative links. Compactness PASS, 1279 test executions per OS; Linux 1276/3 PASS/SKIP, Windows 1267/12. History 2216/44,789,177 bytes, zero findings, parity PASS; scope unchanged. 23 SkillSpector HIGH (same coordinates), 5 Bandit B324, raw policy FAIL, suppression=0. Tag retry PASS, five exact main objects. ZIP membership review: 76 skill Markdown files without missing basic relative links, 28 missing targets in README/UPDATE RU/EN corrected with exact v0.1.0 links without expanding the allowlist; ZIP regression test added. Full semantic file review NOT_VERIFIED; exact 0.1.0 CI and publication pending.
