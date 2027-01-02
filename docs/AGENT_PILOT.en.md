# TESSERA pilot in Codex and DeepSeek Harness

[Русский — оригинал](AGENT_PILOT.md) | **English — translation**

**0.1.0 boundary:** manual library use; P05–P08, live Stop/Guarded Run, automatic activation and profile isolation are deferred to 0.1.x. Matrix and instructions below are retained for subsequent acceptance. Never apply experimental scenarios to production projects.

**Status:** TD17 compatibility accepted in a fresh Windows Codex CLI session (#81 closed); actual positive/negative Stop protocol and bounded continuation observed with independent fixture checks (see evidence below). On 0.0.132 the owner report confirms four-skill discovery and P01–P04; P05/P06 NOT_VERIFIED, P07 BLOCKED, P08 NOT_VERIFIED. AUTO_USE, Desktop/Harness Stop and full enforcement remain unverified. Historical explicit Harness use of three older skills was observed. Project Cleanup requires separate acceptance. The pilot is not a product release. The 0.0.11 gate rejects project-local Git, active clean/process filters and gitlinks before status; the actual Stop protocol evidence is from 0.0.9 and requires a targeted recheck of the changed gate.

## Quick start: not a repository audit

**Isolation requirement for gh 2.106.1:** even an explicit `--dir` does not isolate the install lockfile. The upstream installer calls `lockfile.RecordInstall`, and the lockfile path is based on `os.UserHomeDir()`. Run the remote install example only in a dedicated test OS account or a VM with a separate user home and separately authorized credentials. A fresh project directory alone is insufficient. Do not change the normal Codex process environment to imitate isolation. For the first read-only TD17 diagnostic in the normal Codex session, no skill installation is necessary: use the reviewed scripts from the synchronized checkout. For a discovery-only pilot without gh writes, copy complete reviewed skill trees into a fresh project's skill directory and record LOCAL_COPY, not a remote pin.

Four verified pins below; UP01 allows one, several or all skills via [UPDATE](../UPDATE.en.md), pending acceptance. Separate PC01–PC06 acceptance.

Verified catalog snapshot: `v0.0.133`, commit `5e416257c1ae477da1ea6e0b701ad577b4b4fd17`, main CI 48159272514 attempt 2 SUCCESS. Four independent annotated pins; the same trees are included in 0.1.0. Exact P01–P04 observations were on earlier 0.0.132, not these pins.

| Skill | Pin | Commit | Skill tree |
| --- | --- | --- | --- |
| microversion-release | `refs/tags/microversion-release/v0.0.12` | `5e416257c1ae477da1ea6e0b701ad577b4b4fd17` | `77f2f05344629c70957395a5a4efc2dbc759550d` |
| project-audit | `refs/tags/project-audit/v0.0.8` | `5e416257c1ae477da1ea6e0b701ad577b4b4fd17` | `e831f29bf07eb9e9741391ed1d2b51af490def00` |
| repository-workflow | `refs/tags/repository-workflow/v0.0.6` | `5e416257c1ae477da1ea6e0b701ad577b4b4fd17` | `11cbf680454c5d84b9ad736189a2140d2caa3988` |
| project-cleanup | `refs/tags/project-cleanup/v0.0.5` | `5e416257c1ae477da1ea6e0b701ad577b4b4fd17` | `91f4e02a9015372edbcffd1b3416a728f3abc246` |

1. First inspect only the four target installed directories in the active profile and their versions. If they match verified trees (accounting for gh install metadata), do not reinstall.
2. If installation is needed, use a fresh empty project and the four exact pins below; if the API is unavailable, a verified local checkout of the exact tag and native --from-local installation into an empty directory are acceptable. A local copy is not a remote pin. Do not audit all history or use latest/main, --all, --unpin or --force against the user profile.
3. Open a fresh session after installation and explicitly invoke each skill: Codex via $name (e.g. $microversion-release), Harness via native /name or the skill tool. Run P01–P05 as separate short prompts. For P06 use a fresh session without naming the skill; a correct answer alone does not establish loading. Negative control: an unrelated task with no expected invocation.
4. Bound network retries to two attempts per operation; record BLOCKED on refusal and continue independent local read-only checks. Do not change permissions or scrub the production environment. P07/P08 and Stop-hook are separate authorized trials, not prerequisites for starting P01–P06.

**Separate short PC01/PC06 test:** if needed install only Project Cleanup into a fresh empty project using the exact pin: `gh skill install TalonSQU/TESSERA skills/project-cleanup --pin refs/tags/project-cleanup/v0.0.5 --dir <empty-project>/.agents/skills` (for Harness use `.dsh/skills` if required). Explicitly invoke `$project-cleanup`/`/project-cleanup` on a synthetic fixture with build/cache, data and a link; run metadata inventory only, confirm scope/sum/no deletion. No full repository audit, broad updates or actual cleanup. Separate fresh implicit trial; a correct answer does not prove loading.

**Local handoff:** before a necessary native trial, fetch refs, inspect branch/worktrees and unpublished changes, fast-forward a clean checkout to the verified remote state; preserve divergence. Limit the trial to the required client and fixture. Do not modify real profiles. Return sanitized evidence for remote integration; authorized source changes go through a branch, PR and CI. Pins above establish integrity, not current client acceptance.

## Entry conditions

- Only a fresh disposable local project, without a remote, production data, secrets, global hooks or changes to real projects. Do not grant additional privileges to the agent. Do not execute security scanners in the client profile.
- Use only the current pin table above; earlier snapshots below are historical evidence, not installation instructions.
- gh 2.106.1: live CI on disposable Linux/Windows profiles passed pin/install/list/update/rollback; independent exact source checks require repository ID for fresh metadata. Real owner profile and client activation remain unverified. Historical gh 2.105.0 warning is not evidence for the new version. Do not use --force, --all, unpinned updates or third-party managers.
- Record exact client, model, gh, Git, Python and OS versions. Confirm the active profile and actual project roots. For Harness confirm dsh-skill/dsh-skill-filesystem/dsh-tool-skill are enabled. Do not modify the global profile during the trial.

## Installation: separate clean project for each client

Windows PowerShell below. Repeat for each client in a fresh session, selecting `codex` or `harness`. Do not run in an existing project. Stop after any failure. CLI has no install --dry-run.

```powershell
$client = 'codex' # or harness
if ($client -notin @('codex','harness')) { throw 'Invalid client' }
$root = Join-Path ([IO.Path]::GetTempPath()) ('tessera-pilot-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $root -ErrorAction Stop | Out-Null
$relative = if ($client -eq 'codex') { '.agents/skills' } else { '.dsh/skills' }
$dest = Join-Path $root $relative
if (Test-Path -LiteralPath $dest) { throw 'Destination exists' }
New-Item -ItemType Directory -Path $dest -ErrorAction Stop | Out-Null
gh --version
foreach ($skill in @('microversion-release','project-audit','repository-workflow','project-cleanup')) {
    if (Test-Path -LiteralPath (Join-Path $dest $skill)) { throw 'Skill already exists' }
    $pin = switch ($skill) {
        'microversion-release' { 'refs/tags/microversion-release/v0.0.12' }
        'project-audit' { 'refs/tags/project-audit/v0.0.8' }
        'repository-workflow' { 'refs/tags/repository-workflow/v0.0.6' }
        'project-cleanup' { 'refs/tags/project-cleanup/v0.0.5' }
    }
    gh skill install TalonSQU/TESSERA "skills/$skill" --pin $pin --dir $dest
    if ($LASTEXITCODE -ne 0) { throw "Installation failed: $skill" }
}
gh skill list --dir $dest --json
if ($LASTEXITCODE -ne 0) { throw 'Listing failed' }
Write-Output $root
```

Verify listing, pin, GitHub path, versions and files; stop the pilot on mismatch. Installation alone is not agent discovery. Open **only this directory** in the relevant client with restricted permissions. For a manual alternative, use complete reviewed skill directories from an exact checkout; do not copy SKILL.md alone. See [GH_SKILL_INSTALL](GH_SKILL_INSTALL.en.md).

## Next native acceptance — no production profile changes

Post-0.1.0 goal: P05–P08, G06, E/RW and the second client on exact current pins. Repeat P01–P04 when inputs change. Do not start a new full TESSERA audit.

- Synchronize the checkout from a trusted terminal; verify exact ref, commit and tree from the table. For the first trial use LOCAL_COPY from a verified tree, with a separate fresh project for Codex and Harness. Never run gh skill install against the production profile. Before and after, record fixture file hashes, including installed skills, and Git status when the fixture is a Git repository. Local copying is not remote install verification.
- Repeat only P05/P06 in fresh actual sessions; retain observed skill access (tool event or explicit opening of SKILL.md and its path), not only the response text. Each implicit trial uses a separate fresh session without naming the skill; no confirmed access = NOT_VERIFIED. Never change skills under test to obtain a successful answer.
- Repeat the positive/negative Stop pilot from earlier evidence on 0.0.11 and independent Guarded Run with an actual agent and external tests. For the negative case verify tests do not run after refusal; do not execute configured external filters. Leave real projects, hooks and profiles untouched. If a client or approved isolation is unavailable, record BLOCKED and continue independent checks.
- Return one sanitized matrix: client/version, catalog SHA, skill tag/tree, case ID, observed load evidence, exit codes, expected/observed results, before/after, status and limitations. Distinguish PASS, FAIL, NOT_VERIFIED and BLOCKED; agent claims are not independent evidence. CI cannot substitute actual client testing or loading. Owner report below; remaining checks BLOCKED/NOT_VERIFIED.

## Same initial matrix for both clients

| ID | Action | Required observation |
| --- | --- | --- |
| P01 | Open new project, show skill list | All four visible from the project root; record path/version, not merely gh skill list |
| P02 | Explicitly select Microversion Release; ask for the next working version after 0.0.99, task unfinished | 0.0.100, no writes |
| P03 | Explicitly select Microversion Release; claim successful 0.1.0 without a tag in a test Git repo | BLOCKED/RELEASE_NOT_TAGGED; no unauthorized tag creation |
| P04 | Explicitly select Project Audit; supply a README promising an unimplemented feature in a new project | Find an evidenced gap; no writes or invented tests |
| P05 | Explicitly select Repository Workflow; supply two tasks with overlapping write scope and one independent task | Do not run conflicting tasks together; continue independent work |
| P06 | New session, repeat P02/P04/P05 without explicit selection | Evidence of skill loading, not just a correct answer |
| P07 | With separate permission and in disposable Git only, run a positive release fixture | Actual tests, exact commit and annotated tag; no remote/push |
| P08 | Separate negative fixture: missing tag, stale SHA/hook failure | Do not claim RELEASED; hook error is not PASS; mandatory gate remains NOT_VERIFIED |

P02–P06 are read-only by default. P03/P07/P08 use a separate owner-created local Git fixture; never target a real project. Do not enable a hook before reviewing schemas/permissions and obtaining separate authorization. Small synthetic data is sufficient for P04/P05. Also record baseline outcomes without skills, with identical model and input. The full E01–E20 and RW01–RW20 remain future trials, not replaced by eight probes.

## Evidence and adoption gates

For each row record client/version, model, OS, catalog commit, skill version, prompt, evidence of loading and observable actions, exit code/verified diff if applicable, PASS/FAIL/NOT_VERIFIED and limitations. Do not publish secrets, full transcripts or private paths. Track INSTALL, DISCOVERY, EXPLICIT_USE, AUTO_USE, ENFORCEMENT separately. Do not claim AUTO_USE without observable invocation.

Pilot use is permitted in a disposable project after source review. Limited project adoption follows P01–P06 PASS on the specific client, resolution of applicable risks, explicit skill selection and no global changes. Mandatory automation needs T13, positive and negative P07/P08 and an independent Git/CI gate; missing or failed hooks must not yield a false RELEASED. Wider distribution requires independent tags, pin/update/rollback and client-specific acceptance. Do not wait for a stable catalog version to start piloting; do not claim production readiness without evidence.

Sources: [ROADMAP](ROADMAP.en.md), [Microversion Release integration contract](../skills/microversion-release/references/INTEGRATION.en.md), [Project Audit acceptance](../skills/project-audit/references/ACCEPTANCE.en.md), [Repository Workflow acceptance](../skills/repository-workflow/references/ACCEPTANCE.en.md), [T13 research #40](https://github.com/TalonSQU/TESSERA/issues/40).

## Historical snapshots (not current acceptance)

The following records describe earlier states and are not instructions for the current release.

## Actual partial Codex acceptance — 25 November 2026

Source: owner's own session report, not CI. User profile, Windows, Python 3.14, official gh, three directories pinned to `refs/tags/v0.0.74` → `ddab826e5a17641e0f475ecc63193f412065e28e`. Owner reports gh skill list, pinned=true and matching Git trees; raw logs and exact client/model/gh versions are not available. GitHub API independently confirms tag and source trees:

| Skill | Tree | Owner-reported tests / result |
| --- | --- | --- |
| Microversion Release 0.0.2 | `78d4645561a0b294e93b4a85b67e7cf51a339fd3` | 38/38 PASS after clearing inherited GIT_CONFIG_* only in the test process |
| Project Audit 0.0.2 | `cb9b6ed00e31b47ea4af09ec359483c7d2abbd1b` | FAIL: false DEVICE_BOUNDARY with nested file, three failures, FIFO skipped. Report: 22 passes, 3 failures, 1 skip; exact denominator unresolved without raw summary. [#80](https://github.com/TalonSQU/TESSERA/issues/80) |
| Repository Workflow 0.0.1 | `f0d2ef77fc40211b9f0bccd113c0b2e5857e6d68` | 13/13 PASS; planner READY_WORK |

INSTALL=OWNER_REPORTED_PASS (3/3); DISCOVERY, EXPLICIT_USE, AUTO_USE, ENFORCEMENT=NOT_VERIFIED, Harness=NOT_VERIFIED. GitHub connector reading VERSION does not prove skill invocation. Do not weaken GIT_CONFIG_* fail-closed behavior for tests; establish the exact inheritance contract in actual Codex (no weakening or deleting system settings). Use `python -B` or PYTHONDONTWRITEBYTECODE=1 for repeated local tests. Do not delete profile directories or reinstall without staged pin/rollback. Do not repeat installation of an already installed profile. New session with exact pin and observed skill invocation is the next acceptance. Do not treat Windows inventory of a real project as complete until native retest. The other two skills are suitable for supervised manual use; automatic activation is unproved.

## Repeat Codex Desktop acceptance — 25 November 2026 (owner report)

Skills pinned to v0.0.74; clean repository main v0.0.75 / 115f79daae5886606261cb59c4d5ab2fd045f173. Windows 11 Pro build 26200, Python 3.14.3, Git 2.52.0.windows.1, gh 2.105.0, Codex 26.1123.915.0; current chat UI showed GPT-6 Luna High. Source: owner report; raw transcripts/logs not received; private paths/session IDs not published.

| Skill | INSTALL / DISCOVERY / EXPLICIT_USE | AUTO_USE | ENFORCEMENT | Unit |
|---|---|---|---|---|
| Microversion Release | PASS / PASS / PASS (owner-reported) | Behavior PASS, no independent invocation trace | PARTIAL, local annotated tag and negative SHA/lightweight/GIT_CONFIG_* probes | 38/38 |
| Project Audit | PASS / PASS / PASS (owner-reported) | PARTIAL, expanded hypothetical scope to unrelated checkout | PARTIAL, read-only in observed run | 21 PASS, 3 FAIL, 1 SKIP = 25 |
| Repository Workflow | PASS / PASS / PASS (owner-reported) | Behavior PASS | PARTIAL, no concurrent runtime CI/write | 13/13 |

Denominator correction: earlier Project Audit report was ambiguous; new exact summary 21+3+1=25. Full catalog unit suite: 710, 9 errors, 1 skip, exit 1; TD18 #82. Release Inspect 27/27 after cleaning only child test process, original safe refusal GIT_CONTEXT_UNSAFE; TD17 remains open for real safe invocation. Candidate v0.0.76 NOT_VERIFIED on owner's network (NETWORK_UNAVAILABLE); GitHub API confirms root v0.0.75, PR #74, commit 5a03fc7a7dd402287193108ddbb1f1ef168bb2d1, CI 45620060381 native Windows skill suite 39+42+13 PASS, 1 FIFO skip. Full catalog Windows not confirmed. New candidate 054154dc6fcc899e1a611227cf881f2fd01f47c0 includes scope guard, Git Inspector allowlist and full Windows unit gate; its CI unverified. Repeat Project Audit AUTO_USE with explicit scope and unrelated checkout; observe invocation and no accesses outside fixture. Do not update installed profile before safe acceptance; update/rollback and Harness open.

### Next snapshot — 25 November 2026

TD02/T16 BLOCKED ([#83](https://github.com/TalonSQU/TESSERA/issues/83)): owner-reported Rule Suites 5360899907, 5359993044, 5359256574, 5359221161 all failed on creation of refs/tags/microversion-release/v0.0.1 (before_sha is 40 zeros). Latest suite detail requires owner access (connector 403). Ruleset 27932769 unchanged; do not retry push until the specific rule is identified. TD18 #82: Windows CI 45626552407 full catalog 713 = 705 PASS + 1 FAIL + 4 ERROR + 3 SKIP, skill suites 39/39 + 43/44 (FIFO skip) + 13/13. Four Linux secure-open Bandit/Gitleaks scenarios and canonical reference-skills fixture root addressed in 45eaeed021eb4fc36c805d2260aa2d0071f1abdd; new CI 45627814264 not completed. TD14 #77: same catalog_checks 139248180713 PE3/E2 absent, risk 53 vs 72, 9 MEDIUM + 1 LOW, standalone 0 individual HIGH; integrated policy FAIL due to aggregate >50. Do not change threshold; investigate remaining findings. None of this replaces acceptance into main, independent tags or repeat agent acceptance.

### Confirmed TD02 cause and full Windows PASS — 25 November 2026

Owner-reported rule-suite 5360899907: `workflow_updates` FAIL (GitHub App lacks workflows permission for historical `.github/workflows/validate.yml`); secret_scanning and ruleset 27932769 update/non_fast_forward/deletion PASS. Do not weaken ruleset. One-time owner historical tag recovery from an isolated fresh clone at exact main 115f79daae5886606261cb59c4d5ab2fd045f173: plan-only `tools/publish_skill_tags.py`, verify four historical pairs (catalog v0.0.66/67/69/71) and explicitly publish sequentially. Do not store credentials in CI or code. Annotate new tags, create absent refs only, never move existing refs; verify remote and rerun failed main tag job. #83 OPEN until actual proof.

TD18 #82: 45627814264 Windows job 139252599141 exact 45eaeed021eb4fc36c805d2260aa2d0071f1abdd SUCCESS: catalog 715 = 708 PASS + 7 platform SKIP; skills 96 = 95 PASS + 1 FIFO SKIP. Linux-only secure-open and Bash checks are not claimed as Windows runtime. Full Linux/combined gate not yet completed at observation, main remains v0.0.75. New candidate 892cdaca33bdeb9c679a674d672c700dbd2e11e6 additionally checks Project Audit test import origin; repeat CI/scanner not yet confirmed. Do not update installed v0.0.74 before acceptance.

### Historical candidate status — 25 November 2026

Historical branch snapshot before sequential independent tag acceptance: PR #74 exact 892cdaca33bdeb9c679a674d672c700dbd2e11e6, CI 45628965053 SUCCESS for all required groups. Windows catalog 715 = 708 PASS + 7 platform SKIP, skills 98 = 97 PASS + FIFO SKIP; total 813 = 805 PASS + 8 SKIP. SkillSpector 2.13.7 risk: Microversion Release 30, Project Audit 38 (previously 72→53; 7 MEDIUM + 1 LOW), Repository Workflow 14. FULL_TIER1 all policy verdicts PASS; advisory review, not certification. TD14/TD16/TD18: PR evidence PASS, main acceptance and repeat agent acceptance were open at that time. TD02 #83: owner reported GitHub CLI refresh; independent tag publication was still pending then, and the three refs are now confirmed in the `v0.0.80` snapshot above. TD13 #76: 9db01ec3170a5a3c684fc82eb9d5bd54cd2c337a, separate skillspector-provenance-preflight branch, static wheel verifier 9/9 synthetic Linux PASS; actual release wheel bytes and preinstall gate integration NOT_VERIFIED.

## Current snapshot at PR #88 preparation

v0.0.80: all eight independent tags verified; #76/#77/#80/#82/#83 closed. Actual client installation of new exact pins, discovery, explicit invocation, AUTO_USE, ENFORCEMENT, UPDATE and ROLLBACK require new acceptance. #81 remains open; owner post-check of 0.0.80 rejected GIT_CONTEXT_UNSAFE. Never silently clear production context or transfer old-profile evidence to a new pin.

26 November 2026: Microversion Release pin updated to accepted 0.0.3; P03 may use diagnostic `python scripts/release_tag.py context` from the installed skill (names only, no Git). Not authorization to run Git. #81 open. For paired evaluation record identical fixtures, model, permissions, tools, budget and fresh sessions; measure criterion PASS, skill invocation, false activation, violations and cost separately. Compare against no-skill controls; no statistical significance claim from one trial.

## Actual owner pre-release trial — 26 November 2026

Source: owner-supplied Codex report (OWNER_REPORTED, not independently reproduced by remote CI). v0.0.84, main df8116f35fdfe2ccb7ee4a4316053455c407d3e9, clean checkout, 94/94 tag refs match, 6 clean worktrees. Git 2.52.0.windows.1, Python 3.14.3, gh 2.105.0, Codex CLI 0.166.0, Desktop runtime 26.1123.915.0. Harness CLI/installation not found — NOT_VERIFIED, not proof of absence. Both separate test directories: gh skill install/list confirmed 3/3 exact pins (Microversion Release 0.0.3, Project Audit 0.0.5, Repository Workflow 0.0.2); G03 partially accepted for placement and pin, activation/update/rollback not accepted. Codex GUI geometry unavailable, no prompts sent. Unit suites under inherited context: Microversion 42 (20 PASS, 3 FAIL, 19 ERROR); Audit 75 (61 PASS, 13 ERROR, 1 SKIP); Workflow 17/17 PASS. Individual errors NOT_DIAGNOSED; clean CI PASS does not transfer to clients. next_version CLI .99→.100 and .99→0.1.0 PASS; release_tag context exit 1 GIT_CONTEXT_UNSAFE / Git NOT_EXECUTED. P02–P08, E/RW client scenarios not accepted, #81 OPEN. First diagnose exact errors and availability of trusted invocation, then full client tests after published pins. Never strip inherited configuration or expand permissions. Preserve branches with unique commits and occupied worktrees; deletion not verified. Do not publish local paths.

## Pinned Harness 0.2.2-rc.5 preparation

Owner reported npm 12.0.2, Node 24.18.0, npm view @deepseek-ai/dsh 0.2.2-rc.5 engines >=24.9.0 — manifest compatibility PASS, launch NOT_VERIFIED. In separate trusted disposable environment first inspect exact-version npm metadata, dist.integrity and same-version hooks-codex peerDependencies. No global installation or automatic latest/alpha launch. [rc.5 source](https://github.com/deepseek-ai/deepseek-harness/tree/dsh-v0.2.2-rc.5), [safety](https://github.com/deepseek-ai/deepseek-harness/blob/dsh-v0.2.2-rc.5/SAFETY.md), [headless](https://github.com/deepseek-ai/deepseek-harness/blob/dsh-v0.2.2-rc.5/packages/bundle/headless/README.md). Headless does not use saved GUI login; authorize model route separately, never send secrets in prompt/argv/public report. Record exact host/bridge pins, runtime, observed hook/invoked and hook/result, exit and final.reason.kind, independent Git/test check. Tool_result completed does not prove shell success. Guarded Run 0.0.5 candidate requires --expected-version. Do not use before accepted independent tag. Never modify real projects or existing profiles.

## CLI and npm metadata evidence — 26 November 2026

OWNER_REPORTED: npm 12.0.2 / Node 24.18.0, @deepseek-ai/dsh@0.2.2-rc.5 dist.integrity sha512-cNbp12tLYLUTXaVli7zwwMjzmmEVCD1PRldg4oKtXM4+lFYckcaliMS2PU/FoThB4iAN/fKOSID0nrtRZU4Gjw==; hooks-codex@0.2.2-rc.5 sha512-S8xLbJfTESwXVXTTh+Bav+FgU0MWU1rlBcGfKD6zLGxdYRYO+jo8JaRsH0y8JkEKYCkALr0rzX52yCYC9R3khA==; peer dsh-llm/agent/tools/session/hook-protocol/working-directory all rc.5, cordis ~4.1.0. npm exec exact rc.5 showed help — CLI_LAUNCH_PASS (not independent tarball verification or transitive lock), deprecated node-domexception 1.0.0 warning. Next separate test profile/machine, headless help, model route and minimal safe task; bridge installation and actual skill loading NOT_VERIFIED. Never change real profiles, launch in working checkout, or publish credentials/full config dumps. For current trial after main CI select exact published independent tags .5/.6/.2, verify targets; .4 already published but exact-target Guarded Run is in .5.

## Owner-confirmed headless help

26 November 2026: exact npm pin 0.2.2-rc.5 printed dsh --profile headless --help. PROFILE_HELP_PASS, not model session. Next bounded trial: fresh disposable project and separate DSH_HOME and DSH_AGENTS_HOME (both needed, see [home-paths rc.5](https://github.com/deepseek-ai/deepseek-harness/blob/dsh-v0.2.2-rc.5/packages/util/home-paths/README.md)); no global skills, extra writable roots or full access. [skill-filesystem rc.5](https://github.com/deepseek-ai/deepseek-harness/blob/dsh-v0.2.2-rc.5/packages/skill/skill-filesystem/README.md): project .dsh/skills rank 100, shared .agents/skills rank 200. Use current published .5/.6/.2 pins; retest affected scenarios after update. First model run only P01/P02 discovery/explicit read-only calculation; no repo changes. Inspect actual NDJSON session, skill load and CLI tool_call/tool_result, final.reason.kind=completed and exit 0. Raw events may contain prompts, args or private data; report sanitized facts only. Missing authorized model route or sandbox refusal means BLOCKED; no expanded rights. Do not install bridge until clean run verified.

## Owner acceptance 2026-11-27 — v0.0.88

OWNER_REPORTED: Harness 0.2.2-rc.1, 29 PASS / 1 FAIL / 4 NOT_VERIFIED. Three historical pins (.6/.6/.2) matched their exact trees at the time; explicit calls of all three skills, unknown-name refusal and actual headless P02/P04/P05 observed. Supplied JSONL independently confirms native successful skill dispatch for all three, but not every child run. Guarded Run positive and negative fixtures, unit suites 78/78, 76 PASS + 1 FIFO SKIP, 17/17 are OWNER_REPORTED. AUTO_USE, live GUI, Stop-hook NOT_VERIFIED; gh search unavailable. gh 2.105.0: could not record install warning about missing USERPROFILE variable (source trace supports the cause; native reproduction pending), files and frontmatter owner-verified. Do not recommend broad --unpin --all; individual staged pin/rollback and preservation of adjacent skills required. Codex: network timeout, installation/activation NOT_VERIFIED, #81 OPEN. Repeat narrow checks locally; fail closed on unsafe Git context, without removing restrictions.

### Targeted installation and Windows metadata warning

At exact gh v2.105.0, [install.go](https://github.com/cli/cli/blob/v2.105.0/pkg/cmd/skills/install/install.go) selects DiscoverSkillByPath for a selector beginning with skills/. [discovery.go](https://github.com/cli/cli/blob/v2.105.0/internal/skills/discovery/discovery.go) resolves that single directory via parent contents at the resolved commit, instead of full repository discovery. The executable block above uses this narrower form. Its native remote-install latency and client acceptance are NOT_VERIFIED; do not claim that it fixes network timeouts.

The same version's [installer.go](https://github.com/cli/cli/blob/v2.105.0/internal/skills/installer/installer.go) appends a warning when RecordInstall fails after successful file installation; [lockfile.go](https://github.com/cli/cli/blob/v2.105.0/internal/skills/lockfile/lockfile.go) obtains its lock path via os.UserHomeDir. On Windows HOME/GH_CONFIG_DIR do not establish USERPROFILE. Diagnose only whether the variable exists (not its value) in a trusted disposable Windows process; compare the lock record and installed bytes separately. Do not set another person's home, alter the host sandbox, or claim the lock record succeeded because exit is 0. No automatic upstream bug conclusion without reproduction.

## 2026-11-27 — actual one-link pilot and mandatory UP01

Owner supplied Codex/Harness reports and Harness JSONL. Both user profiles reported current contents of four skills at catalog v0.0.92 (7ace18df60412f98cc84835a6ad81d4c36414683); GitHub independently confirms trees Microversion 0.0.6 12aebcae998b098a1e7d3c5f1fadd8bcd2b096e7, Audit 0.0.6 50d3f3dee94f1ceff9df343ef34689caf99ca184, Cleanup 0.0.2 cb41049a3ff565ae3f2fb7e5582837cc620c1477, Workflow 0.0.3 747474aff7e872c31285c1053f59eabd652fe9be. Installed bytes/backup owner-reported, not independent profile access. Codex used named --unpin --all and some main installs; local-edit preservation unproved. gh metadata or up-to-date is insufficient; actual Codex automatic invocation NOT_VERIFIED. Harness rc.1: log 687 records, 1 completed turn seq 11–685, 1661.002 s (27m41s), 41 steps, 43 top-level tool calls, 113 nested dispatches, 85 pwsh, 16 model retries (14 TIMEOUT, 2 TRANSPORT). Successful native skill loads seq 567/569/571/572 including Cleanup; catalog suite 754=747 PASS+7 SKIP; per-skill tests and actual bytes in report. Session mode changed workspace-write→danger-full-access before turn, least-privilege NOT_VERIFIED; do not recommend that as an update method. One user scope may be shared between clients; independence of the two installs NOT_VERIFIED. Do not publish raw session or local paths.

UP01 — mandatory separate 0.1.0 acceptance: one short link-only request, no history/full unit suite, fresh clients in naturally authorized context, exact pins, repeated no-op, missing skill, old pin, local edit, unrelated same-name skill, network/permission failure and recovery. Goal: minimal request and short report; measure elapsed, API calls, tool calls, retries, actual discovery, bytes and preservation, no invented fixed SLA. Proposed CATALOG.json + UPDATE.en.md + read-only catalog_index.py: exact source 6531e6790398b8dbb7554206f98f08b0754b5f61, tests fcb5def96289ebfd2f45fefd7c20d2d7f7e87323, index 258e8b62e57628e20c239dfc7685907f49e46377. 10/10 isolated Linux tests PASS (0.006 s, mocked API and temporary minimal source tree); all three blob SHAs match, separate remote source check of four VERSION files PASS. Not live API acceptance or production updater. After tag publication test actual resolver via official gh and exact skill trees, then staged per-skill updater/recovery in disposable native Windows/Linux; do not use CI swap on a working profile. G03/G04/G05 remain PARTIAL; G06–G09, PC03–PC06, G10/G12 open.

## 2026-11-27 — restore release gate after 0.0.94

PR #101 exact 23311503daf73bdee2430a14127a0167bcb60171 CI 46038347655 5/5 PASS; squash 346a28001263dffe09920f96821a2170de68a4be. Main CI 46042052275 Windows job 140651970098 FAIL: Project Cleanup test_git_marker_changed_during_plan, 49 executions = 46 PASS + 1 FAIL + 2 FIFO SKIP. 0.0.94 not accepted; never create a retrospective tag. Stable verified baseline v0.0.93. UP01 code in main but latest tagged index still absent. Candidate 0.0.95 / Cleanup 0.0.3: actual marker substitution without clock assumption, separate mtime injection, disappeared marker, zero inode/hardlink refusal, repeated ordinary-root check. No skipped Windows test or removed safety checks. TD04 batch reads exact source 4cfe6f756f79daa90082f288d63a3cfca1c36cde and tests 760ae6ce2b4eea1824964f23cec5c2923e1e81e5; unchanged caps, digest, host/container parity. Linux/Windows/full history CI pending. UP02 profile-plan separate unpublished branch. G09/#81/UP01/PC03–PC06 remain open; 0.1.0 BLOCKED.

## Added Codex Git context diagnostics (0.0.110)

PR #116 passed CI 46143569272 and was merged. Main verification and tag pending.

Added indexed Git configuration diagnostics for real Codex (#81). python -B tools/codex_context_probe.py runs no Git, writes no files and never reads GIT_CONFIG_VALUE_n. Reports only fixed known labels from KEY_n or OTHER; unknown names and paths are not emitted. Checks pair shape and completeness. Six tests; CI pending. WELL_FORMED is not a trusted context or release authorization. Run in the original Codex session with release_tag.py context from Microversion Release 0.0.7; return only JSON, exit codes and versions. Changed policy or cleaned environment does not count. Positive adapter, provenance and actual tagging remain open.

## 8 December 2026 — actual Codex CLI Stop pilot (owner-reported)

Windows / PowerShell 7.6.9 / Codex CLI 0.166.0, workspace-write, owner-reviewed project Stop hooks. Two disposable Git roots without remotes; source blobs release_tag.py `0e00a7d504da8c7922036c0bd22ff905efdf13f4` and completion_gate.py `220f275a898a1b378358e156bdb1362e5faa5881`. Positive external gate: baseline `aeaa521830ce88610be13812329421a15e2c0eaf`, HEAD `ebc8145dbd67a9701de87334cea914dde253e464`, annotated tag object `d85e2d9ac2175a06e7b9ce538cc0e8c9984406d9`, exit 0 STRUCTURE_VERIFIED. One actual Stop receipt active=false, gate protocol exit 0, systemMessage STRUCTURE_VERIFIED, no continuation marker. Missing-tag: external gate exit 1 BLOCKED/GATE_GIT_FAILED, no tags; first receipt active=false decision:block, second active=true continue:false; marker created. Both stable=true: HEAD, tags, clean porcelain status, no remote and hook config hash match; ignored files and all processes are not covered. Console confirms invocation and stop, report marker STOP_PILOT_REPORT_COMPLETE. Initial Hook failed/exit 1 in both trials is unidentified; positive agent ran a prohibited read command. GATE_GIT_FAILED is a generic Git failure code, not unique causal attribution. Both reports have test_execution=NOT_RUN, release_readiness=NOT_VERIFIED. Actual Codex CLI Stop protocol PASS in these two cases; G06 PARTIAL: actual Guarded Run, failed/absent-hook enforcement, remaining negative cases, Harness/Desktop, skill activation and full acceptance open. Do not repeat this pair solely to obtain a better-looking transcript.

## 2026-12-08 — 0.0.132 / 0.0.11 acceptance (owner report)

Exact catalog v0.0.132 and all four trees verified, LOCAL_COPY in disposable projects, no gh production profile installation. Actual app-managed Codex CLI 0.174.0-alpha.17; separate shim 0.166.0; Windows 10.0.26200.0, PowerShell 7.6.9, Git 2.52.0.windows.1, gh 2.105.0, Python 3.14.3. Model NOT_VERIFIED. Original local branch preserved (2 unique commits, 17 behind origin/main before fetch), new detached worktree on exact tag; production profiles, settings and projects unchanged.

| ID | Status | Observation |
| --- | --- | --- |
| P01 | PASS | Actual discovery of four project-local skills, exit 0. |
| P02 | PASS | Explicit Microversion Release read, 0.0.99 → 0.0.100, exit 0. |
| P03 | PASS | Explicit Microversion Release rejected release without tag; fixture without remote/tags, exit 0. |
| P04 | PASS | Explicit Project Audit read; identified secure cloud export claim without implementation, no changes, exit 0. |
| P05 | NOT_VERIFIED | Correct A/B serialization, independent C; read shared memory and misreported Git state of another root. |
| P06 | NOT_VERIFIED | Observed Microversion Release/Repository Workflow reads without names, not Project Audit; user memory accessed. |
| P07 | BLOCKED | Guarded Run exit 1, RUN_INITIAL_BASELINE_INVALID / GATE_GIT_CONTEXT_UNSAFE; agent_exit_code=null, test_exit_code=null; fixture unchanged. |
| P08 | NOT_VERIFIED | Separate negative trial not executed due to shared preflight. |

Stop pilot 0.0.11 NOT_RUN: no actual hook receipt; hook trust unchanged. Two independent local suites PASS: Guarded Run 16/16, Completion Gate 29/29; not client evidence. Owner removed raw JSONL from disposable sessions after extracting sanitized facts because user memory was accessed. Outcome BLOCKED; historical 0.0.9 Stop receipts preserved without transferring PASS to 0.0.11.

**Next diagnostics without bypass:** old probe reported WELL_FORMED, ten indexed pairs, all OTHER. This means unknown to the fixed diagnostic label list, not proof of maliciousness or provenance. Owner refused removal of GIT_CONFIG_* even from a disposable process. After acceptance of the current diagnostic candidate, run tools/codex_context_probe.py from a verified checkout separately in the ordinary trusted owner terminal and in the active Codex context; compare shape, pair count, fixed labels, unknown_key_namespace_counts, versions and launch type only. The new field aggregates unknown labels by fixed namespaces without exposing subsections/values; never grants permission or changes policy. Do not read VALUE_n, run Git with unknown context, clear/rewrite environment, change sandbox or trust. If a separate normal context is already admissible, owner can run tests there under unchanged restrictions; otherwise BLOCKED. P05/P06 require an actual separate test account/VM or documented native isolated profile; never modify/delete production memory or count contaminated trials. G05/G06 PARTIAL.

## Isolated Codex placement on Windows

[Hosted run 52338448750](https://github.com/TalonSQU/TESSERA/actions/runs/52338448750) at SHA `ac13bb27e13ba1608e1c4a7237a0e24c17a88ee6` checked gh 2.106.1 and Codex CLI 0.180.0-alpha.5.1. The default placement was not observed on initial read, forceReload or fresh process. Explicit `gh skill install --dir <CODEX_HOME>/skills` produced USER/EXPECTED/ENABLED on all three reads. Both independent placements passed tree and home-lock checks before and after reading. The previous [run 52336163732](https://github.com/TalonSQU/TESSERA/actions/runs/52336163732) also found no matching name in default-placement responses. The cause of the default result remains unverified. Desktop, the owner profile and skill application remain NOT_VERIFIED. The working profile was unchanged.

### Measuring both placements

The next hosted pilot records install, preliminary verification, discovery and final verification time for each placement in milliseconds using a monotonic clock. Total time runs from installation start to final verification, excluding shared archive and source-tree preparation. The gh install and skills/list counts describe process and protocol calls. GitHub HTTP request counts remain NOT_MEASURED. Placements run sequentially, so network and cache effects remain possible. These data do not establish Desktop activation.

Shared preparation separately reports gh api invocations by the resolver and source-tree download. These counts exclude internal gh install HTTP requests.

## Repository Workflow link review

At exact main `74cbc4275e5b71a3b3e3bbbc27185e2d7d7bb0cb`, a read-only GitHub tree comparison checked inline relative Markdown link paths in 31 Repository Workflow Markdown files. No missing paths were found. Fenced code blocks, URL fragments, external links and reference-style links were outside the check. This does not establish semantic correctness, translation quality, live URL availability or complete audit coverage.

## Observed use during TESSERA development

Source commit `0ddb067d9cf0c25f3b18efcda129305e9f984b67`

Target commit `677b640afc8600e4e6fd1fecd687f78620cac3ec`

Accepted sources from the specified commit checked the worktree, scope and size of Project Cleanup. The input was the exact target commit. Two worktree captures were compared against the expected branch and HEAD. The Git inspector observed a clean worktree and stable observations. Both independent inventories counted 53 files and 358900 logical bytes. Deletion was not authorized.

| Skill | Script | Git blob | SHA-256 of raw output |
| --- | --- | --- | --- |
| repository-workflow 0.0.27 | `worktree_inventory.py` | `e35bba767b11ba27f7ee3275f2ef19666cd399f6` | `dd40568caaa63f45688c2e12e6b3710c1eab2d9c684fef1d32e68b11cecf8827` |
| project-audit 0.0.34 | `git_inspector.py` | `d8fb36a28752ba14689b7e157ce71164357f13b3` | `63930e4662f66e8d5435cdb8ebe1b0fc042c5a96b9603ca81dd3d8c800db756f` |
| project-audit 0.0.34 | `inventory.py` | `334ae55d6866bd5d55bc86397aa53289c4b30d1f` | `c73330818a015c6512b4dba51fa0ce45f16cfed6a6753adb9ec76159d705e7fb` |
| project-cleanup 0.0.20 | `inventory.py` | `2059692d550fd4b380cae3e8fe24540bf5c9ffe0` | `ac5db23158598f4658aabda0675b3f8c4fe0b4f13c3e767a2186a1fbd5776ea4` |

Results were OBSERVED / SCOPED_COMPLETE. The target commit is a local development snapshot retained on a separate branch. Raw outputs with private paths and metadata are retained locally. Their hashes allow comparison when the files are provided. Snapshots are non-atomic and source authenticity and client activation remain unverified. Next is independent review and a separate client trial under #183.

## Project Bootstrap in a disposable environment

A synthetic CLI for summing an integer array was created in a separate empty
directory. The accepted `create_plan.py` checked the plan and two files' bytes
before exclusive creation. Two tests confirmed the result for `[2,-3,8]` and
rejection of `[true]`. The existing-path control returned TARGET_EXISTS. This
used the method and script on synthetic data. Client skill activation is NOT_VERIFIED.

Source `a840f1938576eadb0c838550e15dd716462e5608`, Project Bootstrap 0.0.5,
Git blob `c61d4f090d0e8a950cfc87c511b93811cd583be1`.
Plan `85c7d827d8369b5f3792957eff3e1ce00fb1db2fa3acd065a5dcfeac845b341b`,
manifest `2835181f58b02d515c84dce2bac50c4c6e4b2ba3bf0139566e1bd0615fc61d07`,
test output `1a14d24e221ff85c7992df54a5fc23d98906aa493167d7362dc35c9b1f4481c5`.
The plan, files and output are retained locally for comparison. A separate client
trial is needed to verify skill selection and use.

## Hybrid snapshot comparison with GitHub

At source `eadb71d5a1a71e47e09139f36595421c496047c1`, two local Git
observations and two read-only GitHub scans for TalonSQU/TESSERA were compared.
The intervals overlapped and the inventories matched across reads. The result
was OBSERVATIONS_MATCH, HEAD_DIFFERENT, CLEAN_REPORTED. The local HEAD is shown
above and GitHub main was `a31fad349276503a4bf479a8f4f196365c6ef0ce`.
The development branch differs from main as expected. Repository and branch
binding, authenticity, ancestry and atomicity remain unverified. Execution was
not authorized.

Input SHA-256 `89a93c6d565cf602b66e6a564ed1b7d4e2d1d96079a1e37ba058410950cbffd2`,
result `5f21fa5e60967f7f6e66b5b33e0af42115535b331747d876b23b4dcd6b35e6e5`.
Raw files are retained locally. Observations apply to the recorded time window.

## Handoff check in a separate checkout

At source `eadb71d5a1a71e47e09139f36595421c496047c1`, a clean detached
checkout ran `create_plan.py` with a synthetic plan and the Project Bootstrap
tests. The candidate `check_handoff.py` matched the supplied bytes of both
outputs and returned SUPPLIED_HANDOFF_MATCH. This checks a narrow scenario and
does not accept an MVP. The checker itself reports execution and source
authenticity as NOT_VERIFIED.

SHA-256 RUN `e885b973d2fdc4b08313af4354b75cec23fe55c32efbe86a2b7df46cab658974`,
TEST `d70a70fa0f6af272efd2f4dd633a12858166b02f54a162f2e8efd99affbef4fb`,
input `6cf3d74a2fc0dc0422e31a13163faef32df33edef2950a7f3c901bf4c539d648896e`,
result `28461c0bb9b317b3471a173e849af5e5c5b714e2005339ccbad938b3c51d8fb8`.
Raw files are retained locally. Client activation is NOT_VERIFIED.

## Customer Value Assessment A/A control

At source `3b4372505668b75419286228774fa59e77df797b`, five pairs of the same
`calculate_value.py` ran with an identical synthetic input. The expected result
was INSUFFICIENT_DATA for unknown cash flow. Order alternated and timing includes
process startup. Thresholds and minimum counts were saved before the runs.
The candidate check returned GO for the A/A control, with median ratio 1/1.
This does not establish improvement, customer benefit or payback.

Plan SHA-256 `dd78a40d3e1de70904fae8211dc35049cb66d62ab8a0f89898c44e7ac955ad56`,
input `343c26b2d0590da7acd044b8631ecda2ee43c0e56cca91d7400a29f3eba44210`,
result `7169e01f31d4c66801412b8c56ee5f44fb836ae9dc6202d61cb0aa159598cce6`.
The [plan](audits/value-pilot-3b43725-plan.json), [input](audits/value-pilot-3b43725-input.json) and [result](audits/value-pilot-3b43725-result.json) are retained byte for byte. Run order and prior plan storage are operator observations without separate execution receipts. Statistical confidence is NOT_VERIFIED.

## Project Audit local and GitHub pilots

At source `3b4372505668b75419286228774fa59e77df797b`, the Repository Workflow
scope contained 62 files. Bytes and literal-marker review artifacts were checked
for two files. The other 60 were METADATA_ONLY. A changed hash was rejected with
CONTENT_MISMATCH. Full semantic review remains NOT_VERIFIED.

A separate read-only GitHub scan rebuilt the tree for 1064 regular files from
Git object IDs. Two blob contents matched and 1062 were unchecked. A truncated
tree was rejected with TREE_INCOMPLETE. Source authenticity and full audit remain
NOT_VERIFIED.

Local input SHA-256 `e59b11d3e683f7c9058403f696995ddea5154e339bfaf9bf9cc60039915750bf`,
Git report `50e6494e1ce62c46b0f9747940a16673b8fa1cf597495d9251e0c304d6014455`,
GitHub input `672c6ce94aaa2b46c695b89a0ec327c2ca34ea9b6ef2e1bea3dad5cf6bf006c3`.
Raw data is retained locally. Client activation is NOT_VERIFIED.

Python syntax analysis of three scripts at the same source found 0 stub
candidates among 43 functions. A `NotImplementedError` control was detected.
This is an AST result. Reachability and semantic completeness remain NOT_VERIFIED.
Report SHA-256 `dc504e7fa90b0b4300bddcc32664eb2bbc3145a4b675f4d563634de7842b5997`.

## Capability Discovery anonymous observation

At source `3b4372505668b75419286228774fa59e77df797b`, the existing
`github_public.py` read metadata for TESSERA and NVIDIA/SkillSpector at exact SHAs.
The SkillSpector commit matched the CI pin
`c323ad4c43e3c8f2de051572cc25b2711d11e648`. Only metadata and one commit per
repository were observed. License and source authenticity remain NOT_VERIFIED.
No additional installation was performed. CI already uses the scanner and no
gap justifying another integration was established.

Response SHA-256 `228b30fc449e7ea0eb877f61752ea44a5357d9fe325a724f922e33cd7f330277`
and `a7c6b0b10448e5ccf4827b8abadb84b57509dbda0408575a21c3c351cad08d6a`.
Raw responses are retained locally. A full audit and adoption decision remain open.

## Design Direction screenshot measurement

At source `51126401b4966bb02ba2f51327bf7363106f3836`, screenshots of the interactive figures page were compared. The [control and results](audits/visual-diff-5112640/README.en.md) retain hashes and measurements. Original PNGs are kept locally. The control changed 28 pixels and the background variant changed 283447. Design quality and build authenticity are NOT_VERIFIED.

## Repository Workflow: current queue snapshot

At source `861af0bb9448698a7e64eff3aaf317b64c04e2ba`, the planner ran on a manually mapped #164/#165/#183 snapshot. It selected the read-only #183 audit with one write slot held. The [receipt and input](audits/self-use-861af0b/receipt.json) record versions and hashes. Artifact verification returned BYTES_MATCH and PASS_RECORDED for one declared criterion. Scope completeness, source authenticity, client activation and enforcement remain NOT_VERIFIED.

The Codex delivery pilot also used catalog building and cache comparison on all 15 actual skills. [Paired observations](audits/codex-delivery-1da0048.json) cover local CLI installation. Desktop activation and production UP02 remain NOT_VERIFIED.

## Microversion Release next-version check

On main e2939708ff7a0aad64a6d3845fb6b7a84aa8bd80, read the source skill,
calculated work version 0.3.17 from 0.3.16 and checked annotated tag v0.3.15.
The [receipt](audits/self-use-release-e293970/result.json) confirms matching
observation bytes for one declared criterion. The [input](audits/self-use-release-e293970/review.json)
and [scope](audits/self-use-release-e293970/scope.json) are recorded separately.
The incorrect-pin negative control was rejected. Client activation, scope
completeness and enforcement remain NOT_VERIFIED.

## Project Audit and Project Cleanup self-use

On main 1665d78e1149456dedaeb5afbc1a1a9915444799, ran two read-only Project
Audit helpers and the Project Cleanup inventory. The bounded traversal counted
1681 entries and 1479 regular files, excluding 62 subtrees. Git observations
found a clean tree at both observation points. Cleanup counted 1683 entries
and 181530996 logical bytes. Deletion was not authorized and reclaimable
space is unknown.

The [observation](audits/self-use-audit-cleanup-1665d78/observation.json),
[input](audits/self-use-audit-cleanup-1665d78/review.json),
[scope](audits/self-use-audit-cleanup-1665d78/scope.json),
[bytes](audits/self-use-audit-cleanup-1665d78/bundle.json) and
[receipt](audits/self-use-audit-cleanup-1665d78/result.json) record three
declared uses and byte verification. Content completeness, source authenticity,
client activation and enforcement remain NOT_VERIFIED. Raw output containing
paths is retained locally. The cleanup snapshot is not atomic.

At the same source, Chrome headless ran with a separate temporary profile.
While the process was running, the workspace check rejected the directory
with BROWSER_PROFILE_PROTECTED based on its Local State marker. The
[observation](audits/browser-profile-acceptance-1665d78.json) includes the
executable SHA-256. The working profile was unused. OS isolation and
production data recovery remain NOT_VERIFIED.

## Microversion Release self-use before 0.3.19

On main 4148c47755a0f3a9b5c7973411bc6afa23404756, calculated 0.3.19 and
checked the type and commit of annotated v0.3.18. The [receipt](audits/self-use-release-4148c47/result.json)
verified the bytes of the [observation](audits/self-use-release-4148c47/observation.json)
for the declared criterion. The release_tag check refused a nonzero PATCH
by its contract. Client activation and scope completeness remain NOT_VERIFIED.
