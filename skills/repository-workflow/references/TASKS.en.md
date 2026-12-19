# Tasks and dependencies

[Русский — оригинал](TASKS.md) | **English — translation**

Use one current task source: existing roadmap, local register or GitHub Issues with dependencies. Do not require a duplicate local Issues database. Build a helper snapshot from the source; it never changes the original register.

States: BACKLOG, READY, IN_PROGRESS, WAIT_DEPENDENCY, WAIT_CI, CI_FAILED, READY_TO_INTEGRATE, WAIT_RELEASE, WAIT_OWNER, BLOCKED, COMPLETE. COMPLETE requires real evidence and satisfied dependencies. Record goal, acceptance criteria, observation time, branch/PR/run and blocker in the main register. Old results do not carry over to changed SHAs.

## Optional local planner

```bash
python scripts/plan_tasks.py --tasks <task-snapshot.json>
```

Snapshot format:

```json
{"streams":["core","skill-a"],"tasks":[{"id":"T01","stream":"core","priority":"P0","status":"WAIT_CI","depends_on":[],"write_scope":["core"],"resources":[],"read_only":false,"evidence":[]},{"id":"S01","stream":"skill-a","priority":"P1","status":"READY","depends_on":[],"write_scope":["skills/skill-a"],"resources":[],"read_only":false,"evidence":[]}]}
```

Checks unique IDs, unknown/cyclic dependencies, COMPLETE without evidence references, overlapping declared scopes and resources (including nested paths, case-insensitive). Selects at most one ready task per stream in the given order; at equal priority CI_FAILED first. WAIT_CI and other holding states do not block independent work. Path `.` reserves the entire write scope. Empty scope is allowed only for explicitly read_only work. On NO_READY_WORK reconcile blockers and choose only justified research.

Limitation: the helper does not verify truth of evidence references, GitHub state, hidden dependencies, actual filesystem identities/symlinks, or atomically reserve resources. It is advisory over the supplied snapshot. Recheck freshness and agree on task ownership before acting.

### Portability clarification 0.0.2

Scopes use casefold + NFC; equivalent Unicode paths conservatively conflict. Reserved Windows device names (including extensions) and surrogate characters are rejected. The CLI rejects duplicate JSON keys. DAG validation visits each node and edge once (O(V+E), excluding other planning stages); a 1,000-task chain is covered. This does not compare filesystem identity: 8.3 aliases, hardlinks, junctions, symlinks and external processes require separate checks. Read-only does not reserve writes: coordinate source stability separately. Windows 11 / Python 3.14.3: 17/17 tests; actual agent use NOT_VERIFIED.

## Portable continuation cycle (0.0.10 candidate)

The write-budget algorithm previously available only in the catalog adapter is now in the skill. Legacy calls without flags retain their behavior. Optional `--max-active 2` limits proposed new writes including held tasks; `--cycle` recommends one next action (default max-active=2).

```bash
python scripts/plan_tasks.py --tasks snapshot.json --cycle --research-stream research
```

Use the existing task source and ordered streams (main project first, then components). Research stream is optional, must already exist and contain only read-only tasks. Review READY_TO_INTEGRATE with evidence and completed dependencies first (REVIEW_INTEGRATION is a read-only review, not merge). Next resume CI_FAILED, then choose the first independent READY task; no new write in a stream with a held write task. If no delivery action and a candidate lacks integration evidence/dependencies, RECONCILE; otherwise only an explicitly queued independent research question is eligible. No action -> stop and report blockers. The cycle budget covers only the single proposed action; nested plan is an advisory projection. Retained WAIT_CI/WAIT_OWNER/BLOCKED and other HELD writes count toward WIP, not just running commands.

