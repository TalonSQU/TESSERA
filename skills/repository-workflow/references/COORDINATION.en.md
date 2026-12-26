# Stage coordination

[Русский — оригинал](COORDINATION.md) | **English — translation**

For a request with multiple outcomes, select only explicitly requested goals.
Use `scripts/workflow_route.py` to choose one next step. Simple questions do
not need the planner. The agent determines the semantic goal, sources, priority
and actual permissions from the user request.

## Contract

Pass JSON on stdin. The example uses synthetic SHAs and grants no writes.

```json
{"schema_version":1,"goals":["research","audit","document","issues","sync"],"grants":[],"base_sha":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","candidate_sha":null,"merge_sha":null,"tag_required":true,"evidence":[]}
```

```bash
python scripts/workflow_route.py < snapshot.json
```

Select goals from research, audit, document, issues, sync. Sync includes
candidate checks, PR, CI, merge, main CI and local synchronization. When
`tag_required` is true, tag verification is included. Each evidence row has
stage, sha, status and reference. Status is PASS, FAIL, WAIT or NOT_VERIFIED.
Research, audit, documentation and issues bind to base_sha. verify, push_pr,
ci and merge bind to candidate_sha. main_ci, tag and sync_local bind to
merge_sha. Squash can produce a different commit from the candidate. A stale
PASS cannot unlock a stage.

List only actual grants from write_files, create_issues, commit, run_checks,
push_pr, merge, sync_local. An empty list blocks corresponding write and check
recommendations. Candidate preparation requires commit. Run required preliminary
checks before committing and verify the exact SHA afterwards. Grants and
evidence are assertions from the caller.

The next action is RUN, BLOCKED, OBSERVE, REPAIR or RECONCILE. A null next
means the requested plan is complete according to the supplied data. The script
does not execute commands, access the network, authenticate evidence or grant
permissions. For OBSERVE, obtain current facts with native tools. For REPAIR,
fix the cause in the same branch, discard stale evidence and rerun checks.
For RECONCILE, verify the merge identity.

## Application

Inspect Git and project instructions first. Use research and audit skills when
needed. Reuse existing issues and documentation, checking for duplicates.
Obtain SHAs and results from Git and GitHub, and check required candidate and
merged-commit checks separately. Planner output alone never authorizes a merge
or publication. After each tag, verify its type and target on both sides.

Use [TASKS.en](TASKS.en.md) for independent tasks and
[GITHUB_AGENT.en](GITHUB_AGENT.en.md) for GitHub observations. Without GitHub,
select local goals without sync. Avoid a second task registry. Actual skill
selection needs separate testing in the Codex client.
