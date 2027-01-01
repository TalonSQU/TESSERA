# Research and engineering decision register

[Русский — оригинал](RESEARCH_REGISTER.md)

### 31.12.2026 — statuses and branch protection (#162)

**Facts.** The [commit statuses API](https://docs.github.com/en/rest/commits/statuses) describes a separate combined status with success, pending, failure and error states. The [branch protection API](https://docs.github.com/en/rest/branches/branch-protection) and [ruleset rules](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets) describe required checks and possible app sources. Reading main protection through the connector returned 403 Resource not accessible by integration. The combined status for PR #411 head contained zero statuses. This does not establish the absence of required rules.

**Decision.** Classify supplied statuses separately from check runs while retaining policy and source uncertainty. Full rule, source and current SHA verification remains a separate task requiring settings access. Live use of the new classifier and equivalence to GitHub's merge decision remain unverified.

## 2026-12-27 — local tool selection

The [tool map](TOOLCHAIN.en.md) connects the proposed tools to tasks and existing helpers. Playwright, Lighthouse CI and axe-core documentation informed the choice to read existing reports. A local analyzer handles basic logs. [Playwright](https://playwright.dev/docs/getting-started-mcp), [Lighthouse CI](https://github.com/GoogleChrome/lighthouse-ci), [axe-core](https://github.com/dequelabs/axe-core), [SQLite](https://www.sqlite.org/whentouse.html), [k6](https://grafana.com/docs/k6/latest/). Engine versions and execution in target projects require separate pilots. No external code was copied.

## 2026-12-26 — TESSERA installation and updates in Codex

The [research and audit](CODEX_INSTALL_RESEARCH.en.md) compare UP02, native Codex Plugin distribution, verified ZIPs and actual activation. Complete safe updates and add a thin interface. Implementation [#280](https://github.com/TalonSQU/TESSERA/issues/280) is P1 and depends on P0 [#159](https://github.com/TalonSQU/TESSERA/issues/159). Signed ZIP evidence applies to v0.2.0; production updates and Plugin migration remain NOT_VERIFIED.

The [read-only cache check](CODEX_INSTALL_RESEARCH.en.md#plugin-cache-check) for #280 does not establish safe updates or migration.

## 2026-12-20 — interactive SVG figures

The [roadmap and handoff](INTERACTIVE_FIGURES_ROADMAP.en.md) describe implementation
status, limits, checks and criteria for continuing.

The target user adds an editable lightweight illustration to an interface,
documentation or an empty state. Demand for this specific solution remains
a hypothesis. Public interest in similar tools is a category signal that needs
validation on real tasks.

| Approach | Decision |
| --- | --- |
| Ready interactive figures | Useful for quick integration. Started with three compositions and a shared API. |
| Full interface component set | Increases maintenance. Deferred until demand is established. |
| Description-based generation | May speed up scene creation. Requires quality and input validation. |
| Full 3D rendering | Adds dependencies and device requirements. SVG projection suffices for current scenes. |
| General animation | Useful for transitions. Figure motion is calculated from scene geometry. |

[WCAG 2.3.3](https://www.w3.org/WAI/WCAG21/Understanding/animation-from-interactions)
supports disabling nonessential animation. [Heer and Robertson](https://idl.uw.edu/papers/animated-transitions)
studied transitions in data visualization. Transfer to decorative figures remains
unverified. Before expansion, run a 12-task matched pilot measuring time, success,
accessibility, size and performance.

Summary of November 2026 research for TESSERA. Primary-source links are for review; third-party solutions are not mandatory dependencies. Published experiments were not reproduced. Links not rechecked are not published; names remain further research candidates. Actual verification status belongs to roadmaps and debt register.

## 21 December 2026 — visual review

- Decision for evaluation — extend Design Direction with a local review procedure and optional screenshot integrity checks. Keep the existing design system and user flows.
- The observed problem is cosmetic changes without evidence of improvement. Demand, cost savings and quality gains remain unverified. Evaluate comparable tasks with fixed inputs, independent review and measured time.
- Use accessibility standards and manual keyboard checks alongside controlled captures. A matching hash proves byte integrity only. Record missing evidence explicitly.
- Scope, limitations, acceptance criteria and next steps are maintained in the [direction roadmap](DESIGN_DIRECTION_ROADMAP.en.md). No external product is a runtime dependency.

## Repository Workflow
- 16.12.2026 primary sources refreshed: [DORA trunk-based](https://dora.dev/capabilities/trunk-based-development/) and [CI](https://dora.dev/capabilities/continuous-integration/) support short-lived branches/small batches and fixing broken CI first; no TESSERA-specific speed claim. [GitHub concurrency](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-workflow-concurrency) replaces pending work by default; queue:max can hold up to 100 pending, waiting order is not dispatch order. [Merge queue](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/configuring-pull-request-merges/managing-a-merge-queue) verifies combined merge groups and requires separate merge_group triggers. [REST best practices](https://docs.github.com/en/rest/using-the-rest-api/best-practices-for-using-the-rest-api) favor events, bounded polling/conditional requests and serial mutations; do not assume connector ETag support. [Issue dependencies](https://docs.github.com/en/issues/tracking-your-work-with-issues/using-issues/creating-issue-dependencies) supports native relationships; reuse existing source. Decision: one integration slot, retain held WIP, portable next-action selector with explicit research fallback, no new queue/manager or daemon. Availability and effects not measured. #162 #176 #183.
- GitHub Flow + short-lived branches and trunk-based integration; stacked PR only for actual dependencies, no permanent develop. Monorepo with independent versions. Worktrees separate files but not all refs/resources: [Git worktree](https://git-scm.com/docs/git-worktree).
- Native [Issue dependencies](https://docs.github.com/en/issues/tracking-your-work-with-issues/using-issues/creating-issue-dependencies), [merge queue](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/configuring-pull-request-merges/managing-a-merge-queue?apiVersion=2022-11-28) (organization), [required checks](https://docs.github.com/en/pull-requests/how-tos/merge-and-close-pull-requests/troubleshooting-required-status-checks?apiVersion=2022-11-28), [gh pr merge](https://cli.github.com/manual/gh_pr_merge), [concurrency](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-workflow-concurrency), [dependency caching](https://docs.github.com/en/actions/concepts/workflows-and-actions/dependency-caching), [reusable workflows](https://docs.github.com/en/actions/concepts/workflows-and-actions/reusing-workflow-configurations). Investigate new queue, parallel steps, Actions lockfiles and event listening on actual account; do not assume availability.
- Analogues: [Superpowers](https://github.com/obra/superpowers) — worktree, TDD, task separation; [Spec Kit](https://github.com/github/spec-kit) — specifications and dependencies; [Beads](https://github.com/gastownhall/beads) — ready work; [Worktrunk](https://github.com/max-sixty/worktrunk) — worktrees; Git Workflow Skill, Agent Collab, Task Orchestrator, Vibe Kanban — candidates. No mandatory installation.
- [Changesets](https://github.com/changesets/changesets) and [Release Please](https://github.com/googleapis/release-please) — separate change intent from release; [Nx affected](https://nx.dev/docs/features/ci-features/affected) — impact analysis. Keep TESSERA microversion policy and minimal tools.
- [Effective Strategies for Asynchronous Software Engineering Agents / CAID](https://arxiv.org/abs/2603.21489), [AsynCodeBench](https://arxiv.org/abs/2609.32662), [ParallACT](https://arxiv.org/abs/2611.00314): scopes, dependencies, coordination and semantic conflicts. NP-Bench — source to recheck. Do not transfer experimental figures to TESSERA without benchmarks.
- Local Git probes (25 November 2026, 5/5 in earlier execution): early shared VERSION conflicts; late assignment and serial squash/tag work; textually clean merge can break behavior; worktrees separate files but share tags; atomic push of conflicting tags to a bare remote rejects the entire set. Live GitHub atomic push/Rulesets not verified.

## Project Audit
- Analogues project-audit-skill, Codebase Audit, Repo Audit, All Audits, OpenAudit: method, inventory, independent challenge, modularity and reports. No mandatory copying of third-party skills.
- Inventory/retrieval: scc, ripgrep, Tree-sitter, ast-grep, Repomix, Ctags, SCIP/LSP; architecture: CodeScene/Code Maat, SonarQube, ArchUnit, dependency-cruiser, Import Linter, Madge, Joern, CodeQL; language profiles Ruff/mypy/Pyright, Clippy, ESLint/Biome, Staticcheck, clang-tidy, PMD, Roslyn, ShellCheck. Prefer native tools; others optional.
- Security: Gitleaks, Bandit, Semgrep, Govulncheck, OSV, Syft/Grype, Trivy, OpenSSF Scorecard; ISO/IEC 25010 quality model, NASA bidirectional traceability, NIST SSDF; no certification claim. Dynamic checks and indirect prompt injection protection. Tool output is not proof of CVE applicability.
- [RIG](https://arxiv.org/abs/2601.10112), [How Should Agents See Code?](https://arxiv.org/abs/2611.07286), [Agent Retrieval Bench](https://arxiv.org/abs/2607.24882): component/test maps, varied code views, adaptive context retrieval and no relevant context. RepoReason/RepoProbe, TraceLLM/TraceDev, Graph2Env — further review. Seven logical graphs: structure, semantics, dependencies, requirements, checks, history, evidence; no mandatory graph database.
- [VerifierBench](https://arxiv.org/abs/2610.28679), SWE-ABS, CR-Bench-v2, ReviewBench: verifier quality, negative controls, separate precision/recall, evaluate novel findings. Property/metamorphic/differential/fault injection/fuzz/mutation/contract/model checking/symbolic execution/slicing — optional profiles, Hypothesis, fast-check, cargo-fuzz, Schemathesis, Pact, Z3, TLA+/TLC.
- Looping Is Not Reliability, Graph2Env, SpecBench: bind results to snapshot, environment and configuration; identify workflow weaknesses. DELTA only with sufficient dependency map; one commit SHA is insufficient for a dirty tree. Historical CI does not verify a new snapshot.
- [SkillsBench](https://www.skillsbench.ai/) — compare with/without skill; NVIDIA Tier 1 static-only; Runtime Skill Audit and MalSkillBench — actual behavior research. Actual behavior evals required; no Tier 2/3 or mandatory paid APIs. Metrics: recall, precision, false COMPLETE, evidence accuracy, coverage, stale evidence, source integrity, resume, tokens and time. No opaque aggregate score.

## Adopted direction
Minimal portable skill → deterministic helper → extensions only when useful. Project Audit FAST/FULL/DEEP then DELTA; 30 directions, 20 eval scenarios, traceability, evidence core, coverage and challenge. Repository Workflow local and GitHub profiles, DAG and ready work, late version, native CI, debt, safe bootstrap, 20 eval scenarios. Details and limitations: [parallel process](PARALLEL_WORKFLOW.en.md), [debt register](TECHNICAL_DEBT.en.md), [Repository Workflow](../skills/repository-workflow/references/ROADMAP.en.md).

## Research 26 November 2026 — TD17/T13, TD04, Project Audit, Repository Workflow

- **TD17:** [Codex Windows sandbox source](https://github.com/openai/codex/blob/main/codex-rs/windows-sandbox-rs/src/sandbox_utils.rs) injects safe.directory using GIT_CONFIG_COUNT/KEY/VALUE. [Upstream issue #63115](https://github.com/openai/codex/issues/63115) describes ten Windows Desktop config pairs and missing empty values. This user report does not establish the cause in the specific TESSERA profile. Never remove variables automatically or accept arbitrary config overrides; diagnose names, then study a native safe host interface. Do not publish keys/values or security state. Actual acceptance remains open.
- **T13:** [Codex hooks](https://learn.chatgpt.com/docs/hooks) and experimental [dsh-hooks-codex](https://github.com/deepseek-ai/deepseek-harness/blob/master/packages/experimental/hooks-codex/README.md) suggest researching one portable Stop/PreToolUse/PostToolUse protocol; experimental compatibility is not release enforcement. Test permissions, errors, repeated invocation and missing hooks; retain independent Git/CI gate. Do not enable plugins automatically.
- **TD04:** [git cat-file --batch](https://git-scm.com/docs/git-cat-file) reduces read subprocesses. Disposable Linux fixture, Git 2.47.3, 256 unique blobs, 74050 bytes, three repetitions: median individual cat-file 0.50815 s, batch 0.01379 s (~36.8x read only). Exact bytes, order, type, length and SHA-1 checked 256/256. Prototype without Gitleaks, not a CI benchmark. Next candidate: bounded chunks, framing/OID/size/EOF and deadline validation; retain inventory recheck and host/container parity. [GitHub cache security](https://docs.github.com/en/actions/concepts/workflows-and-actions/dependency-caching): caches are untrusted; never inherit PR PASS; no verdict cache before trust-model review.
- **Project Audit:** [SARIF 2.1.0](https://docs.oasis-open.org/sarif/sarif/v2.1.0/sarif-v2.1.0.html) offers fingerprints/baselineState. Separate finding identity and evidence freshness; matching is not revalidation. DELTA must invalidate changed dependencies, config, analyzer version and incomplete scope; absence is not proof of remediation. [Codex Security workflow-routing evals](https://github.com/openai/codex-security/blob/main/evals/workflow-routing/README.md) illustrate fresh-session skill loading tests; compare with no-skill fixtures and record false activation and actions, not just model answers.
- **Repository Workflow:** [git worktree](https://git-scm.com/docs/git-worktree) supports machine-readable list --porcelain, lock and prune dry-run. Include in future read-only inventory; do not delete based solely on ancestry after squash; compare accepted blobs/patch, open PRs and local use. [Git refs API](https://docs.github.com/en/rest/git/refs?apiVersion=2022-11-28) documents ref deletion; current connector lacks DELETE, owner action after worktree check. Do not delete Actions history for cosmetic counts.

Results: primary sources reviewed; batch prototype and isolated diagnostics checks executed; no external dependencies, host configuration or security gates changed. Full CI and product acceptance required.

## 26 November 2026 — conservative DELTA invalidation and worktrees

- [Bazel Skyframe](https://be.bazel.build/designs/skyframe.html): registered dependency graph and reverse transitive closure of changes. Reuse the principle, not a Bazel dependency; incomplete graph or changed context requires full re-audit. Do not implement change pruning yet: a check result is not evidence when an untracked input changed. The delta_plan.py candidate runs no audit and transfers no PASS; 14/14 isolated tests, 1500-node chain. Live acceptance open.
- [in-toto validation model](https://github.com/in-toto/attestation/blob/main/docs/validation.md): trusted signer, statement/predicate type and subject digest are separate verification steps. A level V Project Audit research direction; a digest or source name alone cannot establish authenticity.
- [Git worktree](https://git-scm.com/docs/git-worktree): porcelain -z, bare/detached/locked/prunable. Branch deletion after squash requires checking unique changes, local occupancy and PR status; prunable is not permission to delete a worktree. First a separate read-only NUL-framed parser without publishing paths/lock reasons, double observation and rejection of unknown formats, then GitHub checks. Do not automate deletion at this stage.

## 26 November 2026 — DELTA correctness and skill evaluation

- [Riker, USENIX ATC 2022](https://www.usenix.org/conference/atc22/presentation/curtsinger): incremental correctness depends on dependency completeness. For DELTA, check implicit inputs and negative cases; a matching digest does not authorize PASS reuse.
- [SkillsBench](https://arxiv.org/abs/2602.12670) and [SWE-Skills-Bench](https://arxiv.org/abs/2603.15401): paired trials with/without skills, deterministic criteria. For P01–P08, E01–E20, RW01–RW20 measure outcomes, activation errors, authorization violations, time and budget. Published results not reproduced; no new dependencies.
- [git range-diff](https://git-scm.com/docs/git-range-diff): human review of patch series, not a stable machine interface or proof of squash equivalence. Cleanup needs exact SHA, content comparisons and worktree inventory.

## 26 November 2026 — 0.1.0 release and independent evidence

- [Immutable Releases](https://docs.github.com/en/code-security/concepts/supply-chain-security/immutable-releases): with owner agreement prepare draft with all verified assets, then publish immutable Release. [Verify release integrity](https://docs.github.com/en/code-security/how-tos/secure-your-supply-chain/secure-your-dependencies/verify-release-integrity): gh release verify-asset covers uploaded assets, not dynamically generated source archives. Distinguish Git tag, workflow attestation and Release attestation.
- [Harness skills subsystem](https://github.com/deepseek-ai/deepseek-harness/blob/master/docs/subsystems/skills.md) and [capability seams](https://github.com/deepseek-ai/deepseek-harness/blob/master/docs/capability-seams.md): provider/loader and shell/permission separate; experimental integration must preserve permissions and check explicit/model loading. [OpenAI skill evals](https://developers.openai.com/blog/eval-skills): separate explicit invocation and automatic activation, controlled fixtures and least permissions. Actual client trials open.
- Found fail-open selection of required CI jobs from API presence; checked historical workflows v0.0.21/.67/.68/.71/.72/.73/.74/.75/.76. Preselect policy from exact root VERSION, missing jobs block; isolated model 8/8 PASS, full candidate CI required. See [Release CI](RELEASE_CI.en.md).

## 26 November 2026 — lifecycle hook fail-open and outer control

- [Codex Hooks](https://learn.chatgpt.com/docs/hooks): Stop requests continuation; project hooks require review/trust, unknown/disabled hooks may not execute. [Harness bridge](https://github.com/deepseek-ai/deepseek-harness/blob/master/packages/experimental/hooks-codex/README.md): Stop always receives false, continue:false not enforced, config/exec errors do not halt agent. One-shot owner marker bounds steering, outer gate mandatory. Actual client acceptance open.
- [Codex non-interactive](https://learn.chatgpt.com/docs/non-interactive-mode): process exit and JSON support outer checking; text is not proof. Guarded Run checks actual Git state and tests separately. 26/26 local tests, 16+10, no actual agent.
- [GitHub REST immutable releases](https://docs.github.com/en/rest/repos/repos?apiVersion=2022-11-28): current API 2026-03-10: GET returns 200 and enabled:true when enabled, enabling PUT returns 204; 404 cannot prove enabled. Prepare draft, verify bytes before immutable publication. [gh release verify](https://cli.github.com/manual/gh_release_verify), [verify-asset](https://cli.github.com/manual/gh_release_verify-asset) are distinct from workflow attestation.

## 26 November 2026 — localize incomplete static analysis in #92

CI 45838260398, job 139972778377: catalog_checks FAIL (integrated NVIDIA Tier 1, FULL_TIER1_SCANNER_VERSION:skillspector); Windows, source secrets and history PASS. Direct isolated SkillSpector 2.13.7 actually reported Microversion Release partial: 24/26 fully inspected, 2 static_parse_limit, 92.3% coverage, risk 100 (scanner score, not proof of vulnerability). Scanner version not established as cause: integrated adapter blocks partial coverage. [Upstream #694](https://github.com/NVIDIA/SkillSpector/issues/694) confirms known parser-limit cases on valid code, not the cause of these two specific files. [Upstream report projection](https://github.com/NVIDIA/SkillSpector/blob/main/src/skillspector/nodes/report.py) uses ledger path/start_line/end_line. Added bounded inventory-bound coordinates without snippets/messages/arbitrary paths; two regression tests, CI required. Do not change coverage gate, pin, suppressions or thresholds. Next localize exact two files and fix causes; diagnostics is not findings remediation.

## 26 November 2026 — exact parser-limit localization in PR #92

CI 45840433998, job 139980339728: ENFORCEMENT.md and ENFORCEMENT.en.md are the only two partial files, 24/26 complete, 92.3%, integrated Tier 1 BLOCKED. Windows, history and source secrets PASS. [Upstream #1023](https://github.com/NVIDIA/SkillSpector/issues/1023) describes inline code with a placeholder; analogous, not proof of our cause. [Pinned ledger 2.13.7](https://github.com/NVIDIA/SkillSpector/blob/v2.13.7/src/skillspector/inspection_ledger.py) and report.py confirm nested parser_diagnostic cause/check/scope/precision and coordinates. Added safe fixed-enum and coordinate projection, no messages/snippets. Documentation replaces ambiguous shell placeholders with individual argument table and non-executable hook config marker; real commands only after owner review. Safer instructions and a testable parser-limit remediation hypothesis, not PASS yet. Coverage gate, scanner pin, exclusions and thresholds unchanged. High findings require separate review.

CI 45850984103, job 140016953503: nested diagnostics work; only partial spans ENFORCEMENT.en.md line 49 and ENFORCEMENT.md line 51, both boundary_unresolved / command_word_boundary / command_string / source_span. These lines are the numeric timeout field in a JSON example, not command execution. Previous shell placeholder replacement did not remove partial (24/26, 92.3%, 36 findings, scanner risk 100). Replace non-executable JSON template with complete textual schema of hooks.Stop[].hooks[] including field names/types/values; actual configuration and acceptance still mandatory. Never remove executable code from scan scope or change scanner/gate. New checks required; parser cause remains a hypothesis until successful CI.

## 26 November 2026 — full static execution and pinned Harness

CI 45852127083 job 140020920726: replacing a non-executable JSON example with unambiguous schema yielded SkillSpector 100% (26/26), 35 Microversion findings, score 100. Integrated 11 HIGH: AR3=2, E2=7, YR4=2; direct Audit 55 (aggregate gate only), Workflow 30. [Rule definitions](https://github.com/NVIDIA/SkillSpector/blob/v2.13.7/README.md): AR3 safety-policy nullification, E2 env-variable harvesting, YR4 hack-tool/exploit signature; categories alone do not prove intent/exploitation. Review locations: INTEGRATION.en.md:57, completion_gate.py:34/60/207, release_tag.py:50, test_completion_gate.py:31/47, test_guarded_run.py:48, test_release_tag.py:149/168. Review every occurrence and real data flow, not only primary location. Some E2 are Git name checks and synthetic fixture context; new candidate restricts value reads to explicit allowlist in two new fixtures and refuses old mutating fixtures before Git. Does not close G09. Never change pin, severity or suppressions. Exact Guarded Run target blocks false acceptance of structurally valid .100 instead of requested 0.1.0.

[Harness dsh-v0.2.2-rc.5 headless](https://github.com/deepseek-ai/deepseek-harness/blob/dsh-v0.2.2-rc.5/packages/bundle/headless/README.md): observe exit 0 and terminal final.reason.kind=completed, separate actual Git/tests; tool_result completed does not mean shell exit 0. Shipped headless ignores saved GUI credentials; separate approved profile/route required, never publish secrets. [Bridge rc.5](https://github.com/deepseek-ai/deepseek-harness/blob/dsh-v0.2.2-rc.5/packages/experimental/hooks-codex/README.md): fail-open on config/command errors, observe hook and outer gate independently. [Safety](https://github.com/deepseek-ai/deepseek-harness/blob/dsh-v0.2.2-rc.5/SAFETY.md): developer preview, trusted disposable environment, no sandbox expansion. [Upstream #13798](https://github.com/deepseek-ai/deepseek-harness/discussions/13798) reports mismatched peer versions; pin host and bridge, never mix RC and alpha. Owner Node 24.18.0 satisfies rc.5 npm manifest; actual launch NOT_VERIFIED.

## 26 November 2026 — distinguish environment names from values

[Upstream #441](https://github.com/NVIDIA/SkillSpector/issues/441) describes bulk environment copy false positives, [#329](https://github.com/NVIDIA/SkillSpector/issues/329) the original recognition risk. Neither proves a false positive for the pinned scan. PR #93 CI 45860767387 Microversion 9 HIGH, Audit 1 HIGH. E2 in completion_gate.py:60, release_tag.py:50, test_release_tag.py:28/171/190, test_git_inspector.py:24. Primary sites: name-only fail-closed checks and two real bulk copies in CLI fixtures. Review child process environment transmission, replace full test copies with explicit system keys while preserving intentional synthetic override tests. Never remove diagnostics or substitute scanner heuristics for correct code. AR3/YR4 in INTEGRATION.en.md:57 and completion_gate.py:34/207 need separate occurrence/data-flow review. GitHub [verify release integrity](https://docs.github.com/en/code-security/how-tos/secure-your-supply-chain/secure-your-dependencies/verify-release-integrity) and [artifact attestations](https://docs.github.com/en/actions/concepts/security/artifact-attestations) distinguish immutable release verification from workflow provenance; owner setting enabled, recheck before draft/publication. G09 OPEN.

## Project Cleanup — 2026-11-27

[Git clean](https://git-scm.com/docs/git-clean), [Git maintenance](https://git-scm.com/docs/git-maintenance), [Git GC](https://git-scm.com/docs/git-gc) and [git-sizer](https://github.com/github/git-sizer): working files, packed/loose Git objects and reachable history are separate metrics; aggressive cleanup affects recovery. No universal GC/prune; git-sizer optional. [GitHub retention](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/enabling-features-for-your-repository/managing-github-actions-settings-for-a-repository), [artifact deletion](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/remove-workflow-artifacts), [cache reference](https://docs.github.com/en/actions/reference/workflows-and-actions/dependency-caching): storage and rebuild/CI time are separate goals, preserve release evidence. [Python 3.14 os.DirEntry.stat](https://docs.python.org/3.14/library/os.html#os.DirEntry.stat): Windows st_dev/st_ino/st_nlink zero; fresh no-follow stat for ordinary entries, TOCTOU/reparse limits. Synthetic 10000 files × 128 bytes, median of 104/114/103 ms = 104 ms on Linux. Native Windows latency and actual remote retention operations NOT_VERIFIED.

SkillSpector 2.13.7 pinned source c323ad4c43e3c8f2de051572cc25b2711d11e648 has lexical PE3_CODE_PATTERNS including .env; [upstream #1144](https://github.com/NVIDIA/SkillSpector/issues/1144) describes non-access literal findings and remains open, not proof of our case. Preserve explicit protected-name checks and scanner output, no obfuscation. [git ls-files](https://git-scm.com/docs/git-ls-files), [sparse-checkout](https://git-scm.com/docs/git-sparse-checkout), [git status](https://git-scm.com/docs/git-status): PC02 needs both HEAD paths and index (including conflicts/skip-worktree) plus ignored/untracked observations, byte-exact NUL framing; absent path in working tree or ignored status is not permission. Plan must bind exact snapshot, reject collisions and never grant delete.


## 2026-12-12 — self-use and new project directions

- [#180](https://github.com/TalonSQU/TESSERA/issues/180): VITRA documentary review, C4/arc42, LikeC4 candidate, Structurizr and minimal SVG/HTML comparison, Ilograph UX, OTel/Perfetto as needed. No new renderer accepted or measured advantage. [#163](https://github.com/TalonSQU/TESSERA/issues/163) PB07–PB11 adds architecture/documentation/design/MVP/metrics. [#181](https://github.com/TalonSQU/TESSERA/issues/181) shared research contract and PRISMA-S reporting reference, not formal compliance. [#182](https://github.com/TalonSQU/TESSERA/issues/182) naming and bounded collision research, no legal clearance claim. #164 original design, #162 composition. Detailed initial records retained; Issue links do not replace full transfer of verified sources/research to versioned documentation. Debt: inventory and transfer research with exact dates/provenance, no raw private data.
- [#183](https://github.com/TalonSQU/TESSERA/issues/183): observed main v0.1.22 baseline 5b7e08a8261dc10bd61c99a3729ad13da2867653 / [CI 48947308434](https://github.com/TalonSQU/TESSERA/actions/runs/48947308434) 8/8, tag caf8a8793cdea330c460a13627b40d24b967545c. Actual planner execution on derived queue snapshot, disposable Linux/Python 3.13.5, exact reviewed blobs tools/plan_work.py 1d2daccb7f17f4e8773032610f9b44d0df6fc8dc and skills/repository-workflow/scripts/plan_tasks.py 31c1d5e8b6f3e9aaaf51abedaa819e49bd1cfc39. First input SHA256 eeb88092ce5c0fd1db2f66ab92fe6eb52a1df2865b9178bfbd505f2358c573b2, output 384afb888fee5d2cd423f0295f9d3285c7da73c8129b55f7ad2b0548bc7e8966: metadata-0.1.23 + self-use-audit, one write slot. After read-only audit second input 369f1c4fcd26374849b56ef1c0de6c3984255ed811b5b1c2022cc6b6a4b399b6, output e110115e971451c6c9530e6a1b47b8bdc3c8c9163b6b3921fc128f7c69281c18: metadata-0.1.23 + self-use-policy-draft, two write slots, disjoint paths; sequential integration. ADVISORY_SNAPSHOT_NOT_A_LOCK. Not proof of AI activation or automatic enforcement. CI inventory 421 files/4012128 bytes, semantic review NOT_PERFORMED; actual release preflight and quality-card pilot, limits in #183. Decision: self-use policy and evidence through existing components, no second runtime. Full acceptance PARTIAL.


### 2026-12-12 — transferred VITRA and MVP research findings

Source: #180 section 1, record dated 2026-12-12. Preserve the original findings, limitations and decision, not a new web search. Exact tool pins and comparative benchmarks remain unverified. Full original contracts and history remain in Issues; this transfer does not complete V01–V09.

#### VITRA: documentary review and decision (not a benchmark)

- C4 context/container/component/code and dynamic/deployment views describe interactions in a selected scenario, not execution evidence. https://c4model.com/diagrams/dynamic
- arc42 architecture documentation, boundaries, building blocks, runtime, risks/decisions: keep with code, no competing authoritative document. https://arc42.org/documentation/
- LikeC4 (MIT according to repository) is the first candidate: shared DSL model, dynamic diagram/sequence, static build, CI validation, embedding, existing DSL Agent Skill and MCP server. https://github.com/likec4/likec4 ; https://likec4.dev/dsl/views/dynamic/ ; https://likec4.dev/guides/publish/ ; https://likec4.dev/guides/validate-your-model/ ; https://likec4.dev/tooling/ai-tools/ . Do not duplicate its DSL/renderer/MCP. Verify exact pins, transitive licenses, API limits and offline output before adoption. Authored DSL is not automatic extraction from implementation.
- Structurizr: comparable C4/DSL/JSON candidate with dynamic views and static HTML export; verify component-specific release terms/dependencies. https://docs.structurizr.com/export/static-site
- Ilograph: UX reference for zoomable sequence perspectives, walkthroughs and local self-contained HTML; check plan/license limits, no compulsory subscription. https://www.ilograph.com/docs/editing/perspectives/sequence-perspectives/ ; https://www.ilograph.com/desktop/ ; https://www.ilograph.com/pricing.html
- Mermaid: lightweight README/docs/sequence fallback; retain strict security. D2: alternative static visualization with limited links/tooltips. https://mermaid.js.org/config/schema-docs/config ; https://d2lang.com/tour/interactive/
- xyflow (MIT React Flow/Svelte Flow): reserve interactive renderer only for proven UX gap; compare accessibility, JS size, stable layout, scale and portability. No premature framework or second renderer. https://xyflow.com/open-source ; https://reactflow.dev/learn/advanced-use/accessibility
- OpenTelemetry signals/spans/correlation for interoperability, not compulsory Collector/Jaeger/Grafana. Start with existing logger or bounded JSONL adapter; OTLP if needed. Perfetto timeline/profiling export, not product story. https://opentelemetry.io/docs/concepts/signals/ ; https://opentelemetry.io/docs/specs/semconv/general/trace/ ; https://opentelemetry.io/docs/security/handling-sensitive-data/ ; https://perfetto.dev/docs/getting-started/other-formats ; scenario/error reference https://opentelemetry.io/docs/demo/
- Erode: architecture drift review reference; no AI conclusions as gates without deterministic verification, no private-code external upload. https://likec4.dev/tooling/community/erode/
- Dashuber/Philippsen 2022 DynaCity controlled experiment, DOI 10.1016/j.infsof.2022.106989: reported 11.7% more correct comprehension-task completion and 5.83% savings of allotted time in that experiment, not evidence for VITRA or investors. Compare via own user acceptance. https://cris.fau.de/publications/277227816/
- Dijkstra EWD249 https://www.cs.utexas.edu/~EWD/transcriptions/EWD02xx/EWD249/EWD249.html — structured programming, sequence/selection/iteration, refinement/contracts/invariants; not a mandatory shortest-path algorithm.
- Security/SRE/DevOps: NIST SSDF final https://csrc.nist.gov/pubs/sp/800/218/final ; OWASP logging https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html ; SRE four golden signals https://sre.google/sre-book/monitoring-distributed-systems/ ; DORA five metrics https://dora.dev/guides/dora-metrics/ ; WCAG 2.2 https://www.w3.org/TR/wcag/ ; Core Web Vitals https://web.dev/articles/vitals ; Pages deployment https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages ; provenance https://docs.github.com/en/actions/how-tos/secure-your-work/use-artifact-attestations/use-artifact-attestations .
- Decision: reuse LikeC4 as model/view candidate, with project story/evidence/trace/metrics/version contracts, adapters and gate. Compare against minimal SVG/HTML baseline and Structurizr with same fixture before selecting. No general UML editor, observability platform or Harness. No measured improvement or installation claimed.

#### Supplement #163, #181, #164, #182

- arc42 runtime scenarios https://docs.arc42.org/section-6/ and quality requirements https://docs.arc42.org/section-10/ — use for critical scenarios, errors and measurable criteria; ADR https://adr.github.io/ — rationale, consequences and rejected alternatives.
- OTel trace model https://opentelemetry.io/docs/specs/otel/trace/data-model/ — parent/span correlation; Playwright Trace Viewer https://playwright.dev/docs/trace-viewer — additional web evidence, not native/user acceptance. Other MVP references overlap with VITRA above. No new tool installation without justified choice.
- Deep Research #181: PRISMA-S 2021 https://www.prisma-statement.org/prisma-search — 16-item search reporting reference; adapt to engineering, no full systematic review compliance claim. Output must include query log, limits, sources and contradictory evidence.
- Design #164: Double Diamond https://www.designcouncil.org.uk/resources/framework-for-innovation — iterative reference, not a mandatory linear process. Separately verify design, asset sources, implementation and visual acceptance.
- Naming #182: collision and linguistic association screening is a separate responsibility; direct WIPO registry access was not confirmed in original research, no legal clearance. No promise of uniqueness, availability or registration.
- Status: documentary findings from #180/#163/#181/#164 transferred; sources not rechecked during this operation. This is not a complete archive of all historical research: completeness, original documents, provenance/dates and restore verification for authorized archives remain #183 DF01/DF03 and #163 PB07.


### 2026-12-12 — Project Cleanup on its own repository (DF04)

Applied the read-only GitHub inventory method from Project Cleanup, skill pin `project-cleanup/v0.0.5`; used recursive GitHub API trees at exact SHAs (not local `inventory.py`). Sum `size` over all type=blob paths, including repeated blobs at different names; truncated=false, no symlink/gitlink in the four checked snapshots. Logical tracked-tree size, not physical GitHub storage, `.git` or the owner's disk.

| Snapshot | Blob paths | Bytes |
| --- | ---: | ---: |
| Accepted 0.1.21 `f2441be` | 419 | 3995660 |
| Accepted 0.1.22 `5b7e08a` | 421 | 4012128 |
| Candidate 0.1.23 `daa85c1` (unaccepted) | 423 | 4048617 |
| Self-use draft `22a6e43` (unaccepted) | 421 | 4046720 |

0.1.22 vs 0.1.21: +16468 bytes / 3995660 × 100 = +0.412%; candidate vs 0.1.22: +36489 bytes / 4012128 × 100 = +0.909%. Accepted 0.1.22 distribution: docs 1415189, skills 741773, tools 740712, tests 660927, root files 317445, core 89687, .github 46395 bytes. Largest files CHANGELOG.md (156055) and docs/ROADMAP.md (116140) are KEEP (history/plan, no deletion for size). No matches for the explicit cache/build/dependency/temp names and pyc/pyo/tmp extensions in tracked snapshots; this does not establish absence of ignored/untracked files or every potential candidate.

Observed branches: main (protected), codex-metadata-recovery-model (PR #184), codex-self-use-policy (draft #183); all needed, no deletion planned. Public Release v0.1.1 immutable, ZIP 774703 bytes (API asset metadata, not content reverification). Local worktrees, ignored/untracked, processes, free space and reclaimable_bytes NOT_VERIFIED. Exact public archive acquisition unavailable in isolated environment; local inventory.py NOT_RUN. Tree inspection is not complete cleanup or proof of reclaimed space. Branch/file changes for cleanup: 0. Recorded in #183/#165; next local read-only inventory only when needed and synchronized, separate native gate. PARTIAL.


### 2026-12-12 — Evidence Core on current acceptance (DF03)

Actually executed the accepted `skills/project-audit/scripts/evidence_core.py` in disposable Linux/Python 3.13.5, 6435 bytes, exact Git blob `f57005206950aa4a4cc19e6ef463ba81b490cb44`, identical in 0.1.22 and main `db3dd57`. Verified Git blob SHA-1 before execution. Input is a manually derived register from observed GitHub commit/CI metadata, not automatic authentication. Timestamps are reported run updates, not measured acquisition time; fingerprint is SHA256 of ASCII descriptor `commit=<sha>\ntree=<tree>\n`, not checkout-byte verification. Snapshot main-0.1.23 fingerprint `18167c229a7983d8c539d934e7c98b5857f724b2a40f603d9ebe06d216795bae`. Input SHA256 `dcbda4c2975c43f31e977e6227a2143d539142087e253f2e24340dc48295b1e5`, stdout SHA256 `31f0f57f581d6efa0f633a4670b494b2a6239642d107503eb594b733a4006dc9`, canonical register `81154527a6e9e2cb93605659577b10bb8a303648145372c55fb54756376f23eb`. Exit 0, REGISTER_VALIDATED, 7 criteria: 1 PASS_RECORDED (tree identity only), 2 STALE (different PR and policy snapshots), 4 NOT_VERIFIED (main CI, tag, local cleanup, client activation). Disposable native fixture is not client activation (scope_mismatch). source_authenticity/content_integrity/implementation_status NOT_VERIFIED. Reproducible complete input in [#183](https://github.com/TalonSQU/TESSERA/issues/183#issuecomment-7649144016).

Three negative controls on copies of this input (synthetic, not actual project failures): added conflicting CHECK/FAIL → CONFLICTING, different fingerprint → STALE, nonexistent evidence ID → exit 2 EVIDENCE_REFERENCES_INVALID. All 3/3 expected results observed; original register SHA256 unchanged. Reused the existing validator without code changes; evidence of actual TOOL_EXECUTED and behavior on this input, not independent truth audit, automatic enforcement or native skill activation. DF03 PARTIAL: policy applicability and broader adversarial acceptance remain.


### 2026-12-12 — Design Asset Pack (#187)

Owner request: for applicable design of any project, an actual ZIP with individual images of all elements/states and screens, not descriptions. #164 UX02 removes archive optionality; #162 PD11, #163 PB09/PB11, #180 and #183 use one approved design revision. Documentary review, not benchmark; official source links checked 2026-12-12.

- DTCG Format and Resolver 2025.10, Final Community Group Reports 2025-10-28 (not W3C Standards): interoperable token JSON and contextual theming. https://www.designtokens.org/tr/2025.10/format/ ; https://www.designtokens.org/tr/2025.10/resolver/ . Candidate, no forced migration of existing systems.
- Penpot: real PNG/JPEG/WebP/SVG/PDF layer exports with scale presets and importable design project; do not replace existing editor without justification. MCP can export assets, not a source of authority. https://help.penpot.app/user-guide/export-import/exporting-layers/ ; https://help.penpot.app/user-guide/export-import/export-import-files/ ; https://help.penpot.app/user-guide/export-import/penpot-file-format/ ; https://help.penpot.app/mcp/ . Verify exact pin, licensing, offline/self-hosted, restore and fitness in pilot.
- Storybook: state-specific stories and web visual tests; optional for compatible stack, no required React/Chromatic, not native GUI proof. https://storybook.js.org/docs/get-started/whats-a-story ; https://storybook.js.org/docs/writing-tests/visual-testing/ .
- SVG security depends on embedding context; document opening differs from image embedding. Safe SVG subset without active/external content, untrusted masters separate. https://developer.mozilla.org/en-US/docs/Web/SVG/Guides/SVG_as_an_image . ZIP: no unchecked extraction of untrusted names/archives without validation, limits and safe output scope. https://docs.python.org/3/library/zipfile.html .
- GitHub Actions artifacts: retention and digest, temporary artifact is not durable backup. https://docs.github.com/en/actions/tutorials/store-and-share-data . Separate private/public exports, owner-only release, availability/restore separate.
- Own exact snapshot v0.1.24 `9825c6ade524b83bcd9475b777d4e67e07e9e66c`: `tools/build_catalog_package.py` (fixed-time sorted ZIP_STORED), `tools/verify_catalog_package.py` (bounded member/name/hash checks), `core/release_assets.py` (authorized asset checks). Tree audit found catalog-specific archive, no separate design pack. Decision: reuse proven shared primitives if compatible, never weaken catalog contract or duplicate ZIP engine. Start with DA01 inventory/schema and DA03 generic reuse review; DA02 actual creation/export. Archive requires real PNG/SVG/etc., source files where available, tokens, offline gallery, manifest/hash, rights and visual QA, not one mock. Design/prototype and running runtime are separate statuses. Full contract, alternatives, limitations and DA01–DA07 in [#187](https://github.com/TalonSQU/TESSERA/issues/187). No software installed, no accepted archive/benchmark; policy and schema planning only. TESSERA first own-use pilot, portability separately.

Initial self-use inventory: complete Git tree of accepted 0.1.24 (`truncated=false`) contains 423 blob paths. Zero matches for explicit extensions svg/png/jpg/jpeg/webp/ico/gif/html/css/scss/penpot/fig/woff/woff2. This does not prove absence of design: inline SVG/Markdown, external images, Pages and owner local/private masters were not checked. Do not invent an existing approved archive; DA01 must inventory actual surfaces/sources and approval statuses. Zero matched files is not a coverage denominator; readiness NOT_VERIFIED.


### 2026-12-12 — Project Continuity & Collaboration (#162 PD12–PD14)

Owner request: continue in correct sequence, reconcile missed criteria, move applicable research into implementation or roadmap, parallel collaboration with people/teams/agents while waiting. Reviewed official docs: [issue dependencies](https://docs.github.com/en/issues/tracking-your-work-with-issues/using-issues/creating-issue-dependencies), [protected branches](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches), [required checks](https://docs.github.com/en/pull-requests/how-tos/merge-and-close-pull-requests/troubleshooting-required-status-checks), [git worktree](https://git-scm.com/docs/git-worktree). Reuse dependencies/PRs from the existing registry, merge queue only when available and approved, worktree lock protects pruning rather than distributed task ownership. No access/CI settings or others' assignments changed. Documentary review, not benchmark.

Gap exact main 0.1.25 `ac3d05f2dcc66a76dc6f5b6f856bdad4f2f3a0e9`: `plan_tasks.py` blob `31c1d5e8b6f3e9aaaf51abedaa819e49bd1cfc39`, `plan_work.py` `1d2daccb7f17f4e8773032610f9b44d0df6fc8dc` — existing DAG/priority/write-scope/resources/budget, no actor ownership or live read scope. Implemented draft `tools/plan_team_work.py` — thin advisory projection, not a new scheduler: input `{"plan": <existing task snapshot>, "actor": <canonical actor ID>, "assignments": {task_id: actor_id|null}, "live_read_scope": {task_id: [relative paths]}}`, keys exactly all tasks. One logical project scope, up to 128 tasks and 32 read/write paths per task, CLI input 2 MiB, original DAG validated before projection. Others/unassigned READY not selected; others' CI_FAILED remains HELD (WAIT_OWNER in derived view, not registry mutation); read/write intersections (casefold/NFC/ancestor paths) projected onto reserved pairwise resources, read/read alone does not conflict. Held-held conflict conservatively stops new recommendations until reconciliation. Reuse plan_work, accepted skill pin unchanged. Empty read scope only if no live read; immutable snapshot proof and scope completeness are caller responsibilities. No actor authentication, snapshot freshness, actual file identity/external process, atomic reservation, authority, real handoff or execution verification. CLI `python -I -B tools/plan_team_work.py --tasks <derived-team-snapshot.json>`.

Disposable Linux/Python 3.13.5: exact original Git blob hashes verified. 10/10 initial synthetic methods PASS; standalone CLI -I exposed ModuleNotFoundError; fixed explicit import path and added entry-point regression. Repeated 11/11 methods PASS, 0.009s suite (single trial, not performance baseline), actual CLI exit 0. Final Git blobs source `83ab235b459607806c8b6ad41c0bef86ee670bc7`, tests `e0f75143011271edff502f603a8bf902091272bf`, exact sandbox/GitHub byte parity, draft 94a7275. Real derived own-use snapshot: main CI 48963394271 WAIT_CI + orchestrator-draft IN_PROGRESS, two held write slots, one read-only READY review-team-receipts, all assigned assistant (no humans simulated in actual snapshot). Input SHA256 `8a2f429647f62fe8e9a0291c1ae1fa059b1263a662bab467a389cfe20707a23d`, stdout `e89a80a069b58137edabeb9451fde64e484752916521b03cfd763c0cac2a3ee2`, selected only review, held/after 2/2, ADVISORY_SNAPSHOT_NOT_A_LOCK. Reproducible input/result in #162. Synthetic human ownership tests are not actual collaborative execution. GitHub CI/Windows for prototype NOT_RUN. PD12 recovery/checkpoint, PD13 research decisions/actual adoption, PD14 real multi-actor reservation/handoff remain. No new skill installation or production profile mutation.

### 2026-12-12 — UP02: isolation, durable namespace and recovery boundaries (#159, #176, #162 PD13)

Reviewed primary documentation and peer-reviewed research, opened 2026-12-12. Compared exact accepted main 0.1.30 and ordered candidates, not production acceptance. Decisions:

| Area | Source and fact | Decision / criterion |
|---|---|---|
| Cooperative exclusion | [LockFileEx](https://learn.microsoft.com/en-us/windows/win32/api/FileAPI/nf-fileapi-lockfileex), [Python msvcrt](https://docs.python.org/3.13/library/msvcrt.html): limited byte range; mapped views not protected; release after death can be delayed | ADOPT: native marker outside transaction, deny contender dispatch. Only after confirmed exit allow bounded acquisition probes (5 s, interval up to 0.1 s); never retry a mutation. New worker reobserves under lock; live contender refuses immediately. Native acceptance NOT_RUN. |
| Ownership / Desktop | [DACL / access token](https://learn.microsoft.com/en-us/windows/win32/SecAuthZ/how-dacls-control-access-to-an-object), [RmGetList](https://learn.microsoft.com/en-us/windows/win32/api/restartmanager/nf-restartmanager-rmgetlist): permissions depend on token; Restart Manager observes registered resources | ROADMAP P05: separately owner-attested maintenance window, roots and access/isolation proof; read-only Restart Manager diagnostic for explicit files, not proof against future writers. No RmShutdown or owner-profile ACL change. If uncertain WAITING_RESTART/BLOCKED. |
| Identity / path race | [FILE_ID_INFO](https://learn.microsoft.com/en-us/windows/win32/api/winbase/ns-winbase-file_id_info), [CreateFileW](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-createfilew): volume + 128-bit file ID by handle; reparse-point opening flag | EXPERIMENT: compare native file ID and path/handle; junction, ancestor replacement, alias and sharing-denial controls in disposable roots. Final component checks do not prove the entire path chain. Do not replace current identity checks without native parity. |
| No-overwrite | [Python os.rename](https://docs.python.org/3/library/os.html#os.rename), [renameat2](https://www.man7.org/linux/man-pages/man2/rename.2.html): Windows rename refuses existing destination; Linux RENAME_NOREPLACE depends on FS; distinct mount points may fail | RETAIN exact profile_move c4503621616e143c06a73fbc7594b99748bf15f1; no os.replace/shutil.move/copy-delete or overwrite fallback. Single operation atomicity is not batch atomicity. |
| Linux sync | [fsync(2)](https://www.man7.org/linux/man-pages/man2/fsync.2.html): file sync need not persist directory entry | EXPERIMENT: file and parent directory fsync after exclusive create; both parents after rename, stable handle identities. Establish staged data/roots first; post-mutation errors are uncertain, no retry. No power-loss PASS. |
| Windows sync | [Python os.fsync](https://docs.python.org/3/library/os.html#os.fsync) calls _commit; [FlushFileBuffers](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-flushfilebuffers), [MoveFileExW](https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-movefileexw): specific documented flush/move guarantees, volume flush requires admin | ROADMAP: evaluate documented handle/write-through API on disposable NTFS without elevation, TxF or copy-delete. Do not infer parent namespace/power-loss guarantee from file fsync or WRITE_THROUGH alone. |
| Crash consistency | [SQLite atomic commit](https://www.sqlite.org/atomiccommit.html), [Mohan et al., OSDI 2018, CrashMonkey/Ace](https://www.usenix.org/conference/osdi18/presentation/mohan): incomplete/reordered write models and bounded crash states | ADAPT methods, not engine: independent oracle, operation boundaries and damaged records; then isolated disposable VM/disk crash replay, filesystem recovery and exact FS/storage profile. SQLite does not make external renames atomic. Process kill is not a power cut. |

Actual standalone Linux pilot: Python 3.13.5, kernel 6.18.64, overlay (/tmp) 4/4 OK (0.010 s), tmpfs (/dev/shm) 4/4 OK (0.002 s). Four methods on each: exclusive create + file/parent fsync; renameat2 NOREPLACE + both-parent sync + identity; EEXIST preserves destination; symlink-root refusal. SHA256 pilot 841b2a691754842f47f9dc32c5aff938e6d6ba987ec35e8dd097e38428c7911b, result ad58480f1fab2ecfe3c060336409cc041f4567e83216247a15a4984313a7bb70. Standalone stdlib/ctypes, not exact TESSERA module or benchmark; tmpfs is not persistent media, overlay is not representative owner NTFS. Power-loss preservation untested. Next after current P04 CI: separate Linux directory-sync/error injection fixture with actual no-overwrite primitive; then Windows handle/ownership pilot and native acceptance. No production writer or version/pins/ZIP change in this draft.

#176 Resource governor. [GitHub REST rate limits](https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api), [troubleshooting](https://docs.github.com/en/rest/using-the-rest-api/troubleshooting-the-rest-api), [best practices](https://docs.github.com/en/rest/using-the-rest-api/best-practices-for-using-the-rest-api), [GITHUB_TOKEN](https://docs.github.com/en/actions/concepts/security/github_token). Anonymous 60/hour per originating IP; user-context PAT/OAuth/App-user calls normally share 5000/hour across repos; installation token budget per installation (normally at least 5000/hour), workflow GITHUB_TOKEN documented 1000/hour/repo (Enterprise exceptions). Connector auth type UNKNOWN; observed 5000 does not prove identity or common account scope. Secondary quota cannot be queried directly; 403/429 alone ambiguous. Failed request headers outrank separate rate_limit snapshots; allow only fixed safe headers (status, remaining/reset/resource, retry-after), bounded serial queue and validated immutable object cache keyed by repository identity + object OID + representation. Never treat mutable refs as immutable; preserve exact fresh gates. A 403 without rate evidence remains unknown/access refusal, no credential escalation or blind replay. Add synthetic budget-scope cases and cooldown planner under #176 before live adoption; keep diagnostics and limits. #189/#192 repeated nonzero-core failures unresolved; successful retry not causal evidence. No new tokens, bypass or extra polling. #162 PD13: link source -> decision (ADOPT/RETAIN/EXPERIMENT/ROADMAP) -> existing issue -> acceptance evidence; avoid duplicate skill/engine.

### 2026-12-12 — UP02/PD12: complete milestones rather than accumulating drafts

[Google small CLs](https://google.github.io/eng-practices/review/developer/small-cls.html): self-contained changes include relevant tests; [GitHub required checks](https://docs.github.com/en/pull-requests/how-tos/merge-and-close-pull-requests/troubleshooting-required-status-checks): checks must pass on current SHA. ADOPT: consolidate dependent reverse observation/fixture/recovery changes around one criterion, retain one integration slot and exact PR/main/tag gates. Keep unrelated experiments separate. Do not claim measured speed improvement without comparative CI evidence.
[gh skill update](https://cli.github.com/manual/gh_skill_update), [gh skill install](https://cli.github.com/manual/gh_skill_install), [preview notice](https://cli.github.com/manual/gh_skill): pinned skills skipped, force overwrites local edits but leaves extra files, update may span scopes. RETAIN exact tree/lock validation, separate migration and no blanket force/unpin; not a substitute for UP02. [Codex Build skills](https://learn.chatgpt.com/docs/build-skills?product=breeze): automatic discovery, restart fallback, duplicate names not merged; [OpenAI evals](https://developers.openai.com/blog/eval-skills?site_locale=en): separate outcome/process. ADOPT P07 discovery/explicit invocation and actual behavior, not file-transaction-as-activation. Sources opened 2026-12-12; actual owner client behavior NOT_VERIFIED.
[Microsoft RmRegisterResources](https://learn.microsoft.com/en-us/windows/win32/api/restartmanager/nf-restartmanager-rmregisterresources), [RmGetList](https://learn.microsoft.com/en-us/windows/win32/api/restartmanager/nf-restartmanager-rmgetlist): register explicit files, registry writes occur, directories cause ERROR_ACCESS_DENIED. DEFER limited profile-nonmutating diagnostic of specific files when necessary, not whole-host read-only or proof of absent writers. No automatic shutdown/restart. Decisions and exit criteria P04–P07 in PROFILE_UPDATE_PRODUCTION.

### 2026-12-12 — P04-F: forward/reverse transition acceptance

[SQLite rollback journal](https://www.sqlite.org/atomiccommit.html) and [SQLite on Linux](https://sqlite.org/lpc2019/doc/trunk/briefing.md): record the original state before mutation; sync journal and directory before data mutation. [SQLite isolation](https://www.sqlite.org/isolation.html): locking and journaling solve different problems. [CrashMonkey/Ace](https://www.microsoft.com/en-us/research/publication/crashmonkey-and-ace-systematically-testing-file-system-crash-consistency/): bounded operation sequence and independent recovery oracle. ADAPT: separate fixed forward test oracle, prepare lock intent/stage before skill mutation, validate each boundary and all selected trees, preserve immutable forward evidence and exact object IDs across reverse. Do not introduce SQLite or another journal: current canonical metadata journal and no-overwrite primitives fit the fixture; ordinary batch_apply manifest refuses historical plan. Forward fixture does not establish a general forward recovery engine, durable namespace or power-loss guarantee. Primary-source research 2026-12-12; P04-F decision and criteria in PROFILE_UPDATE_PRODUCTION.

### 2026-12-12 — P04-U: prioritize actual historical upgrades

Checked live latest immutable Release v0.1.1 and four annotated skill refs, exact VERSION and skill tree (matrix in PROFILE_UPDATE_PRODUCTION). Compared with OWNER_REPORT 2026-12-11: four version advances, 3/4 conflicting lock rows. No fresh owner-profile observation. Existing profile_migration.plan already distinguishes UPGRADE_REVIEW, ordinary profile_batch_apply.manifest requires BATCH_PREFLIGHT_OBSERVED, profile_lock.plan validates canonical current/prior pins, same-version validator requires matching raw/tree. ADOPT finish current P04-F then separate P04-U with distinct old/new scopes and reuse accepted ordinary primitives, not historical-plan-as-ordinary-receipt. Conflicts block until proven lock ownership and explicit resolution. RETAIN: [gh skill update](https://cli.github.com/manual/gh_skill_update) scans broad scopes, skips pins, force overwrites local files and leaves extra files; no blanket update. [gh skill install](https://cli.github.com/manual/gh_skill_install) supports explicit dir, not proof of lock isolation. [Codex Build skills](https://learn.chatgpt.com/docs/build-skills?kbid=111697) multiple scopes/duplicate names, automatic discovery/restart fallback; [skill evals](https://developers.openai.com/blog/eval-skills?site_locale=en) separate explicit/implicit/negative controls. [Windows AccessCheck](https://learn.microsoft.com/en-us/windows/win32/SecAuthZ/how-dacls-control-access-to-an-object) effective permissions depend on access token and DACL, not proof of ownership of all lock rows or absent future writers. No ACL change or automatic shutdown. [RmRegisterResources](https://learn.microsoft.com/en-us/windows/win32/api/restartmanager/nf-restartmanager-rmregisterresources) has registry side effects; [RmGetList](https://learn.microsoft.com/en-us/windows/win32/api/restartmanager/nf-restartmanager-rmgetlist) concerns explicit resources; defer to optional authorized diagnostics. No new module solely for these conclusions; first accept P04-F and refresh actual inputs. Sources opened 2026-12-12.

### 2026-12-12 — correction on gh 2.106.1 source and actual P04-U trees

Correction to the earlier manual-based account: [gh skill update](https://cli.github.com/manual/gh_skill_update) promises to retain extra files; [upstream issue #14647](https://github.com/cli/cli/issues/14647) disputes it. Independently fetched exact `pkg/cmd/skills/update/update.go` at v2.106.1, blob ae231011d8851332faa43deaa7a9386153cddbb8: `swapDirectoryContents` moves ALL existing entries into temporary backup, then staged entries into destination, then attempts backup deletion; `restoreBackup` ignores individual restore/deletion errors. Source inference, not a new native test: successful replacement does not guarantee retention of extra files, and failure is not proof of rollback. Earlier extra-file statements reflect the manual, not a guarantee of implementation. RETAIN no blanket gh update/force/unpin, independent snapshots and retained backup.

[GHSA-q2rq-2r2v-2jm5](https://github.com/cli/cli/security/advisories/GHSA-q2rq-2r2v-2jm5), 2026-11-25: affected >=2.90.0 <=2.105.0, patched 2.106.0; older entries without repository ID still warn rather than prove identity. Current CI pin 2.106.1 exceeds this advisory's fix threshold; no general security claim. TESSERA account rename makes stable repo ID and no network fallback to legacy alias material; don't use old gh 2.105.0 for actual profile update, no automatic repair. [Git ls-tree](https://git-scm.com/docs/git-ls-tree) and [TUF specification](https://theupdateframework.github.io/specification/latest/): bind paths and target digests to exact versions, prevent mix-and-match and downgrade; adapt principles, no TUF compliance claim or new dependencies.

Independent read-only comparison of eight exact historical/target Git trees from UP02 matrix (nontruncated recursive trees, blob entries only, changed = same path different blob OID or mode):

| Skill | Old files | New files | Added | Removed | Changed |
|---|---:|---:|---:|---:|---:|
| microversion-release | 26 | 26 | 0 | 0 | 18 |
| project-audit | 35 | 35 | 0 | 0 | 10 |
| project-cleanup | 20 | 24 | 4 | 0 | 13 |
| repository-workflow | 26 | 30 | 4 | 0 | 8 |
| Total | 107 | 115 | 8 | 0 | 49 |

Public tree differences, not local bytes. New Cleanup paths: references/CLEANUP_EXECUTION.md, references/CLEANUP_EXECUTION.en.md, scripts/cleanup_executor.py, tests/test_cleanup_executor.py. Workflow: references/GITHUB_AGENT.md, references/GITHUB_AGENT.en.md, scripts/github_preflight.py, tests/test_github_preflight.py. ADOPT P04-U separate old/new file scopes verified from each raw tree, digest-bound; union for replacement scope only. Otherwise 2/4 old trees cannot pass the same-shape observer. Do not weaken unexpected-content checks.

### 2026-12-20 — Installation and skill discovery

Reviewed the [Agent Skills](https://agentskills.io/home) specification, [Codex](https://learn.chatgpt.com/docs/build-skills) documentation, [installation](https://cli.github.com/manual/gh_skill_install) and [update](https://cli.github.com/manual/gh_skill_update) guidance. The client uses metadata to discover and select instructions. Discovery does not guarantee selection. Pinning source and version supports reproducibility but does not establish preservation of local edits during updates.

Reuse the catalog, pin verification and safe installation. Provide an accessible entry point, task search, explicit scope and version, a preview and conflict checks. Updating existing skills requires separate preservation and rollback acceptance. Duplicate names and stale instructions are risks. Mandatory external services and automatic profile replacement are unnecessary.

Value hypothesis — less time to first correct application. Pilot on temporary profiles with 4 positive, 4 negative and 4 ambiguous requests. Measure time, selection, false activations and preservation of edits. Target 4/4 positives, 0/4 false activations on negatives and no overwrite. Review ambiguous cases manually. Demand and economic benefit are unmeasured, and the client pilot is NOT_VERIFIED. See the [handoff](CODEX_INSTALL_HANDOFF.en.md).


### 2026-12-29 — #126: root layout and project growth

UPDATE for PC01–PC05. Which root entries do tools require and how can repeated clutter be prevented? Reviewed [Python pyproject](https://packaging.python.org/en/latest/specifications/pyproject-toml/), [Cargo manifest](https://doc.rust-lang.org/cargo/reference/manifest.html), [Go go.mod](https://go.dev/doc/modules/gomod-ref), [GitHub Actions](https://docs.github.com/en/actions/get-started/quickstart), [gitignore](https://git-scm.com/docs/gitignore). Discovery paths depend on tool and version. Git ignore does not affect tracked files or establish reproducibility.

Compared root listings of [CPython v3.13.5](https://github.com/python/cpython/tree/6cb20a219a860eaf687b2d968b41c480c7461909), [Cargo 0.88.0](https://github.com/rust-lang/cargo/tree/99624be96e9d213b0e9b1e36451271f24e4a41d8), [Go 1.24.0](https://github.com/golang/go/tree/3901409b5d0fb7c85a3e6730a59943cc93b2835c). CPython has root configure.ac and Makefile.pre.in, Cargo has Cargo.toml and Cargo.lock, and Go has src and root go.env. A listing cannot establish redundancy or suitability elsewhere.

ADAPT: use project-specific policy with evidence and consumers for each entry. Check report uniqueness, links and producers, and launcher arguments and modes. [cargo clean](https://doc.rust-lang.org/cargo/commands/cargo-clean.html) supports dry-run but otherwise removes target. [pip cache](https://pip.pypa.io/en/stable/topics/caching/) and [npm cache](https://docs.npmjs.com/cli/v11/commands/npm-cache/) have their own scopes. Check version, scope and shared consumers first; no cleanup commands were run. Avoid universal size limits and automatic deletion. The first slice compares supplied records only; completeness, actual dependencies, rebuilds and growth measurements require separate evidence.


Additional #126 research, 2026-12-29. [Go workspaces](https://go.dev/ref/mod#workspaces) can combine modules, so check go.work and nested go.mod files. [Windows call](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/call), [start](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/start) and [VS Code tasks](https://code.visualstudio.com/docs/debugtest/tasks) have different invocation and working directory semantics. Compare launcher arguments, cwd, modes, shortcuts and external consumers. Equivalence requires launch checks. ADAPT the analysis; automatic consolidation is unauthorized.

### 2026-12-29 — #140 Skills over MCP

The [specification](https://modelcontextprotocol.io/extensions/skills/overview) requires binding URIs to the originating server, size and SHA-256 checks, frontmatter and full manifest verification before activation. Reading a resource does not activate a skill. ADAPT: compare supplied bytes locally; authentication, consent and actual client use remain separate checks.

### 2026-12-29 — #126 Hyper-V dependencies

[Get-VMHardDiskDrive](https://learn.microsoft.com/en-us/powershell/module/hyper-v/get-vmharddiskdrive) supports VM and checkpoint attachments, [Get-VMSnapshot](https://learn.microsoft.com/en-us/powershell/module/hyper-v/get-vmsnapshot) reports checkpoints, and [Get-VHD](https://learn.microsoft.com/en-us/powershell/module/hyper-v/get-vhd) reports disk metadata on an accessible host. [Microsoft guidance](https://learn.microsoft.com/en-us/troubleshoot/windows-server/virtualization/hyper-v-snapshots-checkpoints-differencing-disks) describes differencing chains and shared-storage access limits. ADAPT: review supplied graphs and retain ancestors transitively. External consumers and unregistered configurations require independent observation. Disk merges and deletion remain unauthorized.

### 2026-12-29 — #126 sparse restoration

[Microsoft Sparse File Operations](https://learn.microsoft.com/en-us/windows/win32/fileio/sparse-file-operations) describes explicit sparse support and zero-write limitations. [FSCTL_SET_SPARSE](https://learn.microsoft.com/en-us/windows/desktop/api/winioctl/ni-winioctl-fsctl_set_sparse) marks a file sparse. ADAPT: a portable rehearsal can seek over zero blocks and verify bytes. This does not establish sparse allocation on Windows. Native allocation, quotas and application recovery require separate measurements.

### 2026-12-29 — #126 access refusal and policy

[PowerShell Execution Policies](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_execution_policies/) describes Group Policy precedence. [Closing and Deleting Files](https://learn.microsoft.com/en-us/windows/win32/fileio/closing-and-deleting-files) describes open-handle restrictions. ADAPT: record the available error category and stop on refusal. An absent visible process does not prove that no handle exists. Do not change policy, close other processes' handles or retry through an alternate route. The cause of a specific failure requires separate observation.

### 29.12.2026 — #140 MCP Skills contract details

The [official overview](https://modelcontextprotocol.org/extensions/skills/overview) marks SEP-2640 Final and notes that SDK and host support is still developing. The [specification](https://skills.extensions.modelcontextprotocol.io/specification/beta/skills) describes MCP revision 2026-07-28 or later. A server declares resources and io.modelcontextprotocol/skills and implements skills/list and skills/get. resources/directory/read requires directoryRead=true. Identity includes the server and URI. The complete resources list contains byte size and SHA-256 for each file, including SKILL.md, with limits of 512 entries and 16 MiB. The dynamic value provides no content verification.

On read, compare size and digest to the held entry and compare frontmatter with the fetched SKILL.md. On mismatch, do not use the file, refresh the entry and revoke approval bound to the old set. A server digest establishes response consistency, while server trust requires separate verification. A local contract test for substitution and URI collisions is applicable to TESSERA. Specific client support remains NOT_VERIFIED until native testing. No persistent MCP server is required.

### 2026-12-29 — #140 restriction composition

[OASIS XACML 3.0, Appendix C](https://docs.oasis-open.org/xacml/3.0/xacml-3.0-core-spec-en.html) describes several decision-combining algorithms. C.2 gives denial priority and handles indeterminate results separately. This provides a reference for testing conflicts and invalid inputs.

TESSERA uses a bounded offline contract that intersects allow lists with host capabilities and removes deny entries. It does not implement XACML or establish client enforcement. The host remains responsible for verifying actual permissions. Extensions need separate negative tests for unknown and indeterminate decisions.

### 2026-12-29 — #140 second-client validation

[Claude Code Skills](https://code.claude.com/docs/en/skills) documents frontmatter validation through `claude plugin validate` on a skills directory. Automatic selection depends on description and context. Validation does not establish selection or execution.

On Windows Claude Code 2.1.260 validated 15/15 catalog entry points at c651c672 and rejected 15/15 malformed copies. Codex CLI 0.166.0 discovered the same 15 files in a separate repository. The digest and limits are in [Agent Skills Standard](AGENT_SKILLS_STANDARD.en.md). Actual application of a selected skill needs a separately authorized client pilot.

## 2026-12-30 — HTTP 403 diagnostics for installation checks

Two gh calls reported 403 in [CI 52630471481](https://github.com/TalonSQU/TESSERA/actions/runs/52630471481). The failed jobs passed on the second attempt. The cause remains unknown. Observed primary quota headroom does not rule out secondary limits or access denial. [GitHub documentation](https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api) describes waiting according to response headers and bounded backoff for confirmed limits. The gh text can only identify an explicitly reported reason. Do not treat it as response headers or automatically authorize retries.

PR CI 52638934485 reported `PRIMARY_LIMIT_REPORTED` on Linux. In CI 52640840052 Windows reported core remaining 0 of 5000 and reset 1798588981. This response establishes exhaustion for that request, not the cause of earlier failures. Retain the existing workflow order. Retry only after reset and verify the full gate.

## Bootstrap research trace

`python -B tools/plan_bootstrap_research.py` reads a bounded JSON object from
stdin. Supply `research` in the existing citation map format, an explicit
`max_age_days`, `requirements` with id, claim_ids and acceptance, and
`decisions` with id, requirement_ids, outcome and reason. Set schema_version
to 1. Outcomes are ADOPT, INTEGRATE, ADAPT, BUILD, DEFER or REJECT.

The trace flags missing decisions, missing claims and claims without current
uncontested full-source support for review. It fingerprints the complete input.
A recorded support state does not establish semantic support, source
authenticity or search completeness. No decision is executed.
Partial, unavailable and stale support or counter sources also require review.
The unresolved_sources field lists them by claim ID.

## 2026-12-30 — #156 independent development boundaries

**Facts and source limits.** [CMU SEI](https://sei.cmu.edu/library/cleanroom-software-engineering-reference/) describes Cleanroom Software Engineering as a specification, correctness verification and statistical testing process. Organizational isolation for independent implementation is a separate concept. [WIPO](https://www.wipo.int/en/web/copyright/activities/software) distinguishes expression from ideas and notes differences in patent regimes. [WIPO on trade secrets](https://www.wipo.int/en/web/trade-secrets) describes independent acquisition and the dependence of protection on applicable law and circumstances.
[EU Directive 2009/24/EC](https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=CELEX%3A32009L0024) covers program protection and conditions for interoperability actions. The [Rospatent guide](https://rospatent.gov.ru/ru/documents/ruc_evm_bd/download) concerns software registration in Russia and cites protection and exceptions. Check the law in force at the decision date. The [US Copyright Office](https://www.copyright.gov/ai/) discusses human contribution to copyrightability of AI outputs in the US. [WIPO on trademarks](https://www.wipo.int/en/web/trademarks) covers separate protection for signs.

**Process inference.** Before development, record permitted sources, access terms and licenses, functional requirements without copying expression, handoff restrictions and independent decisions. Review patents, marks, contracts, confidentiality and attribution separately. Public access and independent implementation alone do not establish permission to use a result.

**Limits.** This CR01 source review provides no legal opinion or component-specific jurisdiction assessment. CR02 needs an agreed contract with #140. CR03–CR09 remain on hold until then. Stop the handoff and seek qualified review when rights are unclear. Verify technical isolation and authorship separately.

### 30 December 2026 — limits of GitHub quota observations (#165, #176)

[GitHub documentation](https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api) states that different processing regions can report different remaining quotas within the same window. This may explain a discrepancy, but does not establish the cause of a specific failure. In [CI 52812744719](https://github.com/TalonSQU/TESSERA/actions/runs/52812744719), a REF failure reported 0/5000 and reset 18:36:30 UTC. A separate later probe reported 4562/5000. Only HTTP_403 was retained for the second tag lookup failure. The first response headers govern waiting. Do not infer the second classification from a neighboring request. Record the rerun outcome separately.

### 30 December 2026 — integration candidate checks (#162)

[GitHub required status checks](https://docs.github.com/en/pull-requests/how-tos/merge-and-close-pull-requests/troubleshooting-required-status-checks) distinguish the latest head from the test merge commit and describe the expected check source. Earlier commits do not satisfy the requirement. The pilot records the exact candidate, check app and current rules. Its success-only policy can be stricter than GitHub settings. Native rules, merge queues and complex review requirements need separate observation. Synthetic comparison does not authenticate authority.


### 31 December 2026 — contribution margin (#139)

The [U.S. Small Business Administration](https://www.sba.gov/counseling/plan-your-business/break-even-point-calculator/)
uses price minus variable cost in its break-even calculation. The #139 pilot
limits incremental volume to the smaller of available capacity and evidenced
or explicitly assumed demand. This is a one-period model assumption. It does
not prove sales. Negative margins and unknown values are preserved. Do not
automatically post the result to cash flows.

### 31 December 2026 — research preregistration (#181)

[PRISMA-P](https://www.prisma-statement.org/s/PRISMA-P-checklist.pdf) describes
advance specification of eligibility and sources for systematic reviews.
The #181 technical pilot adapts subquestions, assumptions, criteria and a stop
rule within a bounded plan. It does not establish search completeness or
PRISMA-P compliance.

### 31.12.2026 — visual name collisions (#182)

[Unicode UTS #39, revision 34](https://www.unicode.org/reports/tr39/tr39-34.html)
defines skeleton via LTR bidiSkeleton. The internal transformation uses NFD,
removal of Default_Ignorable_Code_Point, data mappings and a second NFD.
The general case also accounts for bidirectional display. Results depend on the
Unicode version and must be recomputed after a version change. Skeleton equality
can be overinclusive.

**Decision.** NFKC/casefold is not UTS #39 screening. A future pilot needs pinned
Unicode data, algorithm versions and tests for different text directions.
This screening cannot establish legal availability. The current screen_names
retains only limited comparison of supplied names. External registries and real
language pilots remain NOT_VERIFIED.

### 31.12.2026 — Unicode research example (#181, #182)

[UAX #15](https://www.unicode.org/reports/tr15/) distinguishes canonical NFD
from compatibility NFKC. Together with the previously inspected UTS #39
section, this supports the distinction between normalization and visual
confusability. Both documents have one publisher, so they do not establish
independent corroboration. The [retrospective example](../skills/deep-research/references/UNICODE_EXAMPLE.en.md)
marks both sources PARTIAL and does not claim preregistration or complete search.

### 31.12.2026 — Agent Skills reference validation (#166)

**Facts.** The README, specification, root LICENSE and skills-ref README were
inspected in [agentskills/agentskills](https://github.com/agentskills/agentskills)
at commit `83021e2be457a9b6679148719c1f6074f0ad975e`. The root license is Apache-2.0.
The README describes skills-ref as a demonstration library not intended for
production. Existing CI uses pinned source and hashed dependencies to validate
skills. This review did not execute candidate code.

**Decision.** Keep the existing reference check in CI. Do not introduce the
library into a production runtime without a measured gap and dependency review.
Full dependency licensing, performance and native activation remain unverified.
The connected GitHub read does not prove anonymous access. The separate live
anonymous pilot #400 observed TESSERA metadata and one commit in
[PR CI](https://github.com/TalonSQU/TESSERA/actions/runs/52884200232).
Revisit after a pin change or a measured gap.

### 31.12.2026 — skill discovery and installation (#166, #159)

**Sources.** The historical Astryx comparison dated 20 December was recovered
from retained work. [Astryx](https://github.com/meta/astryx) and its
[architecture](https://github.com/meta/astryx/wiki/System-Architecture) describe
a React design system. [Closed issue #3373](https://github.com/meta/astryx/issues/3373)
reported an undocumented compiler setup requirement after copying components.
This was a user report for a specific version, and the current defect is unverified. The current architecture page describes precompiled CSS for normal consumption.
[Codex Build skills](https://learn.chatgpt.com/docs/build-skills) describes
instruction selection through metadata. [gh skill install](https://cli.github.com/manual/gh_skill_install)
and [update](https://cli.github.com/manual/gh_skill_update) document source
tracking, version pinning and skipping pinned skills during updates.

**Decision.** ADAPT the catalog entry point, search, explicit scope and version
selection, and conflict preflight. Reuse CATALOG and installation checks.
REJECT mandatory npm, copying React components and overwriting AGENTS.md or
the working profile. Discovering a skill does not prove its actual use.

**Hypothesis test.** Compare the existing and proposed entry points in separate
temporary profiles on the same 12 tasks, with four positive, four negative and
four ambiguous cases. Measure time to correct use, false activations and
preservation of local changes. The pilot target is 4/4 positive cases, 0/4
false activations on negative cases and no overwrites. Assess ambiguous cases
separately. The real client pilot and economic benefit are NOT_VERIFIED.
Revisit when installation or selection behavior changes.

At 19:34 UTC on 31 December 2026, the anonymous Capability Discovery GET
observed [meta/astryx](https://github.com/meta/astryx) main
`6cdd510c624005381b1c4584d6ee00a161d587b0`, tree
`8eda39e079d344e7f26298b8db9c630daaef6c78`. Coverage is limited to metadata
and one commit. License, source authenticity and practical benefit remain
NOT_VERIFIED. No adoption authorization was granted.

The connected GitHub route provided the
[README](https://github.com/meta/astryx/blob/6cdd510c624005381b1c4584d6ee00a161d587b0/README.md)
and [LICENSE](https://github.com/meta/astryx/blob/6cdd510c624005381b1c4584d6ee00a161d587b0/LICENSE)
at the same commit. The root license is MIT. The README describes project
and global CLI modes. Dependency licenses, CLI execution and benefit to
TESSERA remain unverified.
