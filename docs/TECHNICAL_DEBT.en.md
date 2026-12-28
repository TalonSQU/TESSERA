# TESSERA technical debt register

[Русский — оригинал](TECHNICAL_DEBT.md) | **English — translation**

The table below is the original historical snapshot; the latest reconciliation is appended at the end. Branch and CI state changes: reconcile GitHub API and local Git rather than treating historical snapshots as live. Close records only with a fact, SHA, check and residual limits. Active branches are not abandoned branches. Do not delete work to reach a zero Issues/PR count.

| ID | Priority | Debt and closure criterion | Snapshot state |
|---|---|---|---|
| TD01 | P0 | PR #67 FULL_TIER1_SCANNER_VERSION:bandit: verify tests-only runtime coverage in live CI; no threshold reduction | CI_FAILED, correction a2d4b25f04ecc277d646e673b8c09189fad20914 sent |
| TD02 | P0 | Independent skill tag: its VERSION, exact annotated commit, remote/report/preflight, legacy compatibility | IN_PROGRESS, t16-skill-tag-inspection |
| TD03 | P0 | Ruleset refs/tags/v* does not cover namespaced skill tags; agree on extension and verify without destroying published tags | OPEN |
| TD04 | P0 | CI bottleneck: 488/943 s and 345/700 s history; split independent jobs, fail-closed required aggregate, measure wall-clock and runner-minutes | OPEN |
| TD05 | P0 | T12: Semgrep host isolation, advisory applicability (mcp, opentelemetry-api, wcmatch), Go reachability, TOCTOU/junction, output/resource bounds; close specific risks with evidence | PARTIAL |
| TD06 | P0 | T03–T05/T13: actual Microversion Release installation, discovery and enforcement in Codex/Harness; local OS and multi-agent behavior | NOT_VERIFIED |
| TD07 | P1 | Sync roadmap with T09/T10: pin/update and ZIP partly verified; distinguish local checks from actual host | OPEN |
| TD08 | P1 | Project Audit level I: PR #67 and E01–E20; separate Inventory Engine candidate, integration and Windows check | PARTIAL |
| TD09 | P1 | Repository Workflow: approved methodology, local planner, actual evals, portability, bootstrap | PARTIAL |
| TD10 | P1 | Late version assignment, DAG, resource isolation, base update and revalidation without force-push; live GitHub parallel branch trial | PARTIAL |
| TD11 | P1 | T17: independent releases, current artifact-specific attestation, safe update/rollback; Git tag is not GitHub Release | OPEN |
| TD12 | P1 | Runner: time/output/descendant bounds, error classification, no ordinary successful tests blocks PASS; Windows regression | PARTIAL |

## Hygiene each cycle
Check open Issues separately from PRs, branches and worktrees, active tasks/dependencies, failed/cancelled/stale checks, missing tags, docs, TODOs/duplication, dependencies and risks. For each finding record source/priority/criterion; do not duplicate. Correction → relevant check → evidence → close original record. Owner action means WAIT_OWNER while independent work continues. After squash do not declare a branch redundant by ancestry alone; verify accepted diff/PR and local data. Remove only authorized merged branches, without force. Do not hide debt or close it formally. See [ROADMAP](ROADMAP.en.md), [parallel work](PARALLEL_WORKFLOW.en.md).

## Status review of 25 November 2026 — second snapshot

