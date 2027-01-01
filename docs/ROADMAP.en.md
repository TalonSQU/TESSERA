# TESSERA roadmap

[Русский — оригинал](ROADMAP.md) | **English — translation**

[Codex installation handoff](CODEX_INSTALL_HANDOFF.en.md)

[Acceptance with minimal owner involvement](ACCEPTANCE_GUIDE.en.md) covers automated checks, visual review and remaining Desktop actions.

[Tool map](TOOLCHAIN.en.md) connects tasks to local helpers and optional engines. Engine integrations require separate pilots.

### Temporary workspace placement check

For #436, a read-only check validates an unused name under an ignored project directory or a separately approved external root. Existing directories are protected. A Git capture only reports the supplied state. Content recovery of one untracked file is checked in a disposable fixture while retaining the source. Git checks verify ignoring and the boundaries of selected untracked files before reversible staging. Production relocation and recovery remain open.

### Codex Plugin cache check

For #280, a read-only comparison checks an explicitly selected cache against the ZIP. Local changes prevent a match. Updates and migration remain unverified. [Method and limits](CODEX_INSTALL_RESEARCH.en.md#plugin-cache-check).

### 2026-12-26 — Codex Plugin pilot

For #280, an isolated marketplace can be prepared from a ZIP. Installation of signed v0.2.0 in a separate CLI profile, local upgrade and return, and a synthetic SHA-pinned Git pilot were checked. Repeated add overwrites cache edits. HTTPS marketplace, Desktop discovery and safe migration remain open. [Results and limitations](CODEX_INSTALL_RESEARCH.en.md).

### 2026-12-26 — Installation and updates in Codex

