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

## Isolated Codex Plugin pilot

`tools/build_codex_plugin_pilot.py` prepares a local marketplace from a catalog ZIP. Supply the version, full commit SHA and archive SHA-256 from an independent trusted source. The manifest is verified against a snapshot of the same bytes. Verify release asset signatures and provenance separately using [TRUSTED_BUILD](TRUSTED_BUILD.en.md). The script does not install skills or change the Codex profile. It previews by default. `--apply` creates a new directory and refuses an existing one.

~~~powershell
python -B tools/build_codex_plugin_pilot.py --archive $archive --version $version --source-commit $commit --archive-sha256 $digest --output $newPilotDirectory
# After reviewing the plan:
python -B tools/build_codex_plugin_pilot.py --archive $archive --version $version --source-commit $commit --archive-sha256 $digest --output $newPilotDirectory --apply
~~~

Test `codex plugin marketplace add` and `codex plugin add tessera@tessera-pilot` only with a fresh `CODEX_HOME` and isolated home directory. Do not copy production auth or configuration. Preserve the test directory for diagnosis on failure.

Windows Codex CLI 0.166.0 was tested for local installation, repeated add, upgrade from 0.2.2 to 0.2.3 and return to 0.2.2. Each result was checked against 287 source files in the cache. A synthetic standalone edit survived. The ZIPs were locally built, with attestation NOT_VERIFIED. The CLI warned that it could not create PATH aliases under the temporary directory. Desktop discovery, selection and execution, duplicate discovery, HTTPS Git marketplace, interruptions and network cost remain NOT_VERIFIED. Restoring the local source from its saved copy was a test rollback, with production rollback awaiting acceptance.

