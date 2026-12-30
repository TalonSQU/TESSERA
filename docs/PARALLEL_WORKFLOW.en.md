# Continuous parallel development in TESSERA

[Русский — оригинал](PARALLEL_WORKFLOW.md) | **English — translation**

## Owner decision of 25 November 2026

GitHub work speed is an explicit requirement. Prefer native GitHub features; avoid excess complexity, mandatory external services and paid APIs. Every skill must operate locally without GitHub. Repository Workflow is the approved third skill; do not add other skills without owner approval. Never stop independent work because one stream awaits CI or a blocker.

## Practical cycle
1. Reconcile main, exact tag, all active PR/CI and work branches. Update the [technical debt register](TECHNICAL_DEBT.en.md).
2. Process completed checks; correct a specific failure on the same branch. One integration slot for shared VERSION/CHANGELOG; do not assign the next shared version until the slot is free. Draft branches without a new root VERSION are allowed; do not submit them to mandatory release CI until prepared as a candidate.
3. Stream 0 — infrastructure; then Microversion Release, Project Audit, Repository Workflow; new approved skills in catalog order. Check each stream; advance independent work with non-overlapping write scopes/resources. Preserve incomplete work. If all streams are busy, research an open roadmap/debt question rather than adding scanners for quantity.
4. Bind checks to exact SHA, current base and previous verified tag; squash only after required checks; confirm main CI and tag before next acceptance. Merge is not release. Do not remove a branch before verifying preservation of its result.
5. Record changes and blockers; GitHub Actions continues already started CI independently. Without a running executor, code does not evolve automatically between sessions.

## Speed
Measured validate baseline: main 45568501762 — 943 s, including 488 s for two Gitleaks history checks; PR 45569400436 — 700 s, including 345 s history. Source: jobs API, completion minus start. Shares 51.7% and 49.3%. First-stage goal: separate history job (host + Docker parity stay together), remaining checks in another job, final required validate succeeds only if both groups succeed. Preserve pinned Actions, read-only access, full coverage and tag gate. Demonstrate rejection on skipped/cancelled/failure, test negative cases, repeat CI on comparable snapshots. Do not claim acceleration from a calculated estimate. Next: measure queue, p50/p95 and runner-minutes; fast local checks, affected tests for feedback, verified artifact caching after audit. Reducing full critical path and time to first error matters more than job count.

## Native GitHub
The personal public repository does not support the organization-only Merge Queue; migration is unnecessary. Use one coordinator and expected HEAD checks (gh pr merge --match-head-commit), existing Rulesets, strict required checks and automatic removal of accepted branches. Issues with dependencies are optional for active work; the existing roadmap remains the stage register. Do not duplicate tasks or close them to obtain a zero counter. GitHub Projects optional. Concurrency only for appropriate CI groups, never cancel an unfinished unique release. Native templates and reusable workflows are preferred where beneficial. Ruleset/tag settings require a separate authorized operation.

## Local project profiles
Git without a remote, local branches/worktrees, native checks, VERSION/CHANGELOG under project policy, local task register and tags. Do not introduce GitHub, external services, telemetry or mandatory dependencies. Test Codex/Harness integration in actual environments. See [research](RESEARCH_REGISTER.en.md), [Repository Workflow](../skills/repository-workflow/README.en.md).

First measured parallel PR CI 45580026868: PASS, 431 s from group start to validate. 38.4% less than the previous PR #66 700 s; not a controlled benchmark. See second [debt register](TECHNICAL_DEBT.en.md) snapshot. Main v0.0.67 still awaits full CI and tag; optimization not accepted until then.

## Continuity checkpoint

`python -B tools/plan_resume.py` reads a JSON object from stdin. Supply the
exact `goal`, `policy` with `max_active` and `research_stream`, repeated
`observations` in the [task snapshot format](../skills/repository-workflow/scripts/task_snapshot.py),
and `checkpoint` as null for an initial capture. Save the returned checkpoint
in the approved project location. For a later comparison supply fresh
observations and the saved checkpoint.

A changed goal, policy, repository identity, head, task snapshot or observation
requires reconciliation. Exit 3 means RECONCILE and no next action is offered.
Exit 2 means invalid input. A match is advisory and does not authenticate the
checkpoint, reserve work or authorize execution. Reobserve before any action.
Only the goal fingerprint is emitted. Keep secrets out of supplied records.

## Freshness and declared authority

The existing `tools/plan_team_work.py` accepts `--tasks <team.json>`.
Add `--fingerprint` to print the input snapshot digest. For review pass
`--review <review.json>` with schema_version=1, snapshot_sha256,
observed_snapshot_sha256 and authorized (a list of task IDs). The second digest
must come from a fresh observation of the task source. A mismatch blocks the
proposal. Tasks without declared authority are not selected, and held scopes
remain reserved in the plan. The planner uses declared assignments and
read/write conflicts. Snapshot and authority authenticity remain NOT_VERIFIED.
Reobserve the source and permissions before acting. No atomic reservation or
execution authorization takes place.

## Integration review

`python -B tools/review_integration.py` reads JSON with `contract` and
`observed` from stdin. The contract contains schema_version=1, repository_id,
base_ref, base_sha, head_sha, candidate_sha, candidate_kind (HEAD or MERGE),
and policy. Policy contains checks (name and app_id), approvals and
eligible_approvers (numeric IDs). The observation has the same identifiers
and policy, plus candidate_parents, checks, reviews, mergeable, actor_authorized
and rules_complete. Check fields are name, app_id, sha, status and conclusion.
Review fields are actor_id, state and head_sha. MERGE requires parents base and
head in that order. HEAD requires an empty parent list.

The review requires successful checks for the exact candidate from the stated
app and current approvals from eligible reviewers. Changed base, head or rules,
incomplete policy, unknown mergeability or missing authority block the result.
Checks with app_id and explicitly enumerated reviewers are supported. Complex
rules, merge queues and statuses without app_id require separate review. All data
is supplied by the caller. The tool does not verify evidence authenticity or
rule completeness. It never merges or grants permission. Reobserve GitHub
before integration.

## Participant handoff

`python -B tools/team_handoff.py` reads JSON with snapshot, brief and receipt
from stdin. The snapshot uses the team plan format. The brief contains
schema_version=1, snapshot_sha256, task_id, sender, recipient, read_scope,
write_scope, outputs, checks, deadline and budget. The last two may be null.
Sender must match the snapshot actor, and recipient must be the assigned task
owner. Handoff paths must be within the declared task scopes. Outputs and checks
are required. Obtain the snapshot fingerprint with
`plan_team_work.py --tasks <team.json> --fingerprint`.

A first call with receipt=null returns brief_sha256. To compare a receipt,
provide actor, brief_sha256, state (ACKNOWLEDGED or DECLINED) and evidence_ref.
Changing the brief invalidates the old receipt. Independently observe the
participant and acknowledgment. The tool sends no messages, changes no assignment
and grants no execution authority.

A MERGE candidate must differ from both base and head. Equal base and head
are rejected as an invalid integration contract.

See the [scoped team planning audit](TEAM_WORK_AUDIT.en.md).
