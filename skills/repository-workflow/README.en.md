# Repository Workflow

[Русский — оригинал](README.md) | **English — translation**

**Source version: [0.0.26](VERSION).** Catalog 0.1.0 boundary: manual planning and verifiable guidance for local Git and GitHub. Start with [SKILL.md](SKILL.md) or [English translation](references/SKILL.en.md); [workflow](references/WORKFLOW.en.md), [tasks](references/TASKS.en.md), [CI](references/CI.en.md), [debt](references/DEBT.en.md), [acceptance](references/ACCEPTANCE.en.md), [roadmap](references/ROADMAP.en.md). Planner is not an executor or lock; new version requires CI and annotated tag.

The optional Python planner operates only on an explicitly supplied snapshot. Windows 11 / Python 3.14.3: 17/17 tests. It does not establish evidence truth or block writes; actual agent evaluation remains NOT_VERIFIED. No paid APIs, external database or orchestration service is required.

From a trusted TESSERA checkout: `python core/release_preflight.py --repo . --skill repository-workflow --version 0.0.7 --config release-checks-repository-workflow.json --plan`. Planning runs no commands and creates no tag.

Optional [Worktree Inventory](references/WORKTREE_INVENTORY.en.md) candidate compares two supplied binary captures, invokes no Git and deletes no branches. 21/21 isolated Linux tests (Git 2.47.3), including an actual disposable Git fixture. Full CI and Windows for the new module are open.

[ScopeAnchor — Task Contract](references/TASK_CONTRACT.en.md) — optional offline helper, template, structural check and compilation for an explicit handoff. 27/27 focused Linux tests; full CI/native pending. No proof of semantics, authority or execution.

[Version Boundary Coverage](references/COVERAGE_PROFILE.en.md) — optional supplied-profile and receipt comparison across versions; no runtime or equivalence proof; CI pending.

Portable continuation: `python scripts/plan_tasks.py --tasks snapshot.json --cycle --research-stream research` (explicit stream if present). The skill includes the same write-budget algorithm as the catalog adapter. See [TASKS](references/TASKS.en.md); no network or automatic execution.

Canonical GitHub snapshot: `python -B scripts/task_snapshot.py --input capture.json` reconciles two supplied issue/PR projections and reuses the existing planner. See [TASKS](references/TASKS.en.md); no automatic collection, authority or execution.

[PR check observation](references/CHECK_OBSERVATION.en.md) classifies supplied check runs without authorizing merge.

[Read-only PR check collection](references/CHECK_OBSERVATION.en.md) uses the existing gh transport and rechecks PR metadata.

[Task check binding](references/CHECK_OBSERVATION.en.md) conservatively incorporates supplied PR checks.