Before acting, refresh exact source/refs/CI attempt, assignment, permission, scope and resources; review integration through [CI](CI.en.md), [GitHub Agent](GITHUB_AGENT.en.md), [Acceptance](ACCEPTANCE.en.md) and [Version Boundary Coverage](COVERAGE_PROFILE.en.md). No auto-merge, retries, branch creation, polling, task claiming, live state collection or background agent. After each action save a short checkpoint in the existing source and recompute from new observations. Do not retry on an unchanged snapshot solely because the planner recommends the same action. Local, GitHub-only and hybrid modes use the same snapshot; missing live information stays unknown. Research uses explicit open questions and the existing research register; review results independently before implementation.

## Canonical GitHub snapshot (optional)

```bash
python -B scripts/task_snapshot.py --input <normalized-capture.json> --max-active 2
```

The adapter supplies two independently obtained normalized read-only projections of open issues/PRs. One task source, no new database. Acquire data through a trusted transport, checking HTTP success, repository identity and each row's ownership. Native REST uses [Link pagination](https://docs.github.com/en/rest/using-the-rest-api/using-pagination-in-the-rest-api); for a connector without headers, use bounded sequential pages of 100 through an actual empty page, including it. Never treat a transport failure as a successful empty page. On unavailable, drifting, oversized or incomplete observations, STOP/reobserve. Do not retain tokens, bodies, private data or raw logs in the snapshot.

Input: exactly `schema_version: 1, first, second, streams, assignments, completed`. Each scan: `repository, repository_id, head_before, head_after, observed_at, open_count, issues, pulls`. HEAD is the selected trusted ref before and after reading; SHA-40, UTC seconds Z; open_count is GitHub open_issues_count, including PRs. issues/pulls are arrays of `{page, rows}` starting at 1, final page empty; at most 11 pages, 1000 rows and 2 MiB input. Common row fields: number, id, repository_id, state=open, updated_at; issues also kind=issue|pr, pulls head_sha/base_sha. Cross-check issues and PRs by number, not their different API IDs. Row ordering may differ; both normalized sets must match. Absence of drift does not prove atomicity, freshness, completeness beyond the observed projection or source authenticity.

assignments is exactly one explicit `{number, kind, task}` for each open item. task is the existing planner schema above; do not infer priority, state, authority, dependencies or scope from issue text, labels or assignees. An open item cannot be COMPLETE; an open PR holds a write (HELD, read_only=false). completed contains separately supplied COMPLETE tasks from the existing registry with evidence, not inferred from missing issues. The planner checks dependencies/cycles/budget; obtain GitHub dependencies from a reviewed contract, not Markdown mentions. Explicitly mark tasks outside this run BACKLOG and explain the policy without changing original issues. Declare a common git-refs resource where needed; the helper does not calculate actual path collisions or permissions.

Output: OBSERVATIONS_MATCH, SHA-256 of projection and snapshot, issue/pr counts, existing snapshot and plan_cycle result; exit 0 is not authority to act. BLOCKED/exit 2 on error. Supplied-data check only; source_authenticity, atomicity and policy_authority NOT_VERIFIED, execution_authorized=false. Reobserve state and permissions before any action. In the minimum version the caller adapter acquires data; CLI does not use the network. LOCAL retains the existing planner; HYBRID needs separate local Git reconciliation. Native collection and verification of CI, completed tasks and more complex decomposition remain separate acceptance under #162.

### REST adapter (candidate)

`github_observation.collect(get, repository, repository_id, branch)` collects one observation using caller-supplied trusted GitHub.com REST transport. Transport errors are not empty pages. `github_observation.collect_cli(repository, repository_id, branch, clock=None, timeout=30)` uses the **trusted** installed `gh` and its existing authentication; each response is bounded to 16 MiB before JSON parsing and each request has a 1–120 second timeout. This is a callable Python function, not a standalone CLI command or background executor. `task_snapshot.build` requires two independent calls and explicit assignments, completed tasks and streams; the adapter does not infer authority, dependencies or priority. A separate live REST traversal through a GitHub connector was verified, but a live authenticated `collect_cli` run, Windows/Codex pilot and full project execution remain NOT_VERIFIED. Do not pass tokens or retain raw responses.
