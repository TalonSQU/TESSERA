# TESSERA and Codex — installation and update research

[Русский — оригинал](CODEX_INSTALL_RESEARCH.md) | **English — translation**

Implementation issue [#280](https://github.com/TalonSQU/TESSERA/issues/280) (P1), dependent on [#159](https://github.com/TalonSQU/TESSERA/issues/159) (P0).

Checked on 26 December 2026. This report covers TESSERA distribution, updates, recovery and actual skill selection in Codex. The audit did not change the working profile or repository.

## Summary

The intended user interface is “Install TESSERA”, “Update TESSERA” and “Check TESSERA”. UP02 already contains much of the engineering work. Safe production updates of an existing profile are still unaccepted. Complete UP02 and add a thin interface over the existing components. Pilot native Codex Plugin distribution separately. It could simplify installation, but migration and recovery need client evidence.

The published ZIP was reproduced on Windows from an LF checkout and its signed provenance attestation was verified. This offers a practical way to reduce GitHub requests. A complete production updater using this transport remains unverified.

## 1. Scope

- [TESSERA](https://github.com/TalonSQU/TESSERA), commit [34b9f37379c1c29cff0a42cac22435e5835e9ee2](https://github.com/TalonSQU/TESSERA/commit/34b9f37379c1c29cff0a42cac22435e5835e9ee2), [v0.2.0](https://github.com/TalonSQU/TESSERA/releases/tag/v0.2.0).
- The local main was clean and matched the GitHub API. Other worktrees were preserved. No open PRs were returned at the time of the check. [#159](https://github.com/TalonSQU/TESSERA/issues/159) remains open.
- The audit examined installation, catalog resolution, staging, planning, transactions, migration, lockfiles, journals, rollback, packaging, routing and related tests. Other areas were covered by general checks and CI. A line-by-line review of every repository file is not claimed.
- Sources include OpenAI and GitHub CLI documentation and source, Agent Skills, Vercel Skills, GitHub attestations, TUF, Windows and Python documentation. Mutable pages reflect the observation date.

## 2. Current approaches

| Approach | Benefit | Limitation | Decision |
|---|---|---|---|
| Codex Plugin and Git marketplace | One package and native marketplace refresh | Codex owns the cache and lifecycle; migration and rollback need testing | Pilot |
| Verified release ZIP | One package, local manifest verification and offline use | Trust, freshness and exact pins need separate checks | Preferred transport after pilot |
| UP02 and thin CLI | Selected-skill control, local edits, journal and rollback | Production write authorization and client acceptance remain open | Main path for existing standalone skills |
| GitHub CLI skills | Targeted pinned installation and diagnostics | Updates skip pins; unpinning changes the trust model; install writes metadata | Auxiliary |
| Vercel Skills | Declarative lockfile, frozen restore, dry-run and JSON status | Additional manager and ownership rules; restore can replace differing trees | Adapt ideas without adding a dependency |
| TUF | Signed versioned and expiring metadata protects against rollback and freeze | Key management and infrastructure cost | Revisit for multiple sources or stronger threat requirements |

### Codex Plugin

OpenAI supports multiple skills in a plugin and Git marketplace ref or SHA selectors. The installed CLI reported 0.166.0 and exposed `plugin add` and `plugin marketplace upgrade`. No TESSERA plugin was installed or updated in this audit.

Marketplace refresh and plugin installation are distinct operations. Local plugins use a Codex cache and the desktop documentation describes restarting after changing a local source. Reports [#36540](https://github.com/openai/codex/issues/36540), [#66711](https://github.com/openai/codex/issues/66711) and [#29994](https://github.com/openai/codex/issues/29994) describe specific cache, hook and clone issues. Their applicability to the installed Windows client is unverified.

Workspace marketplace sync is an administrator feature. Its daily checks do not imply automatic updates of personal standalone skills. [OpenAI packaging](https://developers.openai.com/plugins/build/plugins) · [Workspace sync](https://learn.chatgpt.com/docs/enterprise/plugin-management) · [OpenAI example](https://github.com/openai/community-plugins).

### Lockfile and restore

Vercel documents `check --json`, lockfile restore, frozen sync and fetching by recorded commit. Older entries without a commit are less reproducible. Its documentation notes a version-specific frozen-sync defect. A desired-state manifest and machine-readable statuses are useful for TESSERA. [Vercel commands](https://github.com/vercel-labs/skills/blob/main/docs/commands.md) · [Reconciliation discussion](https://github.com/vercel-labs/skills/issues/2560).

GitHub CLI uses tracking metadata. Its update skips pinned skills; unpinning all skills is inappropriate for TESSERA. The v2.106.1 installer calls `RecordInstall` after installing a skill. Staging can therefore affect the shared lockfile. [Install](https://cli.github.com/manual/gh_skill_install) · [Update](https://cli.github.com/manual/gh_skill_update) · [Installer source](https://github.com/cli/cli/blob/v2.106.1/internal/skills/installer/installer.go).

### Trust and security

Signatures and immutable releases establish the origin of specific bytes; they do not establish that instructions are safe. Vercel's 21 December 2026 bulletin describes malicious skill copies targeting Windows credentials, including examples missed by scans. Names and popularity are insufficient. Check the exact source and SHA, review changes and retain the prior version. [Vercel bulletin](https://vercel.com/kb/bulletin/security-bulletin-malicious-agent-skills-listed-on-skills-sh) · [JFrog research](https://research.jfrog.com/post/leaderboardcoup-skills-sh-campaign-windows-infostealer/).

TUF addresses freeze and rollback attacks. For one source, start with signed GitHub artifacts and explicit downgrade prevention, without claiming full TUF protection. [TUF](https://theupdateframework.io/docs/overview/) · [Immutable releases](https://docs.github.com/en/code-security/concepts/supply-chain-security/immutable-releases).

## 3. Implementation audit

| Area | Observed state | Conclusion |
|---|---|---|
| Catalog | `CATALOG.json` records versions and independent refs; `catalog_index.py` checks tags, commits and Git trees | Implemented; network and moving refs remain risks |
| Acquisition | `catalog_raw.py` verifies Git blobs and trees in staging | Bounded acquisition without profile writes |
| Install | `install_codex.py` creates missing runtime directories and blocks differing existing ones | Fresh install only |
| Router | `tools/integrations/codex/tessera/SKILL.md` describes selection and installation | Client application needs separate verification |
| Plan | `profile_plan.py` compares selected trees and baselines | Planning grants no write authority |
| Inventory | `profile_update_inspect.py` checks gh metadata and lockfile | Blocks when evidence is missing |
| Migration | `profile_migration.py` models historical and mixed versions | Production apply remains unimplemented |
| Transactions | `profile_transaction.py` and batch, move, journal and rollback modules coordinate files and locks | Libraries require trusted exclusive roots |
| Concurrency | `profile_exclusion_fixture.py` tests cooperating Windows processes | Noncooperating writers can still write |
| ZIP | `catalog_package_policy.py` specifies runtime files | v0.2.0 includes transaction libraries but excludes `profile_update_inspect.py` and `profile_migration.py` |
| Plugin | No Codex plugin or marketplace manifest was found in the checked Git tree | Packaging and pilot needed |

### Findings

**P0 — Existing-profile updates are not ready.** Migration returns `MIGRATION_APPLY_NOT_IMPLEMENTED` and `apply_authorized=false`. Transaction libraries do not independently establish trust, authorization or exclusive access. [#159](https://github.com/TalonSQU/TESSERA/issues/159) tracks the gap.

**P1 — Installation paths disagree on metadata.** The local installer copies runtime files without gh tracking or a lockfile; the inventory expects these. In a disposable profile, installing `project-audit` succeeded and `inspect_one` returned `BLOCKED / UPDATE_HEADER`. Support independently proven manual installs or explain the safe refusal.

**P1 — Reproducibility depends on checkout bytes.** Windows CRLF produced SHA-256 `ccfd471956d4ae1eff2898e20e902f4bcaa85c400860278bf2ab4ab2b8775494`. LF produced `7f58533faddf5bd9c2b2bb0fdc258077c9a2a1b49a4811e7a469bed3d9525c94`, matching the published asset. Thirty ZIP entries differed only by line endings and the manifest differed as a consequence. The builder reads working-tree bytes. Build from exact Git blobs or enforce and verify canonical bytes.

**P1 — Network resolution is sensitive to failures.** The resolver checks each pin and rechecks refs. Two earlier attempts in this investigation's context failed at different API endpoints. One current asset download failed with helper code 21; later verification succeeded. No general failure rate was measured. Evaluate a verified ZIP transport.

**P1 — Locking is cooperative.** The Windows fixture demonstrates both exclusion between cooperating executors and a write by a noncooperating process. Identity checks reduce risk without eliminating arbitrary writer races. Require a proven coordination strategy or refuse. [MoveFileEx](https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-movefileexw) requires directory moves on one drive. Two renames do not form one atomic transaction.

**P2 — Router conflicts block fresh installs.** The installer always includes the router; a differing router blocks the group even if a selected skill is absent. Separate router handling from adding missing skills while retaining explicit per-item conflict reporting.

**P2 — Client evidence is incomplete.** File presence and tests cannot establish automatic selection. Test positive, negative and ambiguous requests on Codex Desktop, including standalone/plugin duplicates and actual instruction application. [OpenAI skill loading](https://developers.openai.com/plugins/concepts/skills).

## 4. Evidence

- Windows, Python 3.14.11, isolated local copy of the exact SHA. The source checkout stayed clean.
- Full Python unittest: **1672 tests, 9 skipped**, successful on the clean-environment run. The first run failed because inherited `GIT_*` variables conflicted with fixture safety checks. Only the child process environment was cleaned. Skips were Linux/POSIX-specific.
- Profile tests: **329, one skipped**. All 13 skill test suites: **900, 10 skipped**, successful. Skill, public-path, translation and version checks passed.
- [Hosted CI](https://github.com/TalonSQU/TESSERA/actions/runs/51353567808) succeeded for the exact SHA, including `windows_skill_checks`. The [signing](https://github.com/TalonSQU/TESSERA/actions/runs/51359080448) and [release](https://github.com/TalonSQU/TESSERA/actions/runs/51353567875) workflows also succeeded.
- The LF ZIP was 1,624,156 bytes with SHA-256 `7f58533faddf5bd9c2b2bb0fdc258077c9a2a1b49a4811e7a469bed3d9525c94`. Internal manifest verification passed. The GitHub API reported an immutable release. `gh release verify-asset` verified the locally reproduced file against release attestation. `gh attestation verify` returned one verified attestation with expected repository, workflow, source digest and ref, denying self-hosted runners.
- Production profile writes, Codex Plugin migration, power loss and arbitrary external writers were not tested. Fixtures and hosted CI do not establish these properties.

## 5. Proposed interface and order

The proposed CLI exposes `status`, `install`, `update` and `rollback` with JSON results for the router. A request to update all selects only TESSERA skills. Preserve conflicting local trees, report reasons and refuse writes without sufficient evidence. Example counts in a user response must be computed at runtime.

1. **Complete #159.** Bind verified plans to the writer, support independently proven standalone installations, and test interruptions between file and lockfile moves, local changes, unrelated skills and competing processes.
2. **Add the thin CLI.** Reuse UP02. Start with read-only status and plan, then authorized apply and rollback. A checksum in an untrusted JSON receipt grants no write authority.
3. **Simplify transport.** Verify release and provenance attestations, manifest, archive boundaries and exact independent pins. Check freshness and downgrade separately. Measure time and request counts against the resolver on identical cases.
4. **Pilot Codex Plugin.** Pin the marketplace SHA and test install, update, restart, duplicate names and rollback in an isolated profile. Retain the old installation until the new path is accepted.
5. **Verify selection.** Measure discovery, selection and application in the real client with positive and negative controls. Record client version and inputs.
6. **Optional checks.** Add a manual update check and metadata cache after acceptance. Periodic requests or automatic writes require explicit configuration.

## 6. Acceptance

- Empty and mixed profiles, repeat no-op, local edits, foreign name collisions, missing metadata and old sources.
- Interruptions before and after each move and journal write, recovery, and refusal after post-interruption edits.
- Windows and Linux evidence separated; unrelated skills and backups preserved; no unauthorized downgrade.
- Trusted ZIP origin, exact pins, path traversal and link rejection, bounded sizes.
- Real Codex Desktop discovery and application, negative controls and no duplicate skills during plugin migration.

## 7. Remaining uncertainty

Production CLI and recovery are unaccepted. ZIP speed and request savings are unmeasured. Codex Plugin behavior on this Windows client, power-loss durability and arbitrary external writer exclusion remain NOT_VERIFIED. No production profile or Codex configuration was changed.

## 8. Source map

- [Resolver](https://github.com/TalonSQU/TESSERA/blob/v0.2.0/tools/catalog_index.py#L443)
- [Installer](https://github.com/TalonSQU/TESSERA/blob/v0.2.0/tools/install_codex.py#L87)
- [Inventory](https://github.com/TalonSQU/TESSERA/blob/v0.2.0/tools/profile_update_inspect.py#L85)
- [Planner](https://github.com/TalonSQU/TESSERA/blob/v0.2.0/tools/profile_plan.py#L223)
- [Transactions](https://github.com/TalonSQU/TESSERA/blob/v0.2.0/tools/profile_transaction.py#L121)
- [Migration](https://github.com/TalonSQU/TESSERA/blob/v0.2.0/tools/profile_migration.py#L336)
- [Exclusion fixture](https://github.com/TalonSQU/TESSERA/blob/v0.2.0/tools/profile_exclusion_fixture.py#L105)
- [ZIP policy](https://github.com/TalonSQU/TESSERA/blob/v0.2.0/tools/catalog_package_policy.py)
- [Working-tree byte reads](https://github.com/TalonSQU/TESSERA/blob/v0.2.0/tools/build_catalog_package.py#L123)
- [Attestation verification](https://cli.github.com/manual/gh_attestation_verify) · [Release verification](https://docs.github.com/en/code-security/how-tos/secure-your-supply-chain/secure-your-dependencies/verify-release-integrity)

## 9. Revisit conditions

For #280, the build now reads content from Git blobs at the exact commit. The regression reproduces a clean CRLF checkout and checks ZIP bytes. Signing, publication and native Codex pilot acceptance remain separate checks.

If the plugin pilot confirms updates, preservation and no duplicate selection, prefer it for new users. Existing standalone skills need a separate migration. Keep UP02 as the primary mechanism if the client cannot support version control and recovery. Measure benefits on identical scenarios.
