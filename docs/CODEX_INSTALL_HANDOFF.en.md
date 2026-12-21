# Installing TESSERA in Codex — handoff

[Русский — оригинал](CODEX_INSTALL_HANDOFF.md) | [General roadmap](ROADMAP.en.md)

The owner has resumed this direction. The historical snapshot below dates to 2026-12-20 UTC. Recheck versions, branches, CI and profile state. Candidate 0.1.91 includes the prepared #251 pilot. Windows CI and native Codex activation require verification.

Snapshot as of 2026-12-20 UTC. Start the next session with this document, the current repository instructions and a fresh GitHub check. Branch, CI and profile information can change after the snapshot.

## Goal and boundaries

The user can ask to install all of TESSERA in Codex or select specific skills. Installation should be understandable, reproducible, verifiable and safe for an existing profile. During a task, the router recommends the smallest set of skills. Explicit user selection takes precedence. Client discovery and actual application are checked separately. Automatic selection depends on the client and task content, so it cannot be guaranteed.

Portable Agent Skills instructions and local scripts remain the primary workflow. A mandatory server, network service, global dependency installation or modification of the user's AGENTS.md is unnecessary. Network provenance verification is separate from the local installer. Profile changes require authorization to install or update. Checks must not expose secrets.

## Existing capabilities

- The main catalog at the snapshot is 0.1.84, commit `531e8eb0f20b231a77f8cc8aaf07598748333717`, tree `eefa9eadbf6a54ce749a0df48ee438d592a4ec76`. Check current main before acting.
- `tools/install_codex.py` previews a plan and creates missing directories with explicit `--apply`. It supports the user profile, a project root, a separate skills directory, selected skills, all skills or the router alone. Matching directories are skipped and differing directories are preserved as conflicts.
- The router lives in `tools/integrations/codex/tessera/`. It describes skill selection and installation on request. The router was discovered in the user profile. This is evidence for that profile, with no guarantee of selection for every task.
- `tools/catalog_index.py search` searches local identifiers and descriptions. It works offline and does not install skills. Ranking is lexical, and quality for ambiguous requests still needs evaluation.
- `UPDATE.md` describes a separate procedure for verifying pinned annotated tags and skill trees. Fresh installation does not replace the procedure for updating existing directories.
- At the historical snapshot PR #255 proposed expanded routing of installation requests. The PR is now merged and the candidate contains the installation instructions. Check current main and separately verify discovery and application in Codex.

## Evidence and limits

| Check | Result | Limit |
| --- | --- | --- |
| PR #256, catalog search | CI run 50688217422, attempt 3, passed; PR merged | Check the exact SHA on repetition |
| Main catalog 0.1.84 | Run 50692801621, attempt 1, failed | Source and two test shards passed, aggregate failed; release tag unconfirmed |
| CI network | Ref check failure, HTTP 403 and history observation mismatch were recorded | One request exhausted the primary quota. The cause of every network failure is unproven |
| Full local handoff check | 1617 tests, 9 skipped; skill tests, version, catalog, paths and 153 language pairs passed | Isolated synthetic Git snapshot with an identical tree; hosted CI is checked separately |
| Local search check | 6 focused tests passed | Real-task search quality and user value remain hypotheses |
| Router | Installed files matched the verified tree; client discovered the skill | Discovery does not prove application or absence of false activations |
| #255 proposal | 5 distribution tests and 6 search tests passed in an isolated copy | Candidate-only verification, without an accepted PR or full candidate CI |

Previous confirmed catalog 0.1.83: commit `5e71bc4cca49f9dbcadc29f2e00edbfcd1c1e220`, annotated tag object `1b5d28f40fdedc11713fbdda226fe4def76b8787`, CI run 50682342507, attempt 3 passed. Check current refs and tag data before use. Successful PR CI does not establish successful CI for a new main commit.

The 12-task user pilot has not run. Plan 4 positive, 4 negative and 4 ambiguous requests in temporary profiles. Compare time to correct application, selection, false activations and preservation of local edits. Target 4/4 positives, 0/4 false activations on negative controls and no overwrite. Review ambiguous cases manually. Revenue and demand have not been measured.

## Resume