- main v0.0.67, SHA 9700c0f0a2dab9180cbb442538541242dcb5d5d7, PR #67 merged; PR CI 45576826805 PASS, main CI 45579382735 IN_PROGRESS, v0.0.67 tag absent. Last fully verified catalog v0.0.66.
- TD01: Bandit correction verified by PR CI 45576826805 and merged; main check still in progress. Do not retry resolved failure 45573171262 without reason; historical FAIL remains evidence, not an active run.
- TD04: [PR #68](https://github.com/TalonSQU/TESSERA/pull/68), SHA 1fa59f822ced9da2250a3e014b3dad32ad294b13, CI 45580026868 PASS. catalog_checks 366 s, history_checks 425 s, aggregate validate 4 s. Group start 08:51:50Z to validate completion 08:59:01Z — 431 s. Prior PR #66 700 s; observed reduction (700−431)/700=38.4%. Different snapshots, not a controlled comparison. Merge awaits exact v0.0.67 tag; sustained speedup NOT_VERIFIED.
- TD02: independent preflight, report, remote and four additional regressions — commit ec114cebfd0d616bea080f788bc0c7f6a9c3ca27 on t16-skill-tag-inspection; tests of that exact commit not run. Independent tag publication and protection remain open.
- TD08: Inventory Engine, 17/17 Linux unit tests; four Git blobs match locally tested bytes; commit 47f590f84780e0d3d274c703c4d19dff555c95d0 on project-audit-inventory. Version assignment and integration pending.
- TD09: Repository Workflow 13/13 local planner tests; Git blobs match, full CI and agent acceptance open.
- Zero ordinary open Issues; one open PR #68; main plus ci-parallel-history, repository-workflow-level-i, t16-skill-tag-inspection, project-audit-inventory. Merged project-audit-level-i absent. Do not delete four work branches before completion; reconcile live state again.

Rule: retain closed or corrected historical CI. Do not delete workflow runs, logs, artifacts or Issues for cosmetic metrics. Cancel only demonstrably obsolete unfinished checks with permission and without breaking the gate; never cancel unique main/release checks.

## Third snapshot — 25 November 2026

TD01: COMPLETE in scoped CI — corrected PR #67 and main v0.0.67 CI 45579382735 PASS, exact tag d4697fa65ca77a687d8dea66e80a71089303b961 points directly to 9700c0f0a2dab9180cbb442538541242dcb5d5d7. TD04: PR #68 PASS and merged as a8d54510b06d47da2b0d872cb067caee99ad598d; main CI and tag pending, repeat timing required. TD08: audit level I accepted in catalog, independent release/runtime not verified; inventory branch pending. TD09: candidate integrated for PR checks, not yet accepted. Historical observations above retained as evidence, not current state.

## Fourth snapshot — 25 November 2026

TD04: main v0.0.68 CI 45582720006 PASS; exact annotated tag 561e32bedd42fb520997d2e7af13f8add77d8b34 → a8d54510b06d47da2b0d872cb067caee99ad598d. Both groups and validate passed. Group start 09:09:31Z to validate completion 09:18:46Z — 555 s, compared with 1004 s main v0.0.67 (08:47:33Z–09:04:17Z). Observed reduction 44.7%, not a controlled benchmark. CI split accepted; further optimization and p50/p95 remain open.

TD09: PR #69 CI 45583029569 PASS, accepted into main 7fd8f698f818cbfabd7986d7c5e536d711f158b7. Repository Workflow 0.0.1 in catalog; main v0.0.69 CI and tag pending, actual activation and independent release NOT_VERIFIED.

TD02: v0.0.70 candidate includes independent inspect/preflight/remote/report, separate Microversion Release plan; tests for these changes still require CI. TD03 WAIT_OWNER: existing Ruleset does not cover one-level skill tags; procedure in VERSIONING. TD12: 13/13 Linux runner tests (three new), tested Git blobs 935a7321f10adf7de28092594be715978fbac4a4 and f790e0e31943d886687ac164b6277b3f59f7f7af; immediate process timeout, independent skills continue. Descendants, output volume and Windows remain open. TD08: Inventory Engine 0.0.2 on separate work branch, next integration slot after this candidate is verified.

## Fifth snapshot — 25 November 2026

TD09: main v0.0.69 CI 45584865396 PASS, exact annotated tag fec4f7059312009388c1322b42a31a558f2cc981 → 7fd8f698f818cbfabd7986d7c5e536d711f158b7. Repository Workflow source accepted; actual agent trials and independent release open. TD02/TD12: PR #70 CI 45585153819 PASS, accepted as 5787940fdc50122707a4456a232e2c37023eaed3; main v0.0.70 CI and tag pending. TD08: v0.0.71 / Project Audit 0.0.2 candidate, inventory 17/17 locally, separate local plan; Git Inspector candidate 13/13 locally, not included. TD03 WAIT_OWNER unchanged. TD04: main v0.0.69 through validate 625 s (09:23:03Z–09:33:28Z), catalog 621 s, history 401 s; snapshots, queues and catalog expansion affect timings. Catalog is now the longer job in this run; choose optimizations based on step timings. Do not reduce coverage.

## Sixth snapshot — 25 November 2026

TD02/TD12: main v0.0.70 CI 45586815303 PASS, exact annotated tag 4a2f4046ffdbd01fb848f7ced14627db183a7495 → 5787940fdc50122707a4456a232e2c37023eaed3. Independent preflight/remote/report and immediate-process timeout accepted and CI-verified; independent publication, descendants, output and Windows remain open. TD08: PR #71 CI 45587061192 PASS, merge 0983994f1fb21b79b8592351d6308c4acdc1ce13, Project Audit 0.0.2 in main; main CI and tag pending. Git Inspector remains a separate candidate. TD03: API Ruleset 27932769 still active, include refs/tags/v*, no bypass/exclusions; owner must add */v* to Target tags, leave Restrict creations off, retain existing restrictions. TD04: v0.0.70 main 634 s through validate (09:35:19–09:45:53 UTC), PR #71 591 s (09:36:52–09:46:43 UTC). v0.0.72 candidate moves four source/path checks into a third job; actual result not measured yet. Retain historical CI.

## Seventh snapshot — 25 November 2026

TD03: COMPLETE (configuration); API Ruleset 27932769 updated 13:22:56 +03:00, active, refs/tags/v* and refs/tags/*/v*, empty exclusions/bypass, deletion/non_fast_forward/update retained; creation unrestricted. No destructive tests on actual tags. TD02/T16: automatic publication candidate, local 13/13 (1.486 s) on disposable Git/bare remote; four historical sources verified, live GitHub publication pending. TD08: v0.0.71 CI 45589558047 PASS, exact tag 5979332e6eb1f107c61f2dd3c4684335df95c3d6 → 0983994f1fb21b79b8592351d6308c4acdc1ce13; inventory accepted, Git Inspector ready on separate branch. TD04: PR #72 CI 45589799232 PASS, merge fab2aadb3d293f6d52ac457ea8097d52459a0623; 579 s through validate, catalog 297 s, history 575 s, source 244 s. Main v0.0.71 589 s; observed improvement only 10 s on different snapshots, runner-minutes may rise, sustained benefit NOT_VERIFIED. Main v0.0.72 and tag pending.

## Eighth snapshot (recovery) — 25 November 2026

TD02 BLOCKED: main v0.0.73 run 45597537888, attempts 1 and 2, validate PASS, exact catalog tag 7887314fad80eac721ae83daf813d15d86c431a9 → cd37acd7d17797a8849073a58f01d3caf16dadb5, publish skill tags FAIL SKILL_TAG_GIT_FAILED; 0 independent refs. Jobs 139152988127 and 139153843655. Cause NOT_VERIFIED, do not claim GitHub lacks atomic support. Retried once; no further unchanged retries. v0.0.74 candidate: 19/19 (13+6) Linux, safe diagnostics, atomic probe and controlled sequential fallback; live GitHub requires full CI. TD03 configuration COMPLETE unchanged. TD08: Git Inspector PR #74 CI 45597789543 PASS, not merged, branch preserved 6008b86a75e174fe6f5b33913ac63bee5b76d2a6, version released for narrow repair; Evidence Core separate branch project-audit-evidence-core 48ad1278629a0be5ea824dfb7a9e068b7e7c045c, 15/15 Linux, excluded. TD09: Repository Workflow 0.0.2 candidate e1b448a51253b3b151f38d1414bb493491bbdd91, 17/17 local. No ordinary merges until publication recovery; only narrow recovery PR with full CI, protection unchanged and previous exact catalog tag verified. TD04: v0.0.72 main 455 s through validate vs 589 s v0.0.71, observed 22.8% reduction on different snapshots; history bottleneck. Retain failed-run history.

**v0.0.74 review:** PR #75 CI PASS, main ddab826e5a17641e0f475ecc63193f412065e28e, run 45603880522 validate and annotated catalog tag PASS; independent refs absent, publish FAIL `PUSH:1:UNCLASSIFIED`. TD02/T16 BLOCKED; v0.0.75 candidate selects sequential creation in advance, 23/23 Linux; full PR/main CI and four exact refs required. TD03 unchanged. Ordinary PRs await recovery; isolated development and practical pilot continue. See [VERSIONING](VERSIONING.en.md).

**25 November 2026 — Windows checks and client acceptance.** Main v0.0.75 `115f79daae5886606261cb59c4d5ab2fd045f173`, run 45610045044: all required checks PASS, exact catalog tag `8dfc6a1ec587c3bea4ee16a6e120b16a186cc420`; first historical skill tag REMOTE_REJECTED even sequentially. T16/TD02 BLOCKED; no weakening protections, ordinary merges await recovery. Windows: [plan](WINDOWS_TESTING.en.md), #74 candidate includes native Python 3.14 job and #80 fix; full candidate acceptance NOT_VERIFIED. Owner report: Codex 3/3 installs pinned to v0.0.74, Microversion Release 38/38, Repository Workflow 13/13, Project Audit FAIL (#80); actual agent discovery and use unconfirmed. TD17 [#81](https://github.com/TalonSQU/TESSERA/issues/81) — inherited Git context. #76–#78 remain open. Pilot documentation in a separate branch.

## Ninth snapshot — 25 November 2026

TD02/T16: independent tag publication is restored. Four historical tags were confirmed annotated and pointed to their expected source commits; main v0.0.76, run 45645609722 and the root tag were verified. #83 is closed. PR #74 was accepted and its branch deleted. Local Windows acceptance: 715 PASS, 7 platform skips; the full main CI Windows job succeeded. #80 and #82 can be closed with the evidence already recorded.

TD13/#76 PARTIAL: the wheel and official source were checked without installation or execution; the new CI preflight is on a separate working branch and awaits PR verification. TD14/#77: the Security Policy Verdict criterion in the initial task was attested by the owner, but the exact report for the accepted main SHA still needs independent verification before closure. TD15/#78: this snapshot synchronizes the documentation; close after the update is accepted. TD17/#81 remains open: this local invocation inherits 22 GIT_* variables, which makes the full suite outside a cleaned child process return GIT_CONTEXT_UNSAFE and causes errors in fixture Git repositories; the user's global environment was not changed. Historical failed runs remain preserved.


## Current status — 25 November 2026

- Catalog: local and GitHub `main` matched at version `0.0.79`, SHA `a2a6af6b66e9cd6e5b28ccb227245f3a13389098`; run 45663571704 SUCCESS, annotated `v0.0.79` and `repository-workflow/v0.0.2` point to the exact commit. PR #86 merged as `a2a6af6`.
- TD02/T16: historical independent refs and commits were restored and reconciled; issue #83 is closed. TD13/#76 closed within its stated scope after the pre-install wheel gate, full CI and installation of the same locally verified wheel; provenance for future wheels is not implied. TD14/#77 closed against the exact main SHA, full CI and Security Policy Verdict PASS without lowering the threshold.
- TD15/#78 remains open until this bilingual update is accepted. TD17/#81 remains open: the local post-run `release_report.py --verify-ci` for run 45663571704 rejected the inherited context with `GIT_CONTEXT_UNSAFE`; environment variables and global configuration were not changed. Isolated Codex CLI rejected a downgrade, but file reads were blocked by policy; actual activation and enforcement/update/rollback remain NOT_VERIFIED.
- Repository Workflow planner 0.0.2 was accepted with catalog 0.0.79: focused Windows tests 17/17, full CI and exact tags were confirmed. Codex/Harness acceptance, T13, T20.02 and public skill activation remain separate items.

### v0.0.80 and PR #88 reconciliation — 25 November 2026

Main `6b9b4487f4d5938a179400de0a59dceb4f015c5b`, annotated v0.0.80 `8a9766b07a0c2f40d34b14fdccbd532e9a37d3d7`, CI 45669705980 SUCCESS; API confirms eight independent annotated tags. #76/#77/#80/#82/#83 closed; #78 (reconciliation) and #81 (actual Codex Git context) open. PR #88 base .80, previous head 70435dafe139ec46eaac19e01a499e77fbb5a030, run 45672953421 FAIL only history gate (HISTORY_TIMEOUT); Windows, source and catalog SUCCESS. TD04: bounded host deadline raised 300→480 s, checks before/after blob and final inventory; all coverage checks and container parity retained, CI still required. Do not delete old work branches without verifying equivalence to accepted changes. Actual agent pilot remains NOT_VERIFIED; no installed profile changed during this review.

## Reconciliation 26 November 2026 — verified v0.0.81 and TD17 candidate

Main v0.0.81, commit `2a72e24fd054fc66f33d060be12cccd764207c05`, CI 45768407720 SUCCESS (six jobs), annotated tag object `8aa872d87b04b41a8337636c421763ee080efdd8` points to that commit. PR #88 merged; its head branch was automatically deleted. Local synchronization in this session NOT_VERIFIED.

TD17/#81 PARTIAL: candidate Microversion Release 0.0.3 adds name-only diagnostics and rejection of orphaned indexed variables without modifying the environment. Isolated extracted-logic check 6/6 PASS; full candidate tests and actual Codex remain open. TD15/#78 PARTIAL: main table and pilot accepted, but individual README/roadmap historical or stale status text still requires reconciliation. TD04: v0.0.81 main CI PASS, 480 s deadline accepted; sustained acceleration unproven. See [research](RESEARCH_REGISTER.en.md).

## Reconciliation 26 November 2026 — accepted v0.0.82, DELTA candidate

Main v0.0.82 `10ad9905ef2e51e00f2a04723a94cf6b9f78522e`, CI 45773757137 SUCCESS 6/6, exact annotated v0.0.82 `ee7ae8047b6d6d085d7d9beb481eadc83ed5ea4c` and microversion-release/v0.0.3 `646f9cfbfb3370bdc4ec804475ba203532e215ee` point to that commit. PR #89 merged, head deleted. TD17/#81: diagnostics accepted, least-privilege invocation and actual Codex NOT_VERIFIED. TD15/#78: reconciled Project Audit README/roadmap and stale statuses, refreshed pilot pin; close after CI and exact tag of this change. Project Audit level IV PARTIAL: DELTA planner candidate 0.0.5, 14/14 isolated Linux tests; no automatic evidence reuse, graph collection or persistence. TD04: separate candidate with synthetic scanner/real Git test, full CI required. Local sync not verified; client acceptance P0.

## Reconciliation 26 November 2026 — accepted v0.0.83 and 0.1.0 preparation

Main CI 45778355203 SUCCESS 6/6, d830dc03c2c6575f69ae45a00fd6f7f22ef4feb4, exact v0.0.83 efc73a7313c0ec7ac0715abc5e512fae482e2b67 / project-audit/v0.0.5 b0b5fa73b64f87022520ca3f447616fa9b408e00. #78 closed by owner, release condition verified. #81 OPEN. New candidate fixes required CI profile selection from observed jobs, isolated model 8/8 PASS; full CI required. [0.1.0 criteria](RELEASE_0_1_0.en.md). TD04/RW05 independent candidates not accepted; branches and local worktrees require review. Do not weaken gates.

## Reconciliation 26 November 2026 — approved 0.1.0 scope

v0.0.84 accepted: df8116f35fdfe2ccb7ee4a4316053455c407d3e9, CI 45834594641 SUCCESS 6/6, exact annotated tag object 7a1d8d334612fe6c8b60c63ecb4b73a75a763c08. Ruleset 27932550 squash only. Owner approved three basic skills, mandatory enforcement and GitHub Immutable Release with attested ZIP. T13/G06 PARTIAL: Microversion Release 0.0.4 Completion Gate/Guarded Run candidate, 26/26 Linux PASS, actual host/Windows NOT_VERIFIED. #81 OPEN; outer control mandatory, no sandbox weakening. [G01–G12](RELEASE_0_1_0.en.md). TD04/RW05 separate candidates; immutability still needs owner verification.

## Actual owner pre-release trial — 26 November 2026

Source: owner-supplied Codex report (OWNER_REPORTED, not independently reproduced by remote CI). v0.0.84, main df8116f35fdfe2ccb7ee4a4316053455c407d3e9, clean checkout, 94/94 tag refs match, 6 clean worktrees. Git 2.52.0.windows.1, Python 3.14.3, gh 2.105.0, Codex CLI 0.166.0, Desktop runtime 26.1123.915.0. Harness CLI/installation not found — NOT_VERIFIED, not proof of absence. Both separate test directories: gh skill install/list confirmed 3/3 exact pins (Microversion Release 0.0.3, Project Audit 0.0.5, Repository Workflow 0.0.2); G03 partially accepted for placement and pin, activation/update/rollback not accepted. Codex GUI geometry unavailable, no prompts sent. Unit suites under inherited context: Microversion 42 (20 PASS, 3 FAIL, 19 ERROR); Audit 75 (61 PASS, 13 ERROR, 1 SKIP); Workflow 17/17 PASS. Individual errors NOT_DIAGNOSED; clean CI PASS does not transfer to clients. next_version CLI .99→.100 and .99→0.1.0 PASS; release_tag context exit 1 GIT_CONTEXT_UNSAFE / Git NOT_EXECUTED. P02–P08, E/RW client scenarios not accepted, #81 OPEN. First diagnose exact errors and availability of trusted invocation, then full client tests after published pins. Never strip inherited configuration or expand permissions. Preserve branches with unique commits and occupied worktrees; deletion not verified. Do not publish local paths.

## Reconciliation 26 November 2026 — #92 accepted, next guard candidate

PR #92, exact head 5e770ebf66af9d2758b9df026229794e2932c15b, run 45852127083: all five mandatory PR jobs PASS. Squash commit feaa3d211221ef0301edf45571f312d2637b0341; main run 45859420735 still needs verification and two exact annotated tags. SkillSpector 26/26 Microversion Release files fully inspected, 100%; integrated Tier 1 execution PASS, policy verdict Microversion FAIL (11 HIGH, 24 MEDIUM, 0 CRITICAL), Audit FAIL (1 HIGH — aggregate risk gate, direct 55, 0 direct HIGH), Workflow PASS (0 HIGH, direct risk 30). G09 OPEN: execution PASS is not findings remediation, no suppression. Owner reported Node 24.18.0 / npm 12.0.2; npm manifest @deepseek-ai/dsh 0.2.2-rc.5 requires Node >=24.9.0. Actual Harness not launched. GET immutable-releases returned enabled:false, enforced_by_owner:false — G12 BLOCKED pending enable and repeated verification. G06 Microversion 0.0.5 candidate requires exact --expected-version; 4 new test methods. G07 Audit 0.0.6 protects mutating fixture setup, likewise Microversion; 2 regression methods total. New isolated fixtures pass only explicit allowlist. All new tests require CI; actual client acceptance #81 open. TD04/RW05 separate candidates; preserve occupied branches/worktrees.

## Reconciliation 2026-11-27 — T21 / hygiene

v0.0.89 exact annotated tag and main CI 45994903581 6/6 PASS; #96 merged and head branch deleted. #81 OPEN. Four older branches retained pending worktree occupancy and unique-change checks. Exact main tree efece8ad28fa6e5968d57c41ce68be195e932324: 284 blobs, 2342141 logical bytes, zero matches for reviewed generated path/extension patterns; GitHub metadata size 1571 KB (approximate). Signed v0.0.21 artifact, run 45348928593: 31244 bytes, unexpired, preserve evidence. Full remote cache/artifact inventory unavailable via current API; local filesystem NOT_VERIFIED; no deletion claimed. T21: Project Cleanup 0.0.1, Linux 18/18 PASS, PC02–PC05 automation and PC06 real clients open. Source catalog 1 MiB budget/generated-file test added, CI pending. Keep #81, G09 HIGH triage, RW05 and 0.1.0 publication open until evidenced.

PR #97 original head 1580f00ffa8c21ac3ea4e4c1ed0f01c58a2c8f01: Linux 18/18 skill tests, Windows 17 PASS + FIFO SKIP; 754 catalog tests on both hosts (3 Linux / 7 Windows skips). Direct SkillSpector 2.13.7 complete 16/16 Project Cleanup files, PE3 HIGH at inventory.py:68 and test_inventory.py:50 (name matching and synthetic protection test, not content read); Tier1 policy FAIL, no suppression. Upstream issue #1144 documents similar literal matches, not a proof of this case. Manual review identified incomplete protected-name hints and project/profile scope checks; candidate fixes both and adds no-content-open tests. Renewed CI required, keep G09 open.

## 2026-11-27 — verified 0.0.90 and RW05

#97 merged; head automatically deleted. Main CI 46001257853 6/6 PASS, v0.0.90 (tag object f99ebf210202d3b45bb5f716a3686e832d141abe) and project-cleanup/v0.0.1 (a6738e0a0edde3d5703f5060d06cbae81b77686e) → 79f369b6f817976c2d0b1f026ed86f00be045860. 302 blobs, 2428106 logical bytes. Latest PR direct SkillSpector 16/16 Project Cleanup, PE3 HIGH 9 (inventory.py:21 ×2, :86; test_inventory.py:50, :55 ×3, :56 ×2), risk 98, integrated security FAIL 9 HIGH/0 CRITICAL. Coordinates reviewed as protected-name matching and fixture literals; inventory does not read contents, exclusions hardened, no-content-open test PASS. No suppression, no full security-review claim; G09 OPEN. RW05 preserved on its existing branch, 21/21 Linux, native CI required. Three other old branches: pilot docs partly superseded; audit code/test 2/4 equal; planner code/test/config/version 4/12 equal — docs require reconciliation; local occupancy UNKNOWN, no deletion. PC02 separate new candidate 8e55f2b, 19/19 Linux, no deletion. #81 OPEN. Verify PR-only concurrency separately, never cancel main/tag jobs.

## 2026-11-27 — v0.0.91 accepted, PC02

PR #98 closed, branch deleted, main CI 46006227100 6/6 PASS, both exact annotated tags. RW05 native Linux 41/41 PASS, Windows 40 PASS + FIFO SKIP; actual occupancy NOT_VERIFIED. G09: 18 HIGH, 0 CRITICAL occurrences, new Workflow E2 on fixture Git variable name check; raw policy FAIL retained. PC02 candidate 0.0.2, 28/28 Linux PASS, exact source 38128cd58959db5cc4d09c18a45b9b87806383fa, tests de6eeded6e23814e1f8c405f519742b13fd1bd98. No deletion authority. TD04 new cap risk: PR #98 1642/2048 distinct blobs, 406 reserve, container parity PASS 274.9 s; optimize after separate verification. G01–G12 + PC01–PC06 see [current matrix](RELEASE_0_1_0.en.md). #81 OPEN.

## 2026-11-27 — current 0.0.92 / TD17 review

Main 0.0.92 7ace18df60412f98cc84835a6ad81d4c36414683, CI 46019956070 6/6 PASS; annotated catalog tag 4545d85dfc5e9336423f72c3729eb748603d6d14 and project-cleanup/v0.0.2 96626f96dd73d40e72f813502e5412b0ad6ebfd2 → exact main. PC02 native CI Linux 49/49 PASS for full skill, Windows 47 PASS + 2 FIFO SKIP, actual sparse/staged fixtures PASS; execution/recovery/client NOT_VERIFIED. G09: 20 HIGH (7+1+1+11), 0 CRITICAL occurrences, raw policies FAIL; new Cleanup AR3 in negative safety wording and E2 in names-only fixture guard, exact underlying YR4 unresolved. TD17 candidate 0.0.7: four focused isolated Linux probes PASS on exact release_tag.py, three new regression methods, full CI and Codex not accepted. #81 OPEN. Fixed pin table/PowerShell drift; guard checks all four RU/EN mappings. Main history 1651/2048 distinct blobs, 26511012 bytes, container parity PASS 457.05 s, zero findings; separate TD04 batch candidate 09c47faefc643f9deb1b2cb4b0d618f404376f13. 0.1.0 BLOCKED until actual G01–G12 + PC01–PC06. Do not remove historical branches or real worktrees without evidence.

## 2026-11-27 — actual one-link pilot and mandatory UP01

Owner supplied Codex/Harness reports and Harness JSONL. Both user profiles reported current contents of four skills at catalog v0.0.92 (7ace18df60412f98cc84835a6ad81d4c36414683); GitHub independently confirms trees Microversion 0.0.6 12aebcae998b098a1e7d3c5f1fadd8bcd2b096e7, Audit 0.0.6 50d3f3dee94f1ceff9df343ef34689caf99ca184, Cleanup 0.0.2 cb41049a3ff565ae3f2fb7e5582837cc620c1477, Workflow 0.0.3 747474aff7e872c31285c1053f59eabd652fe9be. Installed bytes/backup owner-reported, not independent profile access. Codex used named --unpin --all and some main installs; local-edit preservation unproved. gh metadata or up-to-date is insufficient; actual Codex automatic invocation NOT_VERIFIED. Harness rc.1: log 687 records, 1 completed turn seq 11–685, 1661.002 s (27m41s), 41 steps, 43 top-level tool calls, 113 nested dispatches, 85 pwsh, 16 model retries (14 TIMEOUT, 2 TRANSPORT). Successful native skill loads seq 567/569/571/572 including Cleanup; catalog suite 754=747 PASS+7 SKIP; per-skill tests and actual bytes in report. Session mode changed workspace-write→danger-full-access before turn, least-privilege NOT_VERIFIED; do not recommend that as an update method. One user scope may be shared between clients; independence of the two installs NOT_VERIFIED. Do not publish raw session or local paths.

UP01 — mandatory separate 0.1.0 acceptance: one short link-only request, no history/full unit suite, fresh clients in naturally authorized context, exact pins, repeated no-op, missing skill, old pin, local edit, unrelated same-name skill, network/permission failure and recovery. Goal: minimal request and short report; measure elapsed, API calls, tool calls, retries, actual discovery, bytes and preservation, no invented fixed SLA. Proposed CATALOG.json + UPDATE.en.md + read-only catalog_index.py: exact source 6531e6790398b8dbb7554206f98f08b0754b5f61, tests fcb5def96289ebfd2f45fefd7c20d2d7f7e87323, index 258e8b62e57628e20c239dfc7685907f49e46377. 10/10 isolated Linux tests PASS (0.006 s, mocked API and temporary minimal source tree); all three blob SHAs match, separate remote source check of four VERSION files PASS. Not live API acceptance or production updater. After tag publication test actual resolver via official gh and exact skill trees, then staged per-skill updater/recovery in disposable native Windows/Linux; do not use CI swap on a working profile. G03/G04/G05 remain PARTIAL; G06–G09, PC03–PC06, G10/G12 open.

## 2026-11-27 — UP01: addressed and catalog-wide operations

Owner explicitly required install/update of one, several and all skills. Four modes: install + --skill, update + repeatable --skill, install + --all, update + --all. Install does not replace differing existing trees; update adds missing only in the selection, skips identical, replaces outdated only after proven preservation, downgrade separately agreed. Unselected skills are not read by resolver (except common catalog schema), modified or removed. Unknown/duplicate/mixed/empty selection BLOCKED, missing catalog no fallback. 15/15 exact Linux isolated mocked API tests 0.009 s; source blob 5d394edb79bc7fee76502cadfc93cd123e752068, tests 8c821cbb1fdf5250ed72787b91a1ddada9aaf47b. Native/live API, production profile updater, actual client no-op/rollback and inclusion of CATALOG/UPDATE/resolver in attested ZIP open. UP01 not accepted. 0.0.93 main exact SHA 168ccae683e92ed13fba141c6654201765cb2e3a, CI 46033970329 6/6 PASS, tags 43632297d99f515ade8251868a5255561b5d1db1 / b2659b8a68433eaa56d0edaaeda1de3d0faf72a5. Microversion 0.0.7 Windows 81/81, root Windows 749 PASS+7 SKIP; G09 20 HIGH/0 CRITICAL occurrences, all four raw FAIL, no suppression. Main history 1629/2048 distinct blobs, 25838171 bytes, 434.49 s container parity PASS, zero findings in scope. Separate TD04 candidate remains; #81 OPEN. 0.1.0 BLOCKED until G01–G12, PC01–PC06 and UP01.

## 2026-11-27 — restore release gate after 0.0.94

PR #101 exact 23311503daf73bdee2430a14127a0167bcb60171 CI 46038347655 5/5 PASS; squash 346a28001263dffe09920f96821a2170de68a4be. Main CI 46042052275 Windows job 140651970098 FAIL: Project Cleanup test_git_marker_changed_during_plan, 49 executions = 46 PASS + 1 FAIL + 2 FIFO SKIP. 0.0.94 not accepted; never create a retrospective tag. Stable verified baseline v0.0.93. UP01 code in main but latest tagged index still absent. Candidate 0.0.95 / Cleanup 0.0.3: actual marker substitution without clock assumption, separate mtime injection, disappeared marker, zero inode/hardlink refusal, repeated ordinary-root check. No skipped Windows test or removed safety checks. TD04 batch reads exact source 4cfe6f756f79daa90082f288d63a3cfca1c36cde and tests 760ae6ce2b4eea1824964f23cec5c2923e1e81e5; unchanged caps, digest, host/container parity. Linux/Windows/full history CI pending. UP02 profile-plan separate unpublished branch. G09/#81/UP01/PC03–PC06 remain open; 0.1.0 BLOCKED.

PR #102 initial run 46042915262: native skill tests failed with NameError: base was no longer bound at metadata(root, parts, base) after the marker refactor. Keep the original root stat object from root_marker and derive its identity from that same observation; no weakening of checks. Renewed full CI required; initial run not accepted.

## 0.0.95 reconciliation and UP02 candidate 0.0.96

main 0.0.95 b179d71f091083916a88067a895c85c6539bc480, CI 46053357417 6/6 PASS, annotated catalog and Cleanup tags 672f08ad6ae306f74410f4a6c62e813be89cb87f / c33bd2fe15aba1aeb35dadc80390820338720376, all four independent skill trees match. UP02 adds read-only profile_plan and skill_tree, 25/25 Linux per branch report; native/full CI not yet verified. See [profile plan](PROFILE_UPDATE_PLAN.en.md). UP01/UP02 remain PARTIAL: live resolver, gh metadata, journal, safe replacement and rollback, packaging and client acceptance remain open. #81/G09/PC03–PC06 and 0.1.0 remain open.

## Update tools in the source ZIP (0.0.97 candidate)

Starting at 0.0.97 the ZIP contract requires CATALOG.json, both UPDATE and profile-plan documents, and the three read-only UP01/UP02 tools. Verification rejects missing/extra files and inconsistent catalog versions even with a recomputed manifest. Older ZIPs retain their legacy contract. The ZIP remains a runtime subset: skill tests are excluded, so it is not a raw Git tree or staging for skill_tree.py. Use verifier code from an independently trusted checkout, never execute code from an unverified ZIP. Attestation, live resolver, gh metadata, apply and rollback remain separate open tasks.

## Verify gh staging metadata (0.0.98 candidate)

0.0.97 main 4f0e5ec0175e42bf67afceef3360497d1261d140, CI 46062411446 SUCCESS, annotated tag object 726389b4f834b243413ab84ef36d9379bbd1684d.

UP02.02: read-only gh_stage binds supplied raw Git tree to installed staging and checks the exact five github-* metadata fields, original frontmatter fields, body, other file bytes, modes and stage fingerprint. Narrow YAML subset (plain/simple quoted scalars and >- without complex constructs); unsupported forms BLOCKED. Actual gh serialization, lockfile, live refs, apply authorization, atomicity and rollback NOT_VERIFIED. From 0.0.98 the tool is required in ZIP; 0.0.97 remains compatible. Ten fixture tests and package gate; native/full CI pending.

## Read-only recovery classification (0.0.99)

PR #105 CI 46065687896 PASS, squash b94fd6855f2a32179f6804cd8e562f7f5ca1f2f4; main CI/tag pending.

UP02.03: read-only single-skill recovery classifier. Compares a bounded strict journal with actual profile/stage/backup fingerprints, requires disjoint ordinary same-volume roots and rechecks observed identities. Distinguishes NOT_STARTED, OLD_IN_BACKUP, NEW_PRESENT, NEW_PRESENT_OLD_RETAINED; ambiguity and phase mismatch BLOCKED. Ten disposable fixture tests cover interruption between rename and phase record, local edit and missing stage. Does not create journals, rename/delete, authorize apply or prove durability. Next: separate writer with no-clobber primitives and crash recovery, fixtures first. Diagnostic candidate not included in runtime ZIP before acceptance.

## Append-only transaction phase journal (0.0.100)

0.0.99 main 67ad5669abb80819b0183ed4cc9234b377f27802, CI 46118526414 SUCCESS, annotated tag object 4501f60a678567e4efdacdd78e4a52c9005a871b.

UP02.03: append-only single-skill phase journal, separate canonical JSON records, strict phase sequence and immutable fields, O_CREAT|O_EXCL, file flush/fsync and postcheck. Partial records and unknown files block progress, existing records never overwritten. Nine fixture tests include collision and fsync failure. Library only for trusted exclusive directory: parent directory durability, ACL/races, actual crash, moves and rollback NOT_VERIFIED. No profile writes; not yet included in runtime ZIP.

## Move skills without overwriting (0.0.101)

PR #107 passed CI 46119327281 and was merged. Main verification and tag are pending.

Added a verified-directory no-overwrite move library: Windows rename and Linux renameat2(RENAME_NOREPLACE). Unsupported platforms or missing support fail closed; no unsafe fallback. Checks expected fingerprint, disjoint same-device roots, absent destination and identity after move. Nine disposable-directory tests. This is a primitive for trusted exclusive roots, not an installer: ACLs, ancestor races, power-loss durability, journal integration and rollback remain open. CI does not touch real profiles; not yet in the ZIP.

## Test the complete update cycle (0.0.102)

PR #108 passed CI 46120392984 and was merged. Main verification and tag pending.

Journal, move and recovery observation are integrated into one isolated fixture cycle. Install and update use automatically created temporary directories, including eight simulated interruption scenarios. Old tree remains in backup, neighboring skill unchanged. Six test methods. Not actual process termination, power-loss proof or a production updater. No arbitrary profile path or automatic rollback; ZIP unchanged.

## Added crash interruption tests (0.0.103)

PR #109 passed CI 46122145983 and was merged. Main verification and tag pending.

Added tests that forcibly terminate a child process at eight install/update boundaries. A fresh process reads the journal and inspects actual directories. Backup and neighboring skill preservation are checked. Three test methods; CI pending. Temporary fixtures only, no automatic recovery or power-loss proof.

## Added rollback of an installed update (0.0.104)

PR #110 passed CI 46124170657 and was merged. Main verification and tag pending.

Added rollback of an already installed update: the previous skill is restored to the profile, the newer copy retained in staging. A separate rollback journal leaves forward history intact. Explicit retry resumes a consistent phase; mismatched content or journal blocks writes. Nine temporary-directory tests include two interrupted reverse moves. Library for trusted exclusive roots, not a production installer. Recovery before new installation, first-install rollback, real rollback process termination and power loss remain open.

## Added cancellation of unfinished updates (0.0.105)

PR #111 passed CI 46128158068 and was merged. Main verification and tag pending.

Added cancellation of a first install and an unfinished update without deleting files. The previous version is restored from backup and the new version retained in staging. Cancellation uses a separate journal. Nine temporary-directory tests; CI pending. An already installed update requires separate rollback. Production CLI, concurrent-access protection and power-loss durability remain open.

## Added resumption of interrupted updates (0.0.106)

PR #112 passed CI 46133430573 and was merged. Main verification and tag pending.

Integrated single-skill install/update with explicit resumption of interrupted operations. Checks expected versions, fingerprints, journal, backup and result. Cancellation or rollback blocks forward resumption of the same operation. Ten disposable-directory tests, including mismatched content and corrupt reverse journal. Library for trusted exclusive roots, not a production installer; authorization, provenance, concurrency protection, batch operations, power-loss durability and production CLI remain open. ZIP unchanged.

## Added batch update preflight (0.0.107)

PR #113 passed CI 46136393123 and was merged. Main verification and tag pending.

Integrated preflight for one, multiple or all selected skills. New and independently prepared previous version fingerprints are checked against the plan and exact Git trees. One blocked skill prevents returning any transaction records; matching versions are skipped. The gh comparison now uses the same raw bytes included in the Git tree without rereading. Twelve disposable-directory tests. Read-only step: resolution authenticity, live refs, lockfile, exclusive access and batch execution remain unverified. ZIP unchanged.

## Added sequential skill updates (0.0.108)

PR #114 passed CI 46138842130 and was merged. Main verification and tag pending.

Added sequential application of selected skills. All selected items are checked before writes; a separate write-once receipt binds the initial plan and journals. Errors stop the operation; verified skills are not applied again. Ten disposable-directory tests. Batch is not atomic: partial completion remains for explicit resumption. Source trust, exclusive access, power-loss durability, lockfile, production CLI and live acceptance remain open.

## Increased history scan capacity (0.0.109)

PR #115 passed CI 46140694988 and was merged. Main verification and tag pending.

Increased history scan headroom: distinct blob cap 2048→2560 (+512, +25%). Last confirmed main 0.0.107 / CI 46140478377: 1845 blobs, 33412316 bytes, zero findings, container parity PASS in 388.13 s; old headroom 203. Retains 128 MiB total, 2 MiB per blob, 480/540 s host/container deadlines and 20-minute job limit. With adequate CPU affinity, available cgroup CPU quota and memory, at most two containers (2 CPUs/512 MiB each), otherwise one. At most two batches in flight; failure prevents the next window, results accepted only after full coverage and host parity. Host GOMAXPROCS=1; per-blob stdin retained. Five new tests; actual speed and resource reliability require CI. No checks or scan scope reduced.

## Added Codex Git context diagnostics (0.0.110)

PR #116 passed CI 46143569272 and was merged. Main verification and tag pending.

Added indexed Git configuration diagnostics for real Codex (#81). python -B tools/codex_context_probe.py runs no Git, writes no files and never reads GIT_CONFIG_VALUE_n. Reports only fixed known labels from KEY_n or OTHER; unknown names and paths are not emitted. Checks pair shape and completeness. Six tests; CI pending. WELL_FORMED is not a trusted context or release authorization. Run in the original Codex session with release_tag.py context from Microversion Release 0.0.7; return only JSON, exit codes and versions. Changed policy or cleaned environment does not count. Positive adapter, provenance and actual tagging remain open.

## Updated agent pilot instructions (0.0.111)

Verified four independent annotated tags and skill trees against catalog v0.0.110. Updated Project Cleanup pilot pin from 0.0.2 to 0.0.3 and corrected the English skill count. Added a consistency check against CATALOG.json and VERSION. Reviewed gh 2.105.0 source: even with --dir the installer calls RecordInstall and the lockfile is under UserHomeDir. Remote installation requires a separate test account/VM; initial Codex diagnostics require no install. Two tests added, CI pending. Historical snapshots retained. Do not change main before owner synchronization.

## TD17 accepted — 8 December 2026

#81 closed after the real least-privilege Windows Codex CLI trial; see [evidence](https://github.com/TalonSQU/TESSERA/issues/81#issuecomment-7512114999) and the [current release checkpoint](RELEASE_0_1_0.en.md). TD06/T13 (actual skill activation, Stop hook, Desktop/Harness enforcement) and TD05/G09 remain open; the scoped verification result does not close them.

## Cumulative problem and automation register

Canonical record in this register (RU, EN translation), not a parallel task list. Repeated observations update the same ID; linked Issues remain the task source. Record symptom, established cause or hypothesis, solution, automation, verification, effect and limitations; no raw logs or secrets.

| ID | Problem and cause | Solution and automation | Evidence / status |
| --- | --- | --- | --- |
| PA-001 | The storage gate saw only the committed tree: ignored and unknown immediate worktree-root entries were outside its observation. Actual owner machine pollution was not checked. | Exact source allowlist, separate no-follow immediate-entry inventory, type checks, rejection of unknown entries; no deletion. .external, .tmp, .tessera-local and dist are explicit temporary output areas, not cleanup permission. | #126/#183; tests/test_storage_hygiene.py, baseline 236278f6bc0496fe3c74db14745019fce73074e1; candidate, CI pending. Time and local-byte effect NOT_MEASURED. |
| PA-002 | MAXIMUS 0.2.22 runtime check used a finite version list; later versions could return exit 0 without extended checks. | Compare independently selected mandatory stage/case IDs and reviewed contract digests against exact candidate records; BLOCKED on missing or nonpassing cases. No automatic equivalence or execution claim. | #183/#146; original 936e6371ff8f67a1c667952d210562636115b0cb, candidate VBC01, CI pending. Actual collector integration open. |
| PA-003 | Documented API, pinned SDK, adapter and real service may differ. | Separate normalized snapshots and explicit evidence matrix; identifier namespace, wire/JSON differences and unobserved evidence. | #160; research only, full schema diff/live service NOT_VERIFIED. |
| PA-004 | DEV-006: absent Timestamp may become epoch, nanoseconds and monetary precision may be lost before application/storage; equal event rows may be distinct. | Capture pre-conversion observations, compare ten mandatory synthetic controls per stage; exact declared losses require review, missing readback stays unknown. Negative TEXT/NUMERIC/REAL and amount collision controls. | #160/#183; SPG01 accepted at 0.1.62 (CI 49786872743), SPG02 accepted at 0.1.63 (CI 49844912415); actual SDK/production persistence NOT_VERIFIED. |
| PA-005 | Matching class name/shape and source hash do not establish actual type and execution. | Independent roles, type identity, wire descriptions and negative controls for reused observations/stale bytecode. | #160/#183; RSP01/RSP02 candidate, actual SDK and loaded-code provenance NOT_VERIFIED. |

Next #126/PC05 gap: per-command side-effect attribution — before/after snapshots, run ID, isolated execution, observation after nonzero exit/interruption. Deltas with concurrent writers do not prove producer identity. Do not present the hypothesis as implemented. Growth budgets and safe revalidation remain in PC05/PC03 respectively.

## #302 — network helper working directory

On one Windows host the helper was fixed to pass the current PowerShell filesystem directory to child Git processes through WorkingDirectory. Repository root and subdirectory returned 0, and a directory outside Git returned 128 as expected. Fetch and fast-forward succeeded on TESSERA 0.2.19. Other hosts remain NOT_VERIFIED. The global helper is outside the project.

## #302 — network helper working directory

On one Windows host the helper was fixed to pass the current PowerShell filesystem directory to child Git processes through WorkingDirectory. Repository root and subdirectory returned 0, and a directory outside Git returned 128 as expected. Fetch and fast-forward succeeded on TESSERA 0.2.19. Other hosts remain NOT_VERIFIED. The global helper is outside the project.
