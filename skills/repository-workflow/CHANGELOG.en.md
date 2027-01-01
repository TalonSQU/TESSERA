# Repository Workflow changelog

[Русский — оригинал](CHANGELOG.md) | **English — translation**

## 0.0.28

- Added comparison of local and GitHub snapshots.

## 0.0.27

- Clarified current usage boundaries without a first-release label.

## 0.0.26

- Added bounded HTTP diagnostics for GitHub reads.

## 0.0.25

- Added commit status binding alongside PR checks.

## 0.0.24

- Added PR status collection and shared observation scope validation.

## 0.0.23

- Added supplied commit status classification without integration authority.

## 0.0.22

- Added FIX_CI recommendations for unambiguous completed failures.

## 0.0.21

- Bound PR checks to task snapshots without granting integration authority.

## 0.0.20

- Added PR check collection with repeated repository and SHA checks.

## 0.0.19

- Added PR check classification and replay of a pending CI snapshot.

## 0.0.18

- Added a live-snapshot planner pilot with synthetic assignments.

## 0.0.17

- Added an opt-in live gh observation pilot with explicit unverified outcomes.

## 0.0.16

- Added a read-only observation CLI, collection deadline and Windows pilot wiring.

## 0.0.15

- Rejected Unicode category C characters in declared write scopes.

## 0.0.14

- Clarified the purpose for bilingual search.

## 0.0.13

- Added deterministic coordination of research, audit, issues and synchronization with SHA and explicit grant checks. The planner does not execute actions.

## 0.0.12

- Read-only REST observation adapter, identity and page checks. Native transport and acceptance pending.

## 0.0.11 — Added task snapshot builder

- Repository Workflow 0.0.11: canonical snapshot of two normalized GitHub issue/PR observations, completeness, identity and drift checks, explicit task assignments, existing plan_cycle. 10/10 targeted Linux tests and actual bounded pilot with 23 issues + 1 PR; full CI pending. Not a network collector, lock or authorization. #162 #183.

## 0.0.10 — Added portable continuation cycle

- Reused the catalog write-budget algorithm. Optional --max-active and --cycle: review one candidate, resume failed CI, choose core/skill within held scopes and budget, research only when delivery cannot proceed. Stop rather than invent work. 10 skill methods and one root parity method prepared; CI pending. #162 #183.

## 0.0.9 — Added version boundary coverage

- VBC01: bounded stdin-only profile comparison; exact scope/version/commit/run/attempt, required stage/case IDs, contract and evidence digests, explicit blocking on omissions or nonpassing cases. 13 prepared test methods; CI and actual collector pending; no authority or execution proof. #183.

## 0.0.8 — Added origin URL diagnostics

- Separate configured/effective fetch URL observations, types, counts, rewrite detection and repeated observation. No URL disclosure, automatic changes or alternative transport authorization. Linux/Windows CI pending.

## 0.0.7 — Added ScopeAnchor task contract

- Optional offline CLI: template/check/compile, 11 ordered fields, bounded read, diagnostics without raw data, no file/decision writes or network calls. 27/27 Linux PASS, exact code, test and example blobs; structural validation, not task acceptance or authority. MIT, both copyrights retained. CI/tag/native pending. #212 #183.

## 0.0.6 — Clarified first release boundaries

- Updated source version and advisory mode without autonomous integration. Helper code unchanged; CI pending.

## 0.0.5 — Check GitHub and Git context before operations

- Added an optional read-only GitHub helper: exact HTTPS origin, expected author/committer, two independent live SHA observations, tracking-ref freshness, REST without a GraphQL dependency, optional PowerShell Git/Gh adapter, bounded pagination and safe JSON status. No automatic fetch/push/merge, configuration changes, alternate-route bypass or write authority.
- Fixed `Mode`/`CommandArgs` binding and separated PowerShell diagnostics by record type. Linux: 38/40 tests passed (two PowerShell tests skipped); owner Windows terminal: 40/40 and live SHA agreement through the selected helper. Actual Codex and CI acceptance remain separate. See [GITHUB_AGENT](references/GITHUB_AGENT.en.md).

## 0.0.4 — Avoid mutating process environment in tests

- Added a portable bilingual GitHub procedure for AI agents: connector or official `gh`, separate authentication checks, exact SHAs, least authority, safer Actions, and distinct reporting for local commit, push, PR, CI, merge and release.

The unsafe Git-context refusal test temporarily replaces the `os.environ` mapping and does not clear/restore the process environment with `patch.dict`. Worktree Inventory production code is unchanged. Windows suite: 41 tests, 1 skipped; Git initialization after the test passed in the original context.

## 0.0.3 — Reconcile worktree captures before debt closure

- Optional read-only Worktree Inventory: two binary captures, bounded parse, ref and SHA format, branch/head/detached counts, distinct file identities. STALE on mismatch, never authorizes deletion, authenticity/current occupancy NOT_VERIFIED.
- 21/21 isolated Linux tests PASS, actual Git fixture, unsafe Git context refused before mutation. Full CI/Windows and actual agents require acceptance.

- Windows regression: separate path/fstat ctime semantics, retain same-method identity checks, add three tests; 24/24 Linux PASS, renewed Windows CI required.

## 0.0.2 — Clarify planner scope

The planner normalizes Unicode scopes with casefold + NFC, rejects reserved Windows device names and duplicate JSON keys, and checks dependency cycles in O(V+E). Added regressions for Unicode conflicts, reserved paths, long chains and cycles. Windows 11 / Python 3.14.3: 17/17 PASS. The planner remains advisory over a snapshot and does not atomically reserve resources; actual agent use is NOT_VERIFIED.

## 0.0.1 — Initial candidate

- LOCAL/GITHUB profiles, independent work planning, safe integration, debt review, CI performance and optional local planner. Actual agent trials and independent release remain open.