The marketplace format follows [OpenAI documentation](https://developers.openai.com/plugins/build/plugins). The pilot uses a local source. A Git marketplace needs a separately published source with a verified SHA and fresh acceptance.

The Windows CLI negative control showed that repeated `plugin add` overwrites a synthetic local edit in the same-version plugin cache. The original copy was retained separately. Automatic cache updates remain unsuitable until local changes can be preserved.

Pilot source 0.2.2 was commit `6b6aec37f1df55bd78e8056313f65bc8f607cbb3`, ZIP SHA-256 `1827fe47c0f7c24ba7ba86312385d14abb3a9dc8ab92790f8483553082d6445d`; 0.2.3 was `f15dd194010b41932f1c5150c3e390762558b83c`, ZIP SHA-256 `88aeddca1df44195e0690dc2accce4960912c97ceb820631ec6b59ac192ab5b5`. The cache file set matched the source for both versions.

The published immutable [v0.2.0 Release](https://github.com/TalonSQU/TESSERA/releases/tag/v0.2.0) was checked separately. `gh release verify-asset` and `gh attestation verify` confirmed the specific ZIP, `build-attested-catalog.yml` workflow, `refs/tags/v0.2.0` ref and commit `34b9f37379c1c29cff0a42cac22435e5835e9ee2` with self-hosted runners denied. SHA-256 was `7f58533faddf5bd9c2b2bb0fdc258077c9a2a1b49a4811e7a469bed3d9525c94`. The pilot built from that ZIP was installed in a separate Windows CLI profile and 285 cache files matched byte for byte. The script does not itself verify signatures and reports them as NOT_VERIFIED.

Three preliminary fresh Windows installations took 262/255/244 ms for standalone and 228/209/202 ms for local marketplace registration and plugin add. Standalone includes an additional router, so the comparison does not establish an advantage for equal contents. Network requests were not measured.

A synthetic Git marketplace with a local `file:` source and SHA `01198fe16df0c95c88c8e0ca5f0f5e3891c5d42a` installed successfully. A nonexistent SHA was rejected. All 287 Windows files differed in bytes due to CRLF checkout and matched after line-ending normalization. The generated plugin `.gitattributes` fixed the mismatch. A repeat local Git pilot at SHA `d7b443ebecd31e53e1d671df40d0ba8ceefbfb80` matched all 288 files byte for byte. HTTPS remains a separate test.

### App-server discovery check

On Windows with Codex CLI 0.166.0, a separate app-server discovered a synthetic repository skill at its exact path. After a second skill was added, `skills/list` with `forceReload` returned both, as did a fresh process. Reproduce with `python -B tools/check_codex_discovery_pilot.py --codex <absolute-native-codex>` and a trusted native executable. The probe uses a temporary repository and CODEX_HOME without copying auth. It checks a separate process API without OS-level isolation. User scope, Desktop, skill selection and use, exclusivity, and production hot-swap remain NOT_VERIFIED. No production changes are authorized. #159, #280.

The optional --tessera-self-test also copied the public repository-workflow SKILL.md into the disposable repository. Windows CLI 0.166.0 discovered its exact repo path on initial load, reload and a fresh process. The Windows checkout file SHA-256 was 606355d2967a8fa20d88b404616570bcdeb9cfbc0235a553ed1366257cb783c6; source skill version 0.0.13 is present at 95533060f001a47f71f1b363e66e5ab30c281709. A same-name entry in another scope was also observed. Selection, execution and Desktop behavior remain unverified. Linux unit tests cover the copy and collision handling; native Linux app-server discovery was not run.

### Full catalog discovery check

Add `--catalog-self-test` to the app-server probe command to copy all catalog SKILL.md files into a temporary repository and check their exact paths on initial load, forced reload and a fresh process. The report includes the skill count, aggregate SHA-256 and same-name entries in other scopes. The command leaves the production profile unchanged.

On Windows with Codex CLI 0.166.0, revision `11a98f6ce9b332a50ea6d965d9c62409b9266d90` yielded 15 of 15 skills in all three checks. The Windows checkout aggregate SHA-256 was `ad8284aabaa62ff5f0cf838763cdad32319838b82658eebf702bf4c42dcb90c8`. Same-name entries in other scopes were present. Skill selection and use, exclusivity and Desktop remain NOT_VERIFIED.
### Automatic-use attempt

Two short Windows Codex CLI 0.166.0 sessions used a synthetic repository and a copy of repository-workflow. The branch inspection prompt did not name the skill. Sessions completed, but command launch returned exit code -1 with “registered Core launch requires an installed app”. Reading SKILL.md and applying the skill were not confirmed. AUTO_USE remains NOT_VERIFIED. Repeat with working native command launch and capture the exact skill path read. The working profile was unchanged.

After the fix, the first and fresh processes call skills/list without forceReload, followed by a forced reload. The repeated Windows CLI 0.166.0 pilot used CATALOG.json and skills from 7aca1376128fad868542451622b137a3c0785b2b and found 15/15 in all three checks. Tool changes are recorded in ec8b4dad61a625ca0da60fc1507ba8cc3b57d3cd. Aggregate SHA-256 was 966b12cbce997c220e991a7712bfd3459b1482387e537f0b7ce49a18832509d9. One CLI run returned PROBE_RUNTIME for an unknown reason; subsequent direct and CLI runs passed.

### Bounded process diagnostics

A repeated Windows probe encountered sharing violation 32 while removing the temporary directory after the app-server exited. In one observation a child `git.exe` was still running and the reader was waiting for the pipe to close. Cleanup retries for a bounded total of 28.7 seconds. The owner of the specific handle remains unconfirmed.

Windows intermittently failed to remove the temporary directory after the app-server exited. The probe retries cleanup on PermissionError with bounded delays and returns PROBE_CLEANUP if attempts are exhausted. Process launch and pipe writes have separate codes without system paths. The native catalog check passed 15/15 on initial load, forced reload and a fresh process after the fix. These observations do not establish Desktop skill selection.

The repeated native Windows check for commit `98d13dbf25c71cbe1a784f72a78558cd01ff183b` passed 15/15 on initial load, forced reload and a fresh process. The Git tree was `ce1f8b5d68569fcf3282de65be9c6bfd6e957965` and the skills tree was `eb5a6a0ffeb44289ed6e57695a478a9d82ed9490`. All 15 SKILL.md files matched Git byte for byte. The aggregate SHA-256 was `c129319727bca6cfc0cae612b81f6b7515df385c77035c691ca9cd62406b92e0`. Codex CLI 0.180.0-alpha.5.1 had binary SHA-256 `354298e06c4272b6e5413bfd0554bc8f35e7862bc0dabe432909948964751beb`. The probe used a temporary repository and process profile without OS-level isolation. User scope, Desktop, skill selection and use, and exclusivity remain unverified.

### User paths in a separate process

The `--user-scope-self-test` flag compares synthetic skills in two temporary locations. On Windows with Codex CLI 0.180.0-alpha.5.1, binary SHA-256 `354298e06c4272b6e5413bfd0554bc8f35e7862bc0dabe432909948964751beb`, `HOME/.agents/skills` was NOT_OBSERVED on initial load, reload and a fresh process. `CODEX_HOME/skills` was discovered at the exact path as enabled user scope in all three checks. The test used separate temporary HOME, USERPROFILE and CODEX_HOME without OS-level isolation. This observation does not establish behavior in the owner's profile or Desktop and does not authorize installation. Reproduce with `python -B tools/check_codex_discovery_pilot.py --codex <absolute-native-codex> --user-scope-self-test` and a trusted binary.

### Hosted gh and Codex pilot

The manually dispatched `codex-gh-discovery-pilot.yml` workflow targets a disposable Windows GitHub-hosted runner. It pins the official gh 2.106.1 and [Codex CLI 0.180.0-alpha.5.1](https://releases.openai.com/codex/releases/0.180.0-alpha.5.1/codex-package_SHA256SUMS) archives by SHA-256. It installs one published skill by exact tag into a temporary HOME, verifies its tree and lockfile, and queries app-server on initial load, forced reload and a fresh process. A synthetic CODEX_HOME control must be discovered. The report records separate results for the installed skill. No model requests are made. Among child processes, only gh receives the read-only token. Hosted execution remains unverified. The owner profile, Desktop and skill use remain NOT_VERIFIED. Environment redirection alone does not provide an isolation boundary on the owner's machine.

[Codex upstream tests](https://github.com/openai/codex/blob/main/codex-rs/app-server/tests/suite/v2/skills_list.rs) describe the app-server boundary. The [Work catalog report](https://github.com/openai/codex/issues/67832) is a user observation and does not replace client verification.

### Pilot source preservation check

`build_codex_plugin_pilot.py --check-existing` compares an existing **pilot source directory** with the verified ZIP and receipt. It only reads files and returns 0 for a match, 2 for differences, or 1 for invalid input. Changed, missing, extra and invalid entries prevent a match. Local file contents are excluded from the report. This is a read-time snapshot without atomicity guarantees. It does not check the Codex cache or authorize another `plugin add`. Cache, interruption and production-profile acceptance remain separate under #159/#280.

### Linux CLI catalog discovery, 30 December 2026

In the cloud Linux environment, Codex CLI 0.172.0-alpha.2 checked the catalog from `03624c9ce9d7961e45c5139e06f03e14ebe848a5` using `check_codex_discovery_pilot.py --catalog-self-test` with temporary HOME, CODEX_HOME and repository directories. All 15 skills were discovered on initial load, forceReload and a fresh process. The aggregate skill SHA-256 was `f967dc1433640a439e1740f0d148d610d1bfdf0a07c75cc383fa2fc891db5ed8` and the CLI SHA-256 was `b8c20a7af7f4608bd02dea61981fa42de10e49101ae19bfa9bff1ed6bc400ec0`. No same-name entries in other scopes were observed in this temporary profile. OS-level isolation, Desktop, skill selection and execution, and the working profile remain NOT_VERIFIED. No model requests or working-profile changes were made.
# Windows-hosted four-skill check

The manual `codex-gh-discovery-pilot.yml` workflow accepts `four_skills=true`. In a separate temporary HOME it installs four exact pins from catalog 0.1.4 into CODEX_HOME, checks the tree and lock before and after app-server requests, and checks each exact path at initial load, forceReload and in a fresh process. A missing skill fails the pilot. The run is restricted to Windows GitHub-hosted runners.

This scenario checks CLI discovery. Desktop, actual skill use, exclusivity and production update remain NOT_VERIFIED. The owner's working profile is not used. Verify the result with a separate workflow run at the exact SHA.

Hosted Windows [run 53163258569](https://github.com/TalonSQU/TESSERA/actions/runs/53163258569) for `5f09cf092b69d97f63e980ce01b214be0c7c0c54` passed all three checks for four exact pins from catalog v0.1.4. Installation took 25,315 ms and discovery 734 ms. The tool counted 166 gh api invocations. HTTP requests were unmeasured. Desktop and skill use remain NOT_VERIFIED.

### Plugin cache check

`--check-cache` compares an explicitly selected plugin directory with files prepared from the exact commit's ZIP. Supply an independently confirmed version, commit SHA and archive SHA-256. Verify provenance and signatures separately using [TRUSTED_BUILD](TRUSTED_BUILD.md).

~~~powershell
python -B tools/build_codex_plugin_pilot.py --archive $archive --version $version --source-commit $commit --archive-sha256 $digest --check-cache $pluginCacheDirectory
~~~

Exit 0 means a match, 2 means differences, and 1 means invalid input. The check reads expected files only, rejects links and counts extra entries without reading their contents. It leaves the cache unchanged, does not locate the working profile and provides no atomic snapshot guarantee. Updates, recovery and Desktop use remain separate checks under #159/#280.

On Windows, a local ZIP for revision `e4819d3550100efcbdb0a51ec80bbed316004406` with SHA-256 `2f560e151484f3cc258a4d100b2a42e631fa51013f5d59685dbc510b9087562a` was reproducibly built from Git blobs. A synthetic copy of the complete plugin returned MATCH and an added control file returned DIFFERENT. This run did not verify ZIP provenance or a real Codex cache.

A separate Ubuntu build in WSL for the same commit produced the identical SHA-256 and size of 2,352,803 bytes. Reproducibility passed. Attestation was not performed.

### Local HTTPS Git marketplace

`tools/check_codex_https_marketplace.py` creates a synthetic Git marketplace on
loopback with a temporary test CA. Supply absolute paths to trusted native
Codex and OpenSSL executables and an existing private workspace. Git is required
on PATH.

~~~powershell
python -B tools/check_codex_https_marketplace.py --codex $codex --openssl $openssl --workspace $workspace
~~~

The check pins two Git commits, compares the full plugin cache against Git
blobs and tests restoration of the first version. The client must reject a
direct pin change, so the test removes and re-adds the marketplace registration.
This is a synthetic CLI route with a temporary CODEX_HOME. GitHub HTTPS,
release attestation, OS isolation and Codex Desktop remain NOT_VERIFIED.

Windows Codex CLI 0.180.0-alpha.5.1 with SHA-256
`fec77e622ad6f7f56da64dfc0cfc52adc0b5e2d86fe05c70460c2ec1c3d2c330`
matched both versions and the rollback. The client diagnostic confirmed the
pin-change refusal. The check rejects unrelated CLI errors.

The pilot measures each command with a monotonic clock and counts requests to
the local HTTPS server. In one run marketplace and plugin installation took
323.395 and 29.566 ms, update took 339.839 and 31.263 ms, and rollback took
331.753 and 31.551 ms. Each marketplace made two requests. Removal is measured
separately. This is one loopback observation. Comparison with UP02 and GitHub
network traffic remain NOT_VERIFIED.

## Paired local installation comparison

`tools/check_codex_delivery_pilot.py` builds and verifies a ZIP from a clean Git snapshot, then prepares a local marketplace from it. Each pair uses fresh temporary directories for the standalone installer from the ZIP and native `codex plugin add`. Order alternates. Timing includes installation processes; byte checks follow measurement. All shared skills are compared. Standalone also installs the router.

The [result](audits/codex-delivery-1da0048.json) for `1da004841888c7f92f0ffe0cf0a3f2c864d38669` and Codex CLI 0.166.0 contains three pairs and matching bytes for 15 skills. Medians describe one Windows machine. Network requests, update, rollback, Desktop and release authenticity remain NOT_VERIFIED. The working profile was not used.

To repeat, pass a clean trusted checkout with `--repo`, the native executable with `--codex`, its independently verified hash with `--codex-sha256`, and an existing private directory with `--workspace`. `--pairs` accepts 3–10. The command does not establish OS isolation.

## Published ZIP verification

On Windows, `gh release verify` and `gh release verify-asset` passed for `v0.3.2`.
The downloaded ZIP and a reproducible rebuild from
`e7c04b3cbdb7e81ed345b019500f81da247f9077` shared SHA-256
`a867011a105b2830faac14011ffc305725653ca93e9e172a278505901b21f8b2`.
The [receipt](audits/release-0.3.2-attestation.json) records verification of the
specific file. Profile migration and Desktop activation remain unverified.
## Published release pilot

On Windows, repeated paired installation using the content of release v0.3.2.
The rebuild SHA-256 matched the [verified ZIP](audits/release-0.3.2-attestation.json).
[Three pairs](audits/codex-delivery-release-0.3.2.json) yielded medians of
399.292 ms for standalone and 125.975 ms for the local plugin. Bytes matched
for 15 skills. This is one CLI on one machine. GitHub marketplace, Desktop
and production UP02 remain NOT_VERIFIED.

## Installed user-scope observation

With explicit `--allow-user-scope`, `tools/check_codex_installed_discovery.py`
requests `skills/list` from Codex CLI after checking an independently verified
SHA-256. Pass `--codex <absolute-executable> --codex-sha256 <verified-sha256>`.
The tool checks names and exact user `.agents/skills` paths on the first read,
forced reload and a fresh process. `CODEX_HOME` and application data are
temporary, while discovery uses the user's home. This provides no OS isolation.
The tool requests no installation or skill execution.

The [Windows observation](audits/codex-user-discovery-745809f.json) recorded
16 of 16 names in all three checks. Existing copy contents and release
equivalence were not compared. Desktop activation, skill execution and
production migration remain NOT_VERIFIED.
