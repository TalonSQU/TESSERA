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