P0 [#159](https://github.com/TalonSQU/TESSERA/issues/159) — complete safe production updates in UP02. P1 [#280](https://github.com/TalonSQU/TESSERA/issues/280) — unified install, update and check interface, followed by a separate Codex Plugin pilot. [Research and acceptance criteria](CODEX_INSTALL_RESEARCH.en.md).

**Design Direction:** [visual quality roadmap and handoff](DESIGN_DIRECTION_ROADMAP.en.md). Candidate status and acceptance limits are recorded there.

### 2026-12-21 — GitHub CLI collection pilot (#251)

A bounded Windows Actions pilot uses a pinned gh version and read-only permissions. Two observations feed the existing snapshot builder. Policy is synthetic and execution is unauthorized. Windows verification, Codex activation and atomicity require separate evidence.

### 2026-12-21 — GitHub and history diagnostics (#176)

Added bounded diagnostics for matching 403/429 statuses from the same response, including allowed counters and endpoint category. Known gh 2.106.1 wrappers distinguish tag lookup from dereference. History mismatches report differing field names only. Mandatory checks remain in force and diagnostics grant no retry authority. Full CI and native acceptance require separate verification. Next measure actual cycles and quotas under R6–R9 in [#176](https://github.com/TalonSQU/TESSERA/issues/176).

**Historical priority (2026-12-10):** the first public release [v0.1.1](https://github.com/TalonSQU/TESSERA/releases/tag/v0.1.1) is complete within the approved four-skill manual scope. v0.1.0 remains a historical tag: explicit publication intent was replaced by v0.1.1 (see CHANGELOG and #148). Current P0 is production UP02 (#159), followed by Assurance & Security and minimal component contracts under #141/#140; native enforcement, AUTO_USE, profile isolation and production update/rollback remain unfinished 0.1.x/0.2.0 tasks. [First-release history and boundaries](RELEASE_0_1_0.en.md) are preserved. Required CI, exact tags and attested ZIP are not weakened.

## Post-release baseline and next stage (2026-12-10)

- R01.1 baseline for #141: main v0.1.3, `80a632b6c6d1670875a7044a214eadb77db94eb1`, CI [48385432494](https://github.com/TalonSQU/TESSERA/actions/runs/48385432494) SUCCESS 6/6; annotated tag `68b315418fb6dae04158fb31370418bb8ae811b1` targets this commit. This is the starting baseline, not a claim about CI for this documentation change.
- [CATALOG.json](../CATALOG.json): microversion-release 0.0.13, project-audit 0.0.9, project-cleanup 0.0.5, repository-workflow 0.0.6. All four independent refs are annotated tags; each skill Git tree in its tag matches the skill tree at the baseline. The baseline tree contains 394 Git blob entries (paths of type=blob, not unique objects).
- First public release verified separately from main and its microversions: Release ID 475481924, immutable=true, asset ID 856208377; see #146 and first-release criteria. The new v0.1.3 semi-automatic operator awaits the next explicitly requested release; #146 remains open.
- R01.2: targeted revalidation of primary sources from the 2026-12-08 #141 review, starting with Agent Skills, reference validation, provenance and evaluation. Record versions, licenses, evidence and reuse/adapt/build/defer/reject decisions; do not copy competitors' catalogs.
- R02.1 (original plan): minimal quality card for an existing skill, shared contract for exact ID/version/ref/tree, provenance, checks and compatibility boundaries; first an ADR and one vertical prototype reusing the catalog and validators. Acceptance: separate verification states, negative fixtures for incorrect pins, missing evidence and false PASS; missing data is not success. No installation format change without demonstrated need.
- R02.2: reproducible comparisons of one skill enabled versus disabled with fixed model/harness/tasks/criteria; actual activation, execution, enforcement and performance are separate. Do not transfer historical PASS to changed contexts.
- #140: composition and minimal contracts after agreement on the ADR and R01/R02 dependencies; #126 and #139 retain their own criteria. Do not begin a parallel architectural migration or mass component creation. Do not reserve releases in advance.

- R02.1: minimal quality card accepted at v0.1.6 (Linux/Windows, integrity/installation PASS_RECORDED, remaining 13 NOT_VERIFIED); R02.2: Skill Lift arithmetic accepted at v0.1.7, exact main `e69040ba3cb68b644756722d0f5213b7354d40a3`, CI [48558964138](https://github.com/TalonSQU/TESSERA/actions/runs/48558964138) SUCCESS 6/6. Candidate 0.1.8 — [fixed pilot](SKILL_LIFT_PILOT.en.md), six read-only reasoning pairs; actual model trials NOT_RUN.
- [#156 — TESSERA Cleanroom](https://github.com/TalonSQU/TESSERA/issues/156): approved separate logical cluster for independent development and provenance, CR01–CR09, linked to #140/#141. READY for planning, WAITING for implementation; start research and contract after priority UP02 and when the integration slot is free. No duplicated components, empty directories, claims of Strict Cleanroom without technical isolation or legal guarantees of authorship.

- P0 [#159 — production UP02](https://github.com/TalonSQU/TESSERA/issues/159): four outdated Codex Desktop installations blocked according to owner report. Start with safe diagnostics, historical baseline and exact plan; reuse transaction/recovery, prove exclusivity and native Windows/Desktop acceptance. [UP02 program](PROFILE_UPDATE_PRODUCTION.en.md). Shared profile remains BLOCKED until acceptance. Preserve R02.2 as WAITING_NATIVE; no measured Skill Lift claim.
- [#160 — deep audit](https://github.com/TalonSQU/TESSERA/issues/160): extend existing Project Audit, A01–A30, E01–E20 and Evidence Core into a logical Assurance cluster with LOCAL/GITHUB/HYBRID/PROVIDED, per-file coverage ledger, analyzers and independent verification. READY for planning, WAITING for implementation; coordinate composition with #140/#156. No duplicate skill or interruption of UP02.

- [#162 — Project Development](https://github.com/TalonSQU/TESSERA/issues/162): autonomous LOCAL/GITHUB/HYBRID work under current AGENTS.md and authorized goals, Algorithm First, task queue, related component boundaries, checkpoint, controlled acceptance and stop. Distinguish next-stage and explicitly authorized continuous program modes. Reuse Repository Workflow/plan_work and existing components.
- [#163 — Project Bootstrap](https://github.com/TalonSQU/TESSERA/issues/163): research, design and create a new product or authorized component; justified stack, requirements, architecture, safe scaffold, actual MVP. Never rewrite existing projects merely to fit a template.
- [#164 — Product Experience](https://github.com/TalonSQU/TESSERA/issues/164): design research, real assets, implementation and Visual QA, interactive architecture presentation. Separate native GUI evidence from remote checks; local constraints remain project profile settings.
- Design Direction (UX01a #164): catalog 0.1.44 / skill 0.0.2 accepted, CI 49247822854 8/8, narrow DRAFT PNG Asset Pack #187. Full handoff, independent originality review, native discovery and production remain open. No arbitrary replacement of existing identity or stack.
- [#203 — FlowParity](https://github.com/TalonSQU/TESSERA/issues/203): code, catalog and independent pin accepted; [migration notice](FLOWPARITY_MIGRATION.en.md), backup OWNER_REPORTED. Separate native trial replaced with normal owner use; native NOT_VERIFIED. Separate source retired by owner, API 404; #203 closed. Backup remains OWNER_REPORTED. New public Release unverified.
- [#209 — Integration Operations](https://github.com/TalonSQU/TESSERA/issues/209): portable Telegram/Cloudflare/GitHub operations derived from 21percent; ER02 #165 / PD06 #162, no mandatory cloud. IO01–IO03 0.0.2 / catalog 0.1.47 accepted (CI 49287262681 8/8 and two exact tags), 115/115 focused Linux tests. Native/live NOT_VERIFIED; IO04–IO08 open.
- [#212 — ScopeAnchor](https://github.com/TalonSQU/TESSERA/issues/212): task contract component within Repository Workflow 0.0.7 / catalog 0.1.48 accepted (CI 49316513412, two exact tags); 27/27 Linux, 26 PASS + 1 platform SKIP Windows, no second registry, writes/execution or expanded authority. Native NOT_VERIFIED; upstream unchanged.
- [#165 — versioned CI review](https://github.com/TalonSQU/TESSERA/issues/165): 0.1.49 accepted (CI 49324254775 8/8 and exact tag); shared Release Core and release automation algorithm, offline CLI. Actual release preparation not performed.
- [#160/#165 — Semantic Evidence Adapter](https://github.com/TalonSQU/TESSERA/issues/160): Project Audit 0.0.10 / catalog 0.1.50 accepted (CI 49335652471 8/8 and two exact tags), 46/46 Linux; narrow SDK/SCA report contracts and OBSERVATION through existing Evidence Core. Trusted harvesting and native pending; no automatic acceptance.
- [#209 — IO05/IO06](https://github.com/TalonSQU/TESSERA/issues/209): protected execution, mutation recovery, historical/current evidence cache, owner handoff, semantic draft revalidation and external-service evidence. IO06a Mutation Recovery 0.0.3 / catalog 0.1.51 accepted (CI 49345294167 8/8, two exact tags): 145/145 local Linux tests, new 30/30 Linux and Windows PR #217 methods, separate observation window, preserved origin receipt, no retry/authority. Remaining READY design; no duplication of Release Core, Evidence Core, IO04 or ScopeAnchor. No production writes.
- [#165/#160 — Closed Resource Set / Test Fixture Integrity / Execution Identity](https://github.com/TalonSQU/TESSERA/issues/165): adapt verified tinvest-devkit #41/#42 and 21percent #244 approaches. Test Fixture Integrity / Project Audit 0.0.11 / catalog 0.1.52 candidate: 24/24 focused Linux tests, exact reason, positive baseline and independent pin. Remaining READY design: exact manifest, positive/missing/restore controls, actual process image and environment binding. No sandbox or transferred acceptance claims without evidence. No new runtime.
- [#165 — Engineering Reliability](https://github.com/TalonSQU/TESSERA/issues/165): cybersecurity, DevOps/SRE, early logging, reproducible metrics, regressions, recovery and resources, alongside #141/#126 without duplicate gates.
- [#166 — Capability Discovery](https://github.com/TalonSQU/TESSERA/issues/166): research authorized repositories and adopt evidenced capabilities under #141 R01/R04; actual anonymous public access first, authorized connector as needed, coverage, licenses, isolated comparison, review/rollback. No quota bypass or claims of model self-modification from tools.
- The owner's 33-section methodology is mapped in [#162](https://github.com/TalonSQU/TESSERA/issues/162#issuecomment-7598694164). Working names, READY for planning / WAITING for implementation; coordinate contracts with #140. Reuse shared algorithms, no empty directories or private settings in public templates. Do not interrupt #159 or claim implemented autonomy.

The following sections preserve historical snapshots and plans; earlier pending publication of v0.1.0 is not the current state.

**Purpose:** incremental development of a shared public Agent Skills catalog with one verifiable microversioning core and thin adapters for different agent systems.

**TESSERA's own versioning:** mandatory microversions under the [version policy](VERSIONING.en.md). Roadmap stages do not reserve version numbers or justify dummy commits. The `.99` milestone permits a release only after completion and verification; unfinished work continues as `.100+`.

**Owner-approved constraints (23 November 2026):** do not add third-party skill package managers; never use NVIDIA SkillEvaluator Tier 2 or Tier 3; never require paid AI APIs. Official GitHub CLI is the preferred distribution mechanism once validated; a minimal Python installer remains an offline fallback. Russian is canonical; complete English translations must be updated in the same change. See [dependencies and boundaries](DEPENDENCIES.en.md).

## Development standard adaptation (30 November 2026)

- Candidate 0.0.114: [concise standing rules](../AGENTS.en.md), [full contract](AGENT_GATES.en.md), [Algorithm First and queue](DEVELOPMENT_PROTOCOL.en.md), read-only two-write-stream budget on top of existing planner. Acceptance: mandatory CI on exact SHA, no lost gates, separate actual client trials. PARTIAL until CI and confirmed tag.
- At this historical planning date, P0: do not expand mandatory [0.1.0](RELEASE_0_1_0.en.md) scope; #81, client pilot, exact pin/update/rollback, attested ZIP and Immutable Release remain open.
- After release: measure context savings and time to acceptance on comparable tasks; if beneficial, move budget into Repository Workflow in a separate microversion with independent pin verification. Advisory planner is not an atomic lock.
- After release: separate interactive architecture presentation prototype with actual statuses and safe fixtures; do not add GUI/mandatory dependencies to catalog. Criteria and triggers in protocol. NOT_STARTED.

## Status definitions

- `COMPLETE`: the actual files and required test results exist, with limitations reported.
- `PARTIAL`: some work exists but mandatory acceptance criteria are unmet.
- `NOT_VERIFIED`: code or instructions exist, but execution in the target environment has not been verified.
- `NOT_STARTED`: implementation has not begun; this roadmap is not evidence of completion.
- `BLOCKED`: a specific blocker and its cause have been recorded.

Historical stages below retain the context of their original checks. The verified baseline before the current change is TESSERA `v0.0.79`, SHA `a2a6af6b66e9cd6e5b28ccb227245f3a13389098`, CI run `45663571704` SUCCESS; root `v0.0.79` and `repository-workflow/v0.0.2` are annotated and point to that commit. Local and GitHub main were compared by SHA and VERSION. This does not prove behavior in every agent client; limits are summarized in the snapshot below.

## Product priority (25 November 2026)

The owner approved the staged evolution of Project Audit: I — usable skill; II — deterministic local helpers; III — extended audit; IV — incremental audit; V — advanced verification. T12 remains PARTIAL: Semgrep, advisory applicability, races and native environments remain open; critical risks block affected operations, other work does not delay skill development. Existing mandatory checks remain in force. Select subsequent independent work from T03–T05/T13, T17 and approved skills; T16 tag publication has recovered, while remote installation of every namespaced version and actual host activation remain unverified.

v0.0.64: main CI 45489532663 PASS, annotated tag verified (commit `2e09871bf1829d70cf314f05f5d0cbbf081aff20`). T02/T16 candidate: shared test runner for all skills, CI and signing; acceptance still requires CI. Independent skill versions and real activation remain open.

T16 candidate: independent Microversion Release VERSION/changelogs, first-parent transitions, metadata packaging and verification. CI still required; namespaced tags, actual updates and activation remain open. Project Audit is developed separately.

Project Audit 0.0.1: level I sources, its own [roadmap](../skills/project-audit/references/ROADMAP.en.md). Actual agent and independent release NOT_VERIFIED; tooling is a separate stage. CI required.

## Foundation stages T00–T07

| Stage | Goal | Verified status |
| --- | --- | --- |
| T00 | Public catalog, documentation, MIT license, contribution rules | COMPLETE — published |
| T01 | Microversion Release, version calculator, annotated tagging | COMPLETE for code and unit tests; host integration unverified |
| T02 | Structural checks, unit tests, GitHub Actions | COMPLETE for current CI; server-side Rulesets enabled separately in T08 |
| T03 | Install and discover the skill in actual DeepSeek Harness | NOT_VERIFIED |
| T04 | Event-driven mandatory workflow in Harness | NOT_STARTED |
| T05 | Installation guides and helper for Codex, Claude Code, Hermes, Harness | PARTIAL — prepared; real hosts NOT_VERIFIED |
| T05.1 | Verify installed skills in Codex, Claude Code, Hermes | NOT_VERIFIED |
| T05.2 | Verify a missing-tag release is blocked in a multi-agent environment | NOT_VERIFIED |
| T06 | Safe skill update management | PARTIAL — local copying exists; pin/provenance/update absent |
| T07 | Compatibility and reproducible release packages | NOT_STARTED |

## Priority stages T08–T17

Complete work as small verifiable changes, assigning a new microversion only to a genuinely finished unit of work. If a stage is blocked, an independent later stage may proceed when its prerequisites permit it.

### T08 — Git permissions and publication safety

**Priority P0 · Status PARTIAL (server protections active; some negative scenarios NOT_VERIFIED).** `Protect main` and `release tags` Rulesets are active. Pull Request #1 verified blocking of an invalid version, successful merge of the corrected version, and creation of annotated `v0.0.6`. [Instructions and evidence](GITHUB_SECURITY.en.md). Prepare validated GitHub Rulesets requiring CI checks before changes to a protected branch, preventing forced pushes and history deletion, protecting published tags against modification/deletion, and minimizing GitHub Actions permissions. Test ordinary PRs, administrator behavior, CI-based tagging, and concurrent updates. Changing repository settings requires separately authorized access; if permissions are unavailable, report BLOCKED rather than claiming protection.

**Acceptance:** controls are actually enforced by GitHub; bypassing mandatory checks or moving an existing tag is refused. Record settings and test evidence.

**T08.01 (CI maintenance):** pinned GitHub Actions upgraded to supported Node.js 24, with a required exact-SHA check and negative rollback tests. [Evidence and full pin table](GITHUB_SECURITY.en.md). This substage requires verified `main` CI and an annotated tag after merge. Actual administrative bypass and tag deletion tests remain NOT_VERIFIED; T08 overall is PARTIAL.

### T09 — Independent Release Core

**Priority P0 · Status PARTIAL (T09.01–T09.10 implemented; live signed ZIP acceptance T09.10 — COMPLETE).** Existing [local inspection](RELEASE_CORE.en.md), [Preflight](RELEASE_PREFLIGHT.en.md), [remote proof](RELEASE_REPORT.en.md), [completed CI](RELEASE_CI.en.md), [GitHub Release metadata](RELEASE_PUBLICATION.en.md), [asset bytes](RELEASE_ASSETS.en.md), [provenance verification](RELEASE_PROVENANCE.en.md) now include [trusted deterministic catalog source packaging](TRUSTED_BUILD.en.md). T09.08 creates reproducible ZIP content from an exact Git commit. A separate workflow can **manually, from a verified annotated tag**, generate a GitHub/Sigstore attestation and provide the artifact via GitHub Actions Artifacts. GitHub Releases are not auto-published. Live attestation and end-to-end source ZIP verification passed for v0.0.21. Application readiness and concurrent release coordination remain NOT_VERIFIED. Continue by separating `inspect`, `next`, `preflight`, `verify-build`, `tag`, `verify-tag`, `verify-remote`, and `report`. Read actual build/test commands only from target-project configuration. Check version/changelog consistency, exact release commit SHA, unexpected changes, Git permissions, and annotated tagging. Model WORKING, PREPARED, VALIDATED, TAGGED, RELEASED, and BLOCKED as distinct states. A tag is not evidence of a passing build or a published release.

**T09.09:** the new [offline ZIP verifier](CATALOG_VERIFICATION.en.md) inspects package contents without extraction. It checks internal integrity against MANIFEST.json and independently supplied version/commit values, not GitHub attestation. The signed ZIP v0.0.21 was verified separately in T09.10; overall T09 stays PARTIAL.

**T09.10 — live failure and mitigation (24 November 2026):** [Run 45347443989](https://github.com/TalonSQU/TESSERA/actions/runs/45347443989) at annotated `v0.0.19` finished FAILURE: tests passed, ZIP build `PACKAGE_RUNTIME_FILE_INVALID`, signing and upload SKIPPED, artifacts 0. The tests generate `__pycache__` in runtime `scripts/`. T09.10.01 disables bytecode emission during CI/signing, adds a post-test ZIP build in main CI, retains strict allowlisting and adds negative regression checks. The correction was released in 0.0.21. See [TRUSTED_BUILD](TRUSTED_BUILD.en.md).

**T09.10 — COMPLETE (24 November 2026):** at annotated tag `v0.0.21`, commit `0c83ae9ef119a0cfc9d07c83dbae91e5d026e407`, [signing run 45348928593](https://github.com/TalonSQU/TESSERA/actions/runs/45348928593) completed SUCCESS. [Attestation 71489191](https://github.com/TalonSQU/TESSERA/attestations/71489191), [Actions Artifact 14898798605](https://github.com/TalonSQU/TESSERA/actions/runs/45348928593/artifacts/14898798605). Independent download: 105849-byte ZIP, SHA-256 `55db489f0219739e9296fc941fa51fa58d23c3277878fe5e3a352642947eeb73`, all 17 manifest files verified. On Windows the owner independently confirmed the same SHA-256 and ran official `gh 2.105.0` `gh attestation verify`: `Verification succeeded!`, one attestation matched SLSA v1, exact repository, commit, tag, signer workflow, OIDC issuer and GitHub-hosted runner. The owner confirmation is based on supplied CLI output; ZIP and hash were verified separately. `SIGNED_ARTIFACT=PASS` **only for this v0.0.21 file**. [Issue #11](https://github.com/TalonSQU/TESSERA/issues/11) acceptance criteria have been met. No GitHub Release was created; integration of Actions Artifacts into Release Core, executable application verification and concurrent releases remain unfinished.

**Acceptance:** negative tests for missing, lightweight, wrongly targeted, and reused tags; historical release verification without assuming current HEAD; reproducible recovery from failures. Any mandatory check failure blocks the release.

### T10 — Official GitHub CLI distribution

**Priority P1 · Requires T08 for safe publication · Status PARTIAL (T10.01–T10.02 COMPLETE within stated scope).** Implemented [isolated official `gh` local installation validation](GH_SKILL_INSTALL.en.md) with a SHA-256-pinned binary, discovery via `gh skill list`, source integrity checks and a no-overwrite guard. `--from-local` and `--pin` are mutually exclusive, and low-level InstallLocal lacks an overwrite check; CLI checks existing destinations, and TESSERA keeps its own guard. T10.02 will separately cover remote tag/SHA pinning, update safety and monorepo behavior. Original plan: In a sandbox, verify the available `gh skill` version against TESSERA: discovery, preview, installation, `--pin` by tag/SHA, `--dir`, updates, dry-run, and multi-skill repositories with namespaced tags. Pin the verified GitHub CLI version and account for preview API changes. T10.02 checks official gh 2.105.0 remote installation from fully qualified annotated tag v0.0.22 and exact commit SHA, Git tree, metadata, bytes, pinned update --dry-run and duplicate refusal. [Live CI 45351217500](https://github.com/TalonSQU/TESSERA/actions/runs/45351217500) confirmed GH_SKILL_REMOTE_PIN_PASS. T10.03.01 implements real update --unpin in a disposable copy and guarded re-pin with local-edit refusal and rollback; [CI 45352932764](https://github.com/TalonSQU/TESSERA/actions/runs/45352932764) confirmed GH_SKILL_UPDATE_PASS; T10.03.01 COMPLETE within the harness, native local-edit removal confirmed. T10.03.02 local Git fixture for independent versions, actual gh CLI multi-skill installs, collisions and scoped rollback; [CI 45354011607](https://github.com/TalonSQU/TESSERA/actions/runs/45354011607) confirmed GH_SKILL_MULTI_FIXTURE_PASS; local fixture PASS, T10.03.02 PARTIAL pending separate remote acceptance. Remote namespaced pin and production T16 independent releases remain unverified. Client activation is a separate acceptance task.

**Acceptance:** reproducible installation from GitHub using official GitHub CLI, preservation of local changes on updates, and verifiable source revision. Keep the custom Python installer minimal for offline and unusual skill directories.

### T11 — Reference Agent Skills standard

**Priority P1 · Status PARTIAL (T11.01 and local T11.02).** Added the [official gh CLI dry-run](GH_SKILL_PUBLISH_DRY_RUN.en.md) at SHA-256-pinned version 2.105.0, run on an isolated skill snapshot without remote or tokens. Real CI success is required for local T11.02 COMPLETE. Remote topics, GitHub Release publication and authenticated publish behavior remain NOT_VERIFIED. **Previous status:** Added a separate upstream `skills-ref` format check pinned to an immutable source SHA with hashed dependencies in CI; a real successful run is required before T11.01 is COMPLETE. Upstream explicitly calls the reference library demonstration-only, so the custom TESSERA checks remain mandatory. Local `gh skill publish --dry-run` is included in CI; without an actual passing run it remains NOT_VERIFIED. Remote publication checks remain separate and NOT_VERIFIED. Original plan: integrate the official `skills-ref` format validation and verify repository publication readiness using `gh skill publish --dry-run`. Pin tested tool versions. Keep TESSERA's custom validator focused on project-specific invariants: independent versions, Russian originals, English translations, privacy, tags, and safety.

**Acceptance:** invalid YAML/frontmatter, incorrect names, and damaged skills fail CI; dry-run never publishes a release.

### T12 — Free NVIDIA SkillEvaluator assessment

**Priority P1 · Requires T11 · Status PARTIAL.** T12.01: [focused NVIDIA 1.2.0 evaluation](NVIDIA_TIER1.en.md), schema/quality, no LLM, hash-locked wheels, [live CI PASS](https://github.com/TalonSQU/TESSERA/actions/runs/45358283596), T12.01 COMPLETE within schema/quality (75/100, 18 findings). T12.02.01: [local static checks and profiles](NVIDIA_STATIC_REVIEW.en.md), original findings review, Russian configuration with unchanged threshold, PII/license/unicode/lint and six profiles: [live CI PASS](https://github.com/TalonSQU/TESSERA/actions/runs/45360122208), 75.0/78.8, 18/16 findings; T12.02.01 COMPLETE within fixture scope. T12.02.02: external scanners and CVEs. T12.02.02.01: [direct Bandit 1.9.4](BANDIT_REVIEW.en.md), COMPLETE within direct scan execution scope; [CI 45365133732](https://github.com/TalonSQU/TESSERA/actions/runs/45365133732) PASS: 414+19 tests, 60 Python files, 87 findings (45 runtime, 42 tests; 2 medium, 85 low, 0 high); clean and negative fixtures PASS; direct review 1.69 s.; T12.02.02.02 [Gitleaks](GITLEAKS_REVIEW.en.md) — COMPLETE within declared scope, [CI 45367459045](https://github.com/TalonSQU/TESSERA/actions/runs/45367459045) PASS: 428+19 tests, 144/144 tracked UTF-8 files, 998544 bytes, zero findings, positive/negative and redaction fixtures PASS; 65.29 s. Snapshot acceptance COMPLETE; history/path-specific rules NOT_VERIFIED; T12.02.02.02 remains PARTIAL.; [CI 45368434188](https://github.com/TalonSQU/TESSERA/actions/runs/45368434188) PASS: 437+19 tests; 585/585 distinct UTF-8 blobs, 5431003 bytes, zero findings, removed-marker fixture PASS, 128.81 s. [CI 45369335974](https://github.com/TalonSQU/TESSERA/actions/runs/45369335974) PASS: 443+19 tests; 598 distinct UTF-8 blobs, 5639755 bytes, zero findings; five synthetic rule fixtures PASS; 4 current YAML files and 28 historical rule/blob pairs across 37 commits, zero findings. T12.02.02.02 COMPLETE within declared scope. T12.02.02.03 [direct SkillSpector 2.13.6](SKILLSPECTOR_REVIEW.en.md) — [CI 45370414762](https://github.com/TalonSQU/TESSERA/actions/runs/45370414762) PASS: 454+19 tests; 16/16 files, 100% coverage, complete_with_caveats (4 reference_missing), risk 78/100 HIGH, exit 1 (threshold 50 exceeded), 12 findings (10 MEDIUM, 2 HIGH), zero suppressions, both synthetic fixtures PASS, 13.32 s. T12.02.02.03 COMPLETE within direct static execution scope; findings and full NVIDIA security acceptance remain open.  T12.02.02.04 [dependency and license review](DEPENDENCY_REVIEW.en.md), [CI 45375135316](https://github.com/TalonSQU/TESSERA/actions/runs/45375135316) PASS: 477+19 tests; 97 Python package checks, 3 packages with OSV entries; 212 distinct Go modules (gh 155, Gitleaks 66), 8 affected modules across the binaries, Gitleaks stdlib/toolchain and one source-commit entry; 211 Go licenses reported by deps.dev, one NOT_INDEXED. T12.02.02.04 COMPLETE within inventory/query execution scope; CVE remediation, code reachability and legal compatibility remain open.  T12.02.02.05 overall acceptance. T12.03: remediate confirmed findings, portable license/links, compactness and reevaluation. T12.03.01 [portable license, links and compact instructions](SKILL_PORTABILITY.en.md) — [CI 45373618225](https://github.com/TalonSQU/TESSERA/actions/runs/45373618225): 486+19 tests PASS. SkillSpector 2.13.6: complete, 17/17 files, 100%, reference_missing 4→0, risk 78→36 (HIGH→MEDIUM), HIGH 2→0, MEDIUM 10, zero suppressions, both fixtures PASS, 19.40 s. NVIDIA: license allowed, RU quality 80.0 (65×0.35 + 80×0.25 + 95×0.25 + 90×0.15), Codex custom provider degraded→loads. Overall CI FAIL only at inherited Go review; release and real activation NOT_VERIFIED. T12 remains PARTIAL. Evaluate **Tier 1 only** in isolation, covering static quality and compatibility checks without mandatory LLM API usage. Measure dependencies, real runtime, output formats, exit codes, and false positives on TESSERA. Distinguish supported agent hosts; keep a separate DeepSeek Harness acceptance matrix.

**Acceptance:** reproducible Tier 1 reports including environment, findings, and measured CI costs. **Tier 2, Tier 3, and mandatory paid APIs are explicitly out of scope.**

### T13 — Thin Codex and DeepSeek Harness adapters

**Priority P1 · Requires T09 · Status NOT_STARTED.** Keep one core. Adapters only receive relevant events/context, invoke the shared verifier, and block unsupported release completion to the extent each host permits. Audit Codex project instructions/hooks and DeepSeek Harness native events/plugin compatibility. Never auto-install third-party plugins.

**Acceptance:** actual client versions demonstrate discovery, verifier calls, missing-tag failure, preservation of external changes, and truthful reporting. Unsupported behavior is marked NOT_VERIFIED or BLOCKED.

### T14 — Thin Claude Code and Hermes adapters

**Priority P1 · Requires T09 · Status NOT_STARTED.** Apply the same core interface. Use documented project instructions and Hooks in Claude Code, and audit Hermes' current trust/event mechanisms. Where no blocking hook can be verified, rely on independent Git/CI validation.

**Acceptance:** tested behavior on specific installed versions, positive and negative release cases, and no implicit trust changes.

### T15 — Concurrent multi-agent safety

**Priority P1 · Requires T09 and T13–T14 · Status NOT_STARTED.** Maintain a single version authority, serialize releases across agents, worktrees, and CI, recheck Git HEAD and refs before writing, support idempotency and bounded retries, and recover safely after partial operations. Never force-move published tags.

**Acceptance:** concurrency tests show no duplicate release versions, tag overwrites, or loss of unrelated work; missing synchronization blocks releases with a clear error.

### T16 — Independent versions for multiple skills

**Priority P2 · Requires T09–T11 · Status PARTIAL.** Independent VERSION/CHANGELOG, annotated refs and sequential publication are restored and confirmed for accepted skills; see the [workflow](PARALLEL_WORKFLOW.en.md). Installation and update from a remote namespaced ref remain separate acceptance work. Do not require one common runtime for every skill.

**Acceptance:** two skills can release and update independently without tag collisions, from the same repository.

### T17 — Verifiable public releases

**Priority P2 · Requires T08–T12 and T16 for independent skill releases · Status NOT_STARTED.** Create reproducible packages and GitHub Releases only when justified. Evaluate immutable GitHub releases, SHA checks, and supply-chain provenance. Do not publish a GitHub Release merely because a working microcommit was created.

**Acceptance:** an actual published version has a traceable source Git SHA, annotated tag, CI evidence, available archive/package when applicable, and verified release visibility.

## Definition of done for every task

1. A concrete completed change with purpose and boundaries.
2. The next valid TESSERA microversion and a specific Russian-language Git commit.
3. Updated canonical Russian documentation and a complete English translation in the same commit.
4. Actual test commands/results including PASS, FAIL, SKIP and unverified platforms.
5. Annotated Git tag under TESSERA rules, with exact release-commit verification for release milestones.
6. Updated roadmap and a clear COMPLETE / PARTIAL / BLOCKED / NOT_VERIFIED report.
7. No private absolute paths, secrets, forced Git history changes, or unauthorized publication.

## Non-negotiable architecture rules

- Do not reimplement an existing GitHub CLI package manager if the native mechanism meets the requirement.
- Do not add third-party skill package managers to dependencies, fallback installation, or CI. Public docs should describe approved tools only.
- Never use NVIDIA SkillEvaluator Tier 2/3, paid modes, or mandatory paid AI APIs.
- A SKILL.md file being present is not proof of automatic activation.
- One microversioning core, not four independent implementations; keep host adapters thin.
- Unknown or unverified behavior must be marked NOT_VERIFIED rather than guessed.

**T12.03.02:** [CI evidence network restriction](RELEASE_CI_SECURITY.en.md) — [CI 45376483433](https://github.com/TalonSQU/TESSERA/actions/runs/45376483433) PASS: 493+19 tests, four new regressions PASS, Bandit B310 absent in the repeat review; 110 findings (no HIGH), no rule suppression. T12.03.02 COMPLETE within implemented control and CI scope; live network execution separately NOT_VERIFIED.

**T12.03.03:** [SkillSpector 2.13.7 security upgrade](SKILLSPECTOR_UPGRADE.en.md) — [CI 45376675127](https://github.com/TalonSQU/TESSERA/actions/runs/45376675127) PASS: 494+19 tests; SkillSpector 2.13.7, 17/17 files, complete, 100%, 16 MEDIUM (AE4 6, AST3 6, AST4 3, LP3 1), zero HIGH, risk 53/100 HIGH, exit 1, zero suppressions, both fixtures PASS, 11.37 s. OSV: 74 Python distributions, zero packages with entries, zero source-commit entries; cryptography 50.0.2, langgraph 1.2.20, pyasn1 0.6.5. T12.03.03 COMPLETE within upgrade and repeat OSV scope; new AST3 and threshold exceedance remain open. Release awaits sequential acceptance.


**T12.03.02 regression correction:** Before merge, a shared get_public_json regression was found: the original strict URL allowlist blocked the existing GitHub Release metadata call. Permit only the canonical /releases/tags/vMAJOR.MINOR.PATCH route and one namespace encoded as %2F; arbitrary escaping, extra paths and parameters remain forbidden. Three regressions exercise verify_github_publication through the actual shared transport (ordinary and namespaced tag), changed response URL rejection and invalid routes. Only networking is mocked, validation and response handling are real. Historical PASS missed this defect; repeat acceptance is required.


**T12.03.04 — candidate:** offline installer path hardening. Previously a standard project path could traverse an external link and `copytree` followed source links. Reject redirected components and inspect the source tree, recheck the destination, add negative tests. Network sandbox, TOCTOU and Windows junctions remain NOT_VERIFIED. Real CI acceptance is required. AST3 in 2.13.7: pinned upstream `canonical_sink.py` includes `module_from_spec` and `exec_module`; three tests load fixed local files. Static reading explains six AST3 findings, individual finding attribution remains unverified; do not replace safer fixed-path loading with less reliable imports merely to improve the score, and do not suppress rules.


**T12.03.05 — candidate:** primary SkillSpector finding coordinates based on the pinned upstream 2.13.7 `Finding.to_dict()` contract (location.file/start_line/end_line). Only known relative inventory paths and bounded integer coordinates, at most 1000 rows, explicit unresolved and omitted counts; no raw messages or source snippets. The file size line bound is a defensive upper bound, not exact line verification. Not all occurrences; not automatic triage. Three regressions; live CI required. T12.03.04: [CI 45383567669](https://github.com/TalonSQU/TESSERA/actions/runs/45383567669) PASS, 497+22 tests; all three link regressions passed without SKIP, risk 53/100, 16 MEDIUM, zero suppressions. Native Windows acceptance and TOCTOU remain open.


**T12.03.07 — candidate:** AST4 review found that `release_tag.py create` used implicit HEAD and verify repeatedly read a mutable ref. Capture the SHA, add optional `--expected-head`, inspect the immutable object and direct target commit with exact tag name; observed conflicts block without automatic removal or movement. Four regressions. Full concurrent-writer locking T15 remains open. [CI 45384715814](https://github.com/TalonSQU/TESSERA/actions/runs/45384715814): 500+22 tests PASS, 16/16 primary locations, zero omissions and suppressions; classification does not change original scanner output. AE4: hyphenated mixed-script tokens in six files (e.g. Git-тег), AST3: six fixed-local test loader calls, AST4: three subprocess calls (one runtime, two tests), LP3: missing scope declaration; do not add preapproved tools to improve score. Full T12 acceptance remains open.

Within the same T12.03.07 candidate: `git -C` does not isolate inherited GIT_DIR/GIT_WORK_TREE and other context variables. Reject these before executing Git; two regressions (two repositories and config/namespace/object overrides). Do not alter the owner's environment or disable local signing policies or hooks. Trusted configuration, PATH and lack of full concurrent locking remain limitations.

[CI 45387991659](https://github.com/TalonSQU/TESSERA/actions/runs/45387991659): 504+28 tests PASS, but SkillSpector 81/100 CRITICAL (21 findings including HIGH E2 for full environment copying and MEDIUM EA2 for wording of the prohibition on tag changes). Candidate not accepted. Replace full copying with fixed variable allowlist, retain context rejection and local identity/signing context, add arbitrary-marker exclusion test. Clarify explicit requirement to leave the tag unchanged. Seven regressions in current candidate, CI rerun required; no presumed risk score.


**T12.03.08 — candidate:** Govulncheck v1.10.0 exact SHA, CI build with lock and isolated environment. Extract + binary, archive/config/SBOM checks and explicit fallback when symbols are absent. Five regressions. Network sandbox, live positive control, symbol completeness, scanner vulnerabilities and call reachability remain open. Not a runtime dependency. CI 45386658684: 504+22 PASS, both Python license records matched upstream.

T12.03.08 extended with Govulncheck self-audit (OSV of exact modules/toolchain/commit and before/after SHA-256); two additional tests, seven total. Live acceptance remains open.

T12.03.08 extended with two actual upstream Govulncheck controls with a local synthetic DB, Git blob ID checks and an eighth regression; public DB positive control remains open. CI not yet run.


**Unified remaining work (replacing separate issues #36/#40):** T12.03.08 PARTIAL: first run 45389727364 BLOCKED GO_ROOT_MISMATCH after successful build; retry with verified upstream tag. Python license evidence v0.0.38 PASS, tqdm redistribution conditions and Go binary license correspondence NOT_VERIFIED; GO-2026-6278 advisory range conflicts with source, do not close without analysis; classify all Go advisories, source/call reachability, public DB positive control, network sandbox and full Tier 1 acceptance remain open. T13 NOT_STARTED: [research and acceptance #40](https://github.com/TalonSQU/TESSERA/issues/40), pinned Codex/Harness schemas, Stop bridge not fail-closed; shared read-only core, explicit root/SHA, bounded JSON, no transcript reads, bounded repeat Stop, independent Git/CI gate; fixture and actual client acceptance. Administrative issue consolidation does not complete technical tasks. v0.0.39 CI 45388943208 504+29 PASS, E2/EA2 absent, 19 MEDIUM, 53/100, zero suppressions; main CI 45390253290 PASS, tag verified.

T12.03.08: CI 45391798766 — 513+29 PASS, GOVULN_CONTROL_VERSION BLOCKED; new candidate uses JSON build info of historical controls and verifies GoVersion against SBOM, tenth regression. Govulncheck before long Gitleaks history checks. Re-acceptance open.

**T12.03.08 execution COMPLETE:** v0.0.40 main CI 45395642625 PASS, tag verified. [Actual review](DEPENDENCY_REVIEW.en.md): 74 fallback IDs, Gitleaks 117 OSV IDs (73 shared, 44 OSV-only), separate source CVE; reachability PARTIAL. **T12.03.09 candidate:** minimum LP3 scope documented in SKILL and INTEGRATION RU/EN, no allowed-tools added; host permissions NOT_VERIFIED, CI required. T12 PARTIAL. Close finished issues/PRs and remove merged branches; track remaining work here without false COMPLETE.

**T12.03.09:** PR CI 45397038655 PASS, 514+29, SkillSpector 19 MEDIUM, 53/100, zero suppressions; host enforcement NOT_VERIFIED. **T12.03.10 candidate:** [Gitleaks contract](GITLEAKS_REVIEW.en.md), stdout, redact=100, explicit archive depth 0, bounded side-effect checks and four regressions. CVE-2026-124039 STATIC_MITIGATION_PRESENT for the exercised scenario, not NOT_AFFECTED for the binary. CI required. T12 PARTIAL.

**T12.03.11 candidate:** [Release Core local inspection](RELEASE_CORE.en.md): fixed tag SHA, direct target/name, ref/HEAD recheck, minimal Git environment, no replace objects and timeout; eight regressions, CI required. T12.03.10 PR CI 45398390191 PASS, 518+29, all four regressions, 168 files and 738 blobs without findings, five path controls PASS. T12 PARTIAL.

**T12.03.11:** PR CI 45399800597 PASS, 526+29 tests, eight regressions PASS, SkillSpector 19 MEDIUM, 53/100, zero suppressions. **T12.03.12 candidate:** [remote inspection](RELEASE_CORE.en.md), one named remote, transport scope, fixed upload-pack, minimal environment, URL/object/commit rechecks, 10 regressions; CI required. T12 PARTIAL.

**T12.03.12:** PR CI 45401945520 PASS, 536+29, ten regressions; actual HTTPS/SSH NOT_VERIFIED. **T12.03.13 candidate:** [integrated NVIDIA Tier 1](NVIDIA_TIER1.en.md), 11 groups/13 validators, pinned scanners, fixed redaction adapter, seven regressions; Semgrep NOT_RUN, certification NOT_VERIFIED, CI required. T12 PARTIAL.

**T12.03.13:** [CI 45403712350](https://github.com/TalonSQU/TESSERA/actions/runs/45403712350) PASS, 543+29, execution PASS, policy FAIL (1 HIGH, 19 MEDIUM). **T12.03.14 — candidate:** [live Gitleaks shim control](NVIDIA_TIER1.en.md) with a custom synthetic rule, clean and positive controls, stdout/stderr verification and five offline regressions; live CI required. T12 PARTIAL.

**T12.03.14:** [CI 45405865725](https://github.com/TalonSQU/TESSERA/actions/runs/45405865725) PASS, 548+29 tests; live shim control PASS, policy FAIL. **T12.03.15 — candidate:** [HIGH attribution](NVIDIA_TIER1.en.md) by exact upstream category/check_name, no suppressions or threshold changes; three regressions, live CI required. T12 PARTIAL.

**T12.03.15:** [CI 45418208676](https://github.com/TalonSQU/TESSERA/actions/runs/45418208676) PASS, 551+29, aggregate_risk_gate=1, other_high=0, policy FAIL. **T12.03.16 — candidate:** [Semgrep 1.182.0](NVIDIA_TIER1.en.md), upstream lock, local rules and live controls, required scanner row, OSV/licenses, five regressions; CI required. T12 PARTIAL.

**T12.03.16:** [CI 45419767513](https://github.com/TalonSQU/TESSERA/actions/runs/45419767513) PASS, 585 tests, Semgrep EXECUTED; 8 OSV IDs in 3 packages and 3 UNKNOWN license metadata open. **T12.03.17 — candidate:** skill Git helper hardening, timeout, absolute executable, safe errors, six regressions, no suppressions. T12 PARTIAL; CI required.

**T12.03.17:** [CI 45421559705](https://github.com/TalonSQU/TESSERA/actions/runs/45421559705) PASS, 591 tests, 53/100 and 19 MEDIUM without suppressions. **T12.03.18 — candidate:** ordinary imports in three test modules, origin and conflicting cache checks, three regressions; CI required. T12 PARTIAL.

**T12.03.18:** [CI 45423325658](https://github.com/TalonSQU/TESSERA/actions/runs/45423325658) PASS, 594 tests, AST3 6→0, SkillSpector 36/100, policy PASS, no suppressions. **T12.03.19 — candidate:** 22 editorial substitutions in six skill files, mixed tokens 22→0 by independent count; CI required. T12 PARTIAL, Semgrep CVEs and isolation open.

**T12.03.19:** [CI 45425640926](https://github.com/TalonSQU/TESSERA/actions/runs/45425640926) PASS, 594 tests, AE4=0, SkillSpector 22/100, 7 MEDIUM, policy PASS. **T12.03.20 — candidate:** required Linux namespace preflight, five offline regressions; live local synthetic PASS, GitHub CI required; scanner/file isolation and aggregate resources NOT_VERIFIED. T12 PARTIAL.

**T12.03.20:** unshare BLOCKED on GitHub Ubuntu 26.04 (CI 45427736161); explicit required Docker synthetic preflight selected without changing AppArmor, with cgroup and access boundary checks. CI required; not scanner isolation. T12 PARTIAL.

**T12.03.20:** CI 45428224320 PASS, 604 tests, Docker synthetic PASS. **T12.03.21 — candidate:** Gitleaks tracked UTF-8 stdin in Docker, host comparison, TSG1, nine regressions; CI required, history/path not isolated. T12 PARTIAL.

**T12.03.21:** CI 45432568241 PASS, 613 tests, 177 files and 1,404,601 bytes, Docker Gitleaks parity PASS. **T12.03.22 — candidate:** batched isolation of reachable historical blobs, OID, snapshot, host parity, seven regressions; CI required. T12 PARTIAL.

**T12.03.22:** CI 45434506035 PASS, 620 tests, 878 blobs / 10,952,864 bytes, 4 batches, 316.56s. **T12.03.23 — candidate:** TSP1 path rules, 10 categories, host parity, nine regressions. CI required. T12 PARTIAL.

**T12.03.23:** CI 45439256012 PASS, 629 tests, three standalone Docker Gitleaks scopes PASS. **T12.03.24 — candidate:** three exact Semgrep upstream LICENSE pins, two offline tests, wheel/RECORD awaits CI; OSV and legal compliance remain open. T12 PARTIAL.

**T12.03.24:** CI 45442813029 PASS, 631 tests, 3/3 upstream license + RECORD MATCH. **T12.03.25 — candidate:** two TSG1 workers under unchanged resource profile, three regressions, host parity retained. CI required; T12 PARTIAL.

**T12.03.25:** CI 45448926511 PASS, 634 tests, history 243.73s/911 blobs. **T12.03.26 — candidate:** integrated Gitleaks Docker, exact NVIDIA contract, staged snapshot, bounded output, cleanup, eight regressions; CI required. T12 PARTIAL.

**T12.03.26:** CI 45453412802 PASS, 642 tests, integrated Gitleaks Docker controls PASS. **T12.03.27 — candidate:** standalone Bandit Docker, seven wheels, exact host parity, four regressions. CI required; T12 PARTIAL.

**T12.03.27:** CI 45460535618 PASS, 649 tests, Bandit Docker host parity PASS. **T12.03.28 — candidate:** NVIDIA Bandit Docker, exact contract and coverage, receipt, six regressions; CI required. T12 PARTIAL.

**T12.03.28:** CI 45465436002 PASS, 655 tests, integrated Bandit Docker controls PASS. **T12.03.29 — candidate:** SHA-256 for two configurations instead of SHA-1, no suppressions, two regressions; CI required. T12 PARTIAL.

**T12.03.29:** CI 45468107315 PASS, 657 tests, Bandit HIGH 2→0. **T12.03.30 — candidate:** safe Bandit coordinates and exact parity, six regressions; CI required. T12 PARTIAL.

**T12.03.30:** CI 45470763020 PASS, 663 tests, all 173 coordinates. **T12.03.31 — candidate:** standalone SkillSpector Docker, 74 packages, exact parity, eight regressions; CI required. T12 PARTIAL.

**T12.03.31:** CI 45475253034 PASS, 671 tests, standalone SkillSpector Docker exact parity. **T12.03.32 — candidate:** NVIDIA SkillSpector Docker, exact contract and receipts, five regressions; CI required. T12 PARTIAL.

## T19 — Speed up required checks

T19.02 candidate: [parallel CI checks](CI_PERFORMANCE.en.md), required validate retained. Assess speed from actual wall-clock, queue and runner-minutes; no existing required checks removed. Full CI and measured result still required. Accept only after v0.0.67 and its exact tag are verified.

## T18–T20 — continuous work, speed and the third skill

Owner decision 25 November 2026: develop catalog and all approved skills in parallel, continue independent tasks while waiting, prioritize GitHub speed, native tools and simplicity; all skills support local mode. Repository Workflow approved. See [PARALLEL_WORKFLOW](PARALLEL_WORKFLOW.en.md), [TECHNICAL_DEBT](TECHNICAL_DEBT.en.md), [RESEARCH_REGISTER](RESEARCH_REGISTER.en.md).

| Stage | Goal and acceptance | Candidate status |
|---|---|---|
| T18.01 | Independent tasks, one integration queue; exact SHA, late VERSION, worktree preservation | PARTIAL — local probes; GitHub in progress |
| T18.02 | Debt register, review tasks/PR/branches/CI/tags each cycle; evidence-based closure | PARTIAL — protocol and snapshot |
| T18.03 | Native Issue dependencies and GitHub profile without duplication; local register | NOT_VERIFIED |
| T19.01 | GitHub Actions timing baseline, critical path and queues | PARTIAL — two measured runs |
| T19.02 | Parallel history and other check jobs; fail-closed validate, preserve full acceptance | PARTIAL — PR #68 PASS and merged; main CI pending |
| T19.03 | Measure p50/p95, first feedback, runner-minutes, cache/affected checks only with evidenced equivalence | NOT_STARTED |
| T20.01 | Repository Workflow 0.0.1, bilingual method, local planner and tests | PARTIAL — catalog and tag accepted; actual host use remains open |
| T20.02 | Bootstrap, actual Codex/Harness, Windows/Linux, GitHub/LOCAL, evals and independent release | NOT_VERIFIED |

T06: pin/update checked in bounded T10 scenarios; actual hosts and independent tags remain open. T07: source ZIP and independent verification implemented in T09; live attestation applies to v0.0.21, later packages and platforms are not automatically verified. T12 PARTIAL. T16: independent VERSION/changelogs and CI v0.0.66 confirmed; namespaced tags, protection and independent release open. Project Audit PR #67 being corrected; not accepted until full CI. Do not preassign future microversions.

**Reconciliation 25 November 2026:** v0.0.67 main CI 45579382735 PASS and exact annotated tag; PR #68 CI 45580026868 PASS, merged as a8d54510b06d47da2b0d872cb067caee99ad598d. v0.0.68 main CI and tag still required. Project Audit 0.0.1 already in main; actual agent and separate tag NOT_VERIFIED. Repository Workflow 0.0.1 is a candidate, not an independent release.

**T16/T19/T20 reconciliation:** main v0.0.68 CI and exact tag PASS; PR #69 PASS and merged. Repository Workflow accepted in catalog, main v0.0.69 CI pending. v0.0.70 candidate: independent skill preflight/report, bounded test process (13/13 locally). T16 PARTIAL: namespaced tag protection WAIT_OWNER, actual independent tagging and publication not performed. T19.02 accepted and verified; T19.03 open. TD12 PARTIAL, see [register](TECHNICAL_DEBT.en.md). Project Audit inventory 0.0.2 is next candidate.

**Reconciliation:** T20.01 Repository Workflow source accepted, main v0.0.69 CI and exact tag PASS. T16/TD12 PR #70 PASS and merged; independent tags and runtime open. Project Audit 0.0.2 / v0.0.71 candidate [Inventory Engine](../skills/project-audit/references/INVENTORY.en.md), separate check plan, Git Inspector separate level II candidate (13/13 Linux); full CI required. TD04: main v0.0.69 625 s, catalog longer than history; investigate actual critical path.

**v0.0.72 reconciliation:** v0.0.70 main CI and exact tag PASS; PR #71 accepted, Project Audit 0.0.2 in catalog (v0.0.71 main CI and tag still required). T19.03 — three required groups candidate retaining validate; see [CI_PERFORMANCE](CI_PERFORMANCE.en.md). T16/TD03 WAIT_OWNER; local plans and tag inspection accepted, independent tagging not performed. Next Project Audit component — Git Inspector. Actual speed and full candidate CI remain open.

**v0.0.73 reconciliation:** TD03 configuration COMPLETE after owner change. T16 independent publication candidate in existing tag job (13/13 local tests), actual refs and CI pending. T19.03 PR #72 PASS and merged, 579 s vs 589 s on different snapshots, main CI and repeated measurement required. Project Audit 0.0.2 / v0.0.71 verified, Git Inspector 0.0.3 separately prepared; next integration slot after T16.

**Recovery reconciliation:** v0.0.73 required checks and catalog tag PASS; independent tags FAIL twice, T16/TD02 BLOCKED. Narrow v0.0.74 candidate, 19/19 local, full CI and actual refs required; do not weaken TD03. Git Inspector PR #74 (CI PASS) deferred with branch retained, assign next number after recovery. Evidence Core 15/15 Linux separately prepared. Repository Workflow 0.0.2 17/17 Linux next independent slot. Native Windows and agent acceptance open.

**v0.0.74 review:** PR #75 CI PASS, main ddab826e5a17641e0f475ecc63193f412065e28e, run 45603880522 validate and annotated catalog tag PASS; independent refs absent, publish FAIL `PUSH:1:UNCLASSIFIED`. TD02/T16 BLOCKED; v0.0.75 candidate selects sequential creation in advance, 23/23 Linux; full PR/main CI and four exact refs required. TD03 unchanged. Ordinary PRs await recovery; isolated development and practical pilot continue. See [VERSIONING](VERSIONING.en.md).

**25 November 2026 — Windows checks and client acceptance.** Main v0.0.75 `115f79daae5886606261cb59c4d5ab2fd045f173`, run 45610045044: all required checks PASS, exact catalog tag `8dfc6a1ec587c3bea4ee16a6e120b16a186cc420`; first historical skill tag REMOTE_REJECTED even sequentially. T16/TD02 BLOCKED; no weakening protections, ordinary merges await recovery. Windows: [plan](WINDOWS_TESTING.en.md), #74 candidate includes native Python 3.14 job and #80 fix; full candidate acceptance NOT_VERIFIED. Owner report: Codex 3/3 installs pinned to v0.0.74, Microversion Release 38/38, Repository Workflow 13/13, Project Audit FAIL (#80); actual agent discovery and use unconfirmed. TD17 [#81](https://github.com/TalonSQU/TESSERA/issues/81) — inherited Git context. #76–#78 remain open. Pilot documentation in a separate branch.

## Recovery reconciliation — 25 November 2026

Main v0.0.76 was accepted from PR #74 at SHA `9599367afa1aad2f29f0640fc94da5ae8e473cee`. Main CI 45645609722 completed SUCCESS, including Windows, history, source, catalog, validate and annotated-tag jobs. Root `v0.0.76`, `microversion-release/v0.0.2` and `project-audit/v0.0.3` are annotated and point to that SHA. Local VERSION and GitHub VERSION match at 0.0.76; local main matches origin/main and the working tree is clean.

T16/TD02: four missing historical independent tags were restored by the owner from an isolated clone after PLAN_ONLY; the publisher returned `TAG_REFS_VERIFIED`, and every ref and peeled commit was checked. The failed job in run 45610045044 was rerun successfully; #83 is closed. PR #74 was merged and its branch deleted. Candidate Windows acceptance passed 715 tests with 7 platform skips; run 45645609722 confirms the Windows job. #80 and #82 are ready to close with local and CI evidence.

## Latest reconciliation — 25 November 2026

Local `main` and GitHub `main` matched at version `0.0.79`, commit `a2a6af6b66e9cd6e5b28ccb227245f3a13389098`. Main CI [45663571704](https://github.com/TalonSQU/TESSERA/actions/runs/45663571704) completed successfully; annotated `v0.0.79` and `repository-workflow/v0.0.2` point to that exact commit. The tag job ran `release_report.py --verify-remote`; a separate local `--verify-ci` stopped with `GIT_CONTEXT_UNSAFE`, so T09.04 remains PARTIAL.

TD02/T16: four historical skill refs and source commits were confirmed; #83 is closed. TD13/#76: the official wheel checker was accepted in v0.0.77 and CI installed the same verified local file; wheel provenance does not automatically carry to future versions. TD14/#77 is closed against the exact main SHA, completed CI and accepted Security Policy Verdict, with no threshold changes. TD15/#78 remains open until this bilingual update is accepted. TD17/#81 remains open: an isolated Codex CLI test rejected a downgrade, but file reads were blocked by policy; file-backed activation, enforcement, update/rollback and real client acceptance remain NOT_VERIFIED.

Project Audit Evidence Core was accepted in `0.0.78` and `project-audit/v0.0.4`. The Repository Workflow planner was accepted in `0.0.79` and `repository-workflow/v0.0.2`: its 17 focused Windows tests passed; full main CI and exact tags were confirmed. Actual skill use in Codex and DeepSeek Harness, T03–T05/T13 and T20.02 remain NOT_VERIFIED.

**Practical pilot P0:** [acceptance of all three skills](AGENT_PILOT.en.md), v0.0.80 and exact independent tags; new disposable Codex/Harness sessions first, then T13 and mandatory gate. Prior T16 and #77 blocks are historical snapshots. TD04 — bounded history review deadline; TD17/#81 — safe client integration; do not substitute instructions for tests.

## Reconciliation 26 November 2026 — verified v0.0.81 and TD17 candidate

Main v0.0.81, commit `2a72e24fd054fc66f33d060be12cccd764207c05`, CI 45768407720 SUCCESS (six jobs), annotated tag object `8aa872d87b04b41a8337636c421763ee080efdd8` points to that commit. PR #88 merged; its head branch was automatically deleted. Local synchronization in this session NOT_VERIFIED.

TD17/#81 PARTIAL: candidate Microversion Release 0.0.3 adds name-only diagnostics and rejection of orphaned indexed variables without modifying the environment. Isolated extracted-logic check 6/6 PASS; full candidate tests and actual Codex remain open. TD15/#78 PARTIAL: main table and pilot accepted, but individual README/roadmap historical or stale status text still requires reconciliation. TD04: v0.0.81 main CI PASS, 480 s deadline accepted; sustained acceleration unproven. See [research](RESEARCH_REGISTER.en.md).

## Reconciliation 26 November 2026 — accepted v0.0.82, DELTA candidate

Main v0.0.82 `10ad9905ef2e51e00f2a04723a94cf6b9f78522e`, CI 45773757137 SUCCESS 6/6, exact annotated v0.0.82 `ee7ae8047b6d6d085d7d9beb481eadc83ed5ea4c` and microversion-release/v0.0.3 `646f9cfbfb3370bdc4ec804475ba203532e215ee` point to that commit. PR #89 merged, head deleted. TD17/#81: diagnostics accepted, least-privilege invocation and actual Codex NOT_VERIFIED. TD15/#78: reconciled Project Audit README/roadmap and stale statuses, refreshed pilot pin; close after CI and exact tag of this change. Project Audit level IV PARTIAL: DELTA planner candidate 0.0.5, 14/14 isolated Linux tests; no automatic evidence reuse, graph collection or persistence. TD04: separate candidate with synthetic scanner/real Git test, full CI required. Local sync not verified; client acceptance P0.

## First finished 0.1.0 release

[Release gate G01–G12](RELEASE_0_1_0.en.md): owner priority, three approved skills, actual client acceptance, exact tags and current attestation. This entry does not complete stages. No dummy microversions; current CI profile candidate requires integration and checks.

## Reconciliation 26 November 2026 — approved 0.1.0 scope

v0.0.84 accepted: df8116f35fdfe2ccb7ee4a4316053455c407d3e9, CI 45834594641 SUCCESS 6/6, exact annotated tag object 7a1d8d334612fe6c8b60c63ecb4b73a75a763c08. Ruleset 27932550 squash only. Owner approved three basic skills, mandatory enforcement and GitHub Immutable Release with attested ZIP. T13/G06 PARTIAL: Microversion Release 0.0.4 Completion Gate/Guarded Run candidate, 26/26 Linux PASS, actual host/Windows NOT_VERIFIED. #81 OPEN; outer control mandatory, no sandbox weakening. [G01–G12](RELEASE_0_1_0.en.md). TD04/RW05 separate candidates; immutability still needs owner verification.

## Reconciliation 26 November 2026 — #92 accepted, next guard candidate

PR #92, exact head 5e770ebf66af9d2758b9df026229794e2932c15b, run 45852127083: all five mandatory PR jobs PASS. Squash commit feaa3d211221ef0301edf45571f312d2637b0341; main run 45859420735 still needs verification and two exact annotated tags. SkillSpector 26/26 Microversion Release files fully inspected, 100%; integrated Tier 1 execution PASS, policy verdict Microversion FAIL (11 HIGH, 24 MEDIUM, 0 CRITICAL), Audit FAIL (1 HIGH — aggregate risk gate, direct 55, 0 direct HIGH), Workflow PASS (0 HIGH, direct risk 30). G09 OPEN: execution PASS is not findings remediation, no suppression. Owner reported Node 24.18.0 / npm 12.0.2; npm manifest @deepseek-ai/dsh 0.2.2-rc.5 requires Node >=24.9.0. Actual Harness not launched. GET immutable-releases returned enabled:false, enforced_by_owner:false — G12 BLOCKED pending enable and repeated verification. G06 Microversion 0.0.5 candidate requires exact --expected-version; 4 new test methods. G07 Audit 0.0.6 protects mutating fixture setup, likewise Microversion; 2 regression methods total. New isolated fixtures pass only explicit allowlist. All new tests require CI; actual client acceptance #81 open. TD04/RW05 separate candidates; preserve occupied branches/worktrees.

## T21 — Project Cleanup, fourth skill (27 November 2026)

Owner-authorized. Independent [PC01–PC06 plan](../skills/project-cleanup/references/ROADMAP.en.md): inventory, safe exact plan, execution/recovery, Git/GitHub storage, prevention/retention, actual clients. Initial 0.0.1 candidate: 18/18 Linux tests, exact source/test blobs, native Windows/full CI pending. No mandatory external tools. T21 PARTIAL; original three-skill 0.1.0 scope does not establish new-skill acceptance.

## 2026-11-27 — current reconciliation 0.0.90 / RW05

v0.0.90 main CI 46001257853 6/6 PASS, exact tags v0.0.90 and project-cleanup/v0.0.1 → 79f369b6f817976c2d0b1f026ed86f00be045860, Project Cleanup tree f545939f00975dbceaf6536d8c61ecb04b8cea5a; PC01 native CI Linux 21 PASS, Windows 20 PASS + FIFO SKIP. Clients open. RW05 candidate 0.0.3 — read-only reconciliation, 21/21 Linux; integration CI required. PC02 separate Git-aware candidate 8e55f2bee4de780c5599bc4556d02e97f754b634, 19/19 Linux, no common version assigned. Plans are not deletion authority; PC03–PC06 open.


## Current 0.1.0 readiness review — 27 November 2026

Last fully accepted engineering release v0.0.91, main 85bd362067b5a2c8dc94ab0a550990281b80d1ee, CI 46006227100 6/6 PASS; annotated catalog tag be2a4605bee0772454c4690c9b3dcfe51e39b323 and repository-workflow/v0.0.3 ce833071628b1bc60d70b9806de9651d9dc6d4e5 → exact main. Four skills: Microversion 0.0.6, Audit 0.0.6, Workflow 0.0.3, Cleanup 0.0.1. PC02 candidate 0.0.2 (28/28 isolated Linux PASS). Original matrix above contains historical criteria, not current statuses. The four-skill product release also requires PC01–PC06 without weakening G01–G12.

| Group | Current assessment | Closure condition |
| --- | --- | --- |
| G01/G02 | PASS for v0.0.91, 0.1.0 NOT_RUN | exact candidate/main/tags, full CI |
| G03/G04 | PARTIAL | scoped pin/update/rollback in both clients, preserve local edits/other skills, gh metadata warning |
| G05/G06 | BLOCKED on client evidence | fresh Codex explicit/implicit, actual authorized Git fixture without scrubbing GIT_*, Harness AUTO_USE and Stop/guard, owner-approved isolated hook only |
| G07/G08 | PARTIAL | actual client E/RW scenarios, independent work, actual occupancy, recovery |
| G09 | OPEN | 18 direct HIGH (7 Microversion + 1 Audit + 1 Workflow + 9 Cleanup), 0 CRITICAL occurrences in v0.0.91; all four raw policies FAIL, independent disposition of each cause, no suppression |
| G10/G12 | NOT_RUN | exact v0.1.0 dispatch, attested ZIP, independent gh verification, draft→immutable publication; owner setting ENABLED reported, recheck before release |
| G11 | OPEN | #81, three old branches: result preservation/actual occupancy, no destructive shortcuts |
| PC01–PC06 | PARTIAL | PC01 native CI, PC02 advisory 28/28 Linux pending native CI; PC03 execution/recovery, PC04 counters, PC05 budgets, PC06 client NOT_VERIFIED |

Do not assign 0.1.0 before readiness conditions are fulfilled. 0.0.99 is not a deadline. Priority: PC02 native CI, verifiable PC03 execution (explicitly authorized disposable fixtures only), G09 dispositions, focused client acceptance, Git/GitHub storage and prevention, independent release preflight. History scan approaching cap: PR #98 1642/2048 distinct blobs (406 reserve), container 274.9 s, parity PASS, zero findings in scope. Change limits only after measured capacity and regression, never reduce coverage. Parallel work allowed, common versions assigned sequentially.

## 2026-11-27 — UP01: addressed and catalog-wide operations

Owner explicitly required install/update of one, several and all skills. Four modes: install + --skill, update + repeatable --skill, install + --all, update + --all. Install does not replace differing existing trees; update adds missing only in the selection, skips identical, replaces outdated only after proven preservation, downgrade separately agreed. Unselected skills are not read by resolver (except common catalog schema), modified or removed. Unknown/duplicate/mixed/empty selection BLOCKED, missing catalog no fallback. 15/15 exact Linux isolated mocked API tests 0.009 s; source blob 5d394edb79bc7fee76502cadfc93cd123e752068, tests 8c821cbb1fdf5250ed72787b91a1ddada9aaf47b. Native/live API, production profile updater, actual client no-op/rollback and inclusion of CATALOG/UPDATE/resolver in attested ZIP open. UP01 not accepted. 0.0.93 main exact SHA 168ccae683e92ed13fba141c6654201765cb2e3a, CI 46033970329 6/6 PASS, tags 43632297d99f515ade8251868a5255561b5d1db1 / b2659b8a68433eaa56d0edaaeda1de3d0faf72a5. Microversion 0.0.7 Windows 81/81, root Windows 749 PASS+7 SKIP; G09 20 HIGH/0 CRITICAL occurrences, all four raw FAIL, no suppression. Main history 1629/2048 distinct blobs, 25838171 bytes, 434.49 s container parity PASS, zero findings in scope. Separate TD04 candidate remains; #81 OPEN. 0.1.0 BLOCKED until G01–G12, PC01–PC06 and UP01.

## 2026-11-27 — restore release gate after 0.0.94

PR #101 exact 23311503daf73bdee2430a14127a0167bcb60171 CI 46038347655 5/5 PASS; squash 346a28001263dffe09920f96821a2170de68a4be. Main CI 46042052275 Windows job 140651970098 FAIL: Project Cleanup test_git_marker_changed_during_plan, 49 executions = 46 PASS + 1 FAIL + 2 FIFO SKIP. 0.0.94 not accepted; never create a retrospective tag. Stable verified baseline v0.0.93. UP01 code in main but latest tagged index still absent. Candidate 0.0.95 / Cleanup 0.0.3: actual marker substitution without clock assumption, separate mtime injection, disappeared marker, zero inode/hardlink refusal, repeated ordinary-root check. No skipped Windows test or removed safety checks. TD04 batch reads exact source 4cfe6f756f79daa90082f288d63a3cfca1c36cde and tests 760ae6ce2b4eea1824964f23cec5c2923e1e81e5; unchanged caps, digest, host/container parity. Linux/Windows/full history CI pending. UP02 profile-plan separate unpublished branch. G09/#81/UP01/PC03–PC06 remain open; 0.1.0 BLOCKED.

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

PR #118 was squash-merged: main `e5b67c75cd20efd15d0589c1467f9aad48db908f`, CI run `46293343373` completed successfully for all required jobs, and annotated `v0.0.111` was published to the same commit.

Verified four independent annotated tags and skill trees against catalog v0.0.110. Updated Project Cleanup pilot pin from 0.0.2 to 0.0.3 and corrected the English skill count. Added a consistency check against CATALOG.json and VERSION. Reviewed gh 2.105.0 source: even with --dir the installer calls RecordInstall and the lockfile is under UserHomeDir. Remote installation requires a separate test account/VM; initial Codex diagnostics require no install. Two tests were added. Historical snapshots retained. This stage is accepted; client skill acceptance, #81, and Immutable Release 0.1.0 remain separate open gates.

## Isolated pin and staged update acceptance (0.0.113)

Official `gh 2.105.0` installed all four skills in a separate temporary profile from independent exact refs; `gh skill list` confirmed four `pinned=true` entries. `gh skill update --dry-run --all` skipped all four without changes. In a staged profile, `--unpin --all` updated an old skill to `main` and cleared the pin; this is not accepted as a safe catalog update. UP01/G03/G04 remain PARTIAL pending exact resolver/apply/rollback and a real client run.


## 2026-12-12 — self-use and extended project contracts

- [#183](https://github.com/TalonSQU/TESSERA/issues/183): mandatory TESSERA self-use, DF01–DF06, v0.1.22 baseline; proven tool execution separate from activation/behavior/enforcement. Retain P0 #159, one integration slot, no circular certification. Self-use does not replace independent verification or portability.
- [#180](https://github.com/TalonSQU/TESSERA/issues/180) VITRA: living architecture presentation of TESSERA from current snapshot, new projects from 0.0.0; PLAN/REPLAY/LIVE/HISTORY, verifiable source/trace/metrics. #164 owns design and UX, #165 metrics and observability. READY planning / WAITING implementation.
- Deep Research DR01/DR03/DR05 (#181/#183): skill 0.0.1 / catalog 0.1.59 candidate. Bilingual workflow, citation map, 10 prepared tests; CI, tag and actual acceptance pending. DR02/DR04/DR06/DR07 remain open; keep #181 open. No second research register.
- [#181](https://github.com/TalonSQU/TESSERA/issues/181) Deep Research and [#182](https://github.com/TalonSQU/TESSERA/issues/182) Naming Studio: research and naming across projects, reuse #166 and #163/#164. #162 PD11 — shared dispatcher, no monolith. #163 PB07–PB11 — runnable MVP, research preservation, actual design and VITRA. Detailed research records in Issues; transfer applicable sources/decisions with history into [RESEARCH_REGISTER](RESEARCH_REGISTER.en.md), not treat links as complete archival. READY planning / WAITING implementation. #176 shared resource constraints. No additional write streams outside the budget.


### 2026-12-12 — Design Asset Pack

- [#187](https://github.com/TalonSQU/TESSERA/issues/187) — DA01–DA07, mandatory actual visual design archive under #164 UX02: individual images of every applicable element and state, full compositions/themes/sizes, actual source masters, tokens, offline gallery, manifest/hash/rights and restore. #162 DESIGN_PACK routing, #163 MVP consumes approved archive, #180 shared identity, #183 TESSERA self-use. No description-only archive or runtime mock substitution; N/A for inapplicable elements. Reuse catalog archive primitives only with proven compatibility; never weaken gates. [Research](RESEARCH_REGISTER.en.md). READY planning / WAITING implementation; retain P0 #159 and single integration slot.


### 2026-12-12 — continuation and team collaboration

- [#162](https://github.com/TalonSQU/TESSERA/issues/162) PD12 Project Continuity: exact state/goal recovery, criteria/missed gates, dependency readiness, execution/checkpoint; PD13 Research-to-Roadmap: #181/#166/#141 evidence→decision→existing/new task→experiment/adoption or roadmap/reject with research retained; PD14 Team Coordination: owner/roles/acknowledgment, read/write/resource conflicts, actual handoff and safe local/GitHub/hybrid integration. First read-only prototype `tools/plan_team_work.py` reuses planner, 11/11 synthetic tests in isolated Linux and actual own-use derived snapshot; CI/Windows and actual team claims NOT_VERIFIED. [Research](RESEARCH_REGISTER.en.md). Actual reservation/context recovery and research integration remain. Retain P0 #159, #183 self-use and one integration slot, no new Harness.