1. Read repository instructions and apply `repository-workflow`. Read `microversion-release` before a verified version change and `project-audit` for an audit. Do not change memory or global settings without a request.
2. Check the local root, `git status --short --branch`, `git worktree list`, current main, open PRs, issues, CI and tags. Preserve uncommitted files and other worktrees. At the pause the local root was on dirty branch `docs/mcp-roadmap`; separate worktrees contained parallel work.
3. On this Windows host use `$HOME\\.codex\\network\\Codex-Network.ps1` for Git/gh network operations. If required authorization is unavailable, report the block and use the permitted GitHub connector for reads and authorized changes. Do not extract tokens or change the global proxy.
4. Compare current main, versions, open PRs and branches. Check active CI and ownership before changing refs. Never delete branches or worktrees without checking unique commits and files.
5. Check CI for the exact main commit. If quota failures or history observation mismatches recur, record the step, safe HTTP headers and ref changes. Repeat the full run after refs stabilize. Preserve checks and avoid treating network failure as a product defect. Create a tag only after the required full success for the exact commit and according to project rules.
6. Once state is verified, select one independent task below. For shared catalog changes update the version and bilingual changelog. Run checks, obtain CI for the exact SHA, merge through a protected PR and verify main. Do not automatically merge other owners' PRs.

## Roadmap

### P0 — confirm the baseline

Check #256, run 50692801621, current refs, annotated tags and #159. Resolve a reproducible CI failure or wait for external quota recovery. Acceptance requires full CI success for exact main, a tag pointing to that commit, matching skill trees and retained evidence. If verification remains unavailable, record PARTIAL with the reason.

### P1 — finish installation on request

PR #255 is merged. Check the current router and installer before making changes. Change only missing routing and tests. Cover whole-catalog requests, selected skills, project installation, lack of update authorization, matching and conflicting directories. Never overwrite conflicts. Acceptance requires focused and full tests, bilingual instructions, exact-SHA CI and a safe merge under project rules. Recheck the separate candidate before using it.

### P1 — verify real skill selection

After installation stabilizes, run the pilot above in temporary profiles. Record client version, skill inventory, prompts, selected instructions, elapsed time and negative controls. Check application on a real client separately from static discovery. If selection is unstable, improve descriptions and routing, then rerun affected cases. Avoid promising unconditional activation.

### P2 — update and rollback without data loss

Check #159 and the existing UP02 procedure. Reuse pinned-version verification, inventory and change planning. Before writing, compare content, check conflicts and verify the exact source. Prepare recovery and test it in a temporary profile, including user edits and interruption. Acceptance requires preservation of every local edit, predictable repeated runs, verified rollback and clear blocks for unsafe cases. Keep production writes disabled until separately accepted.

### P2 — limited observation adapter

PR #251 is merged. Check the pilot CI and its actual result for the exact SHA. Two earlier reads returned 23 issues and 5 PRs, dependent on repository state. Verify identity, page completeness, head SHA and duplicates. Planning used synthetic assignments, and real queue behavior and atomicity remain unverified. Verify native collection separately. Acceptance covers negative tests for identity, head drift, counts, duplicates and PR coverage, with read-only operation and no independent writes. Compare value with direct requests before expanding scope.

### P3 — search and maintenance

Evaluate search on real Russian and English tasks, common words and ambiguous queries. Preserve determinism, bounded results and the JSON interface. Fix observed ranking errors with narrow changes. Check #254, #257 and #258 with their owners as independent UI work. Leave their branches unchanged during installation work.

## Checks and examples

From the verified catalog root, preview the plan first.

```powershell
python -B tools/install_codex.py --user --all
python -B tools/install_codex.py --user --router-only
python -B tools/catalog_index.py search "аудит проекта" --limit 3
python -B tools/catalog_index.py search project-audit --limit 1 --json
```

For a project, pass `--project-root <path>`. Add `--apply` only after authorization and plan review. Do not run the installer from unverified main. Preserve conflicts and follow the separate update procedure. Verify files and repeat discovery in a fresh Codex session.

```powershell
python tools/validate_skills.py
python tools/check_public_paths.py
python tools/check_translations.py
python tools/check_repository_version.py
python -m unittest discover -s tests -v
python tools/run_skill_tests.py
```

Check current commands and limitations in README and CI. For failures record the command, SHA, platform, status and safe diagnostic message. Track network success, local tests and client evidence separately.

## Pause point

Refresh the state before continuing. Preserve other owners' branches and files. Refresh state first, then select the nearest unfinished item. Research details are in the research register, and decisions are tied to the acceptance criteria above.
