# Project Cleanup

[Русский — оригинал](../SKILL.md) | **English — translation**

## Goal
Inventory generated files, temporary caches and obsolete build outputs. Plan safe removal only after checking dependencies and recovery.
Minimize physical storage and unnecessary objects without losing functionality, reproducibility, development speed or recovery. A smaller project is not more important than safety.

**Usage boundary:** read-only inventory, classification and planning only. Do not delete, quarantine, move, perform Git/GitHub cleanup or change configuration in real projects. Owner approval of a plan does not expand this boundary; execution is deferred, PC03 only in a separate disposable trial.

## Workflow
1. Establish the explicitly selected root, project policy and authorized operations. Do not leave the root, follow links/reparse points or touch adjacent projects, global caches, profiles or shared Git storage.
2. Take a baseline [inventory](INVENTORY.en.md): logical bytes, file count, largest areas, candidates, omissions and duration. Measure free space separately on the target volume. Account for Git index, ignored/untracked files, worktrees, submodules and running processes. Read-only if context is unknown.
   For the observed scope use the [storage budget](STORAGE_BUDGET.en.md) and [producer run markers](STORAGE_BUDGET.en.md).
3. Classify KEEP (sources, configuration, lockfiles, data, models, evidence, backups, current releases), REVIEW (potentially reproducible caches, old builds and temporary files) and UNKNOWN. Name, size, age, extension and Git ignore status do not prove dispensability.
4. When two explicitly supplied fresh Git captures are available, optionally use [PC02](CLEANUP_PLAN.en.md); REVIEW is not deletion authority and matching captures do not establish freshness. Produce a private exact plan: each relative path/ID, type, size, rationale, proof of reproducibility, dependencies, occupancy, retention and recovery method. Inspect authorized contents only when needed; never publish private paths.
5. For backups compare runtime and full recovery separately using [Recovery Manifest](RECOVERY_MANIFEST.en.md) and [cache equivalence](RECOVERY_MANIFEST.en.md#comparing-reproducible-caches): independent expectations, observed sizes/hashes and exact identities; retain legacy runtime-only copies. Even matching supplied manifests do not prove actual restoration or authority. For a REVIEW plan list required recovery, Git status, current release, live process, worktree, freshness and per-object checks. Do not execute the plan; unknowns mean BLOCKED/UNKNOWN. For independently pinned ZIP and file lists, use [streaming verification](ARCHIVE_VERIFICATION.en.md). For a restore rehearsal obtain separate authorization and select private scratch. The result remains on disk.
   PC03 has a separate bounded `cleanup_executor.py`: it can only stage one confirmed file in an in-root quarantine or restore it without overwriting. Use it on disposable fixtures only for now; see [PC03](CLEANUP_EXECUTION.en.md) for limits and status. Quarantine does not reclaim physical space.
6. Handle [Git and GitHub storage](GIT_STORAGE.en.md) separately. Do not delete tags, history, stash, evidence, releases or CI proof to reduce counts; do not rewrite history. Coordinate branch deletion with Repository Workflow.
7. Repeat comparable measurements. Verify source preservation, Git status, fsck when needed, relevant tests, build/run and recovery. Separate measured reclaimed bytes from deleted logical size and GitHub estimates.
8. Prevent growth under project policy: dedicated ignored temporary root, bounded caches/logs and old builds, artifact retention, pre-commit and post-release growth checks. Run quick inventory at task completion; full inventory periodically and when growth is detected. Do not schedule background jobs without owner consent.
   Before creating a temporary workspace, use the [location check](ROOT_POLICY.en.md). Verify ignore rules separately and preserve existing directories.
   Use [ROOT_POLICY](ROOT_POLICY.en.md) to assess supplied root policy and consumers. Preserve unknown entries for review.

## Limits
inventory.py reads metadata only; cleanup_plan.py additionally reads explicitly supplied Git captures, not candidate contents. REVIEW is never deletion authorization. `cleanup_executor.py` is a separate manual fixture-only stage/restore operation: there is no permanent deletion, Git/GitHub command, ignore mutation or background scheduler. Preserve source and working data. No bulk destructive clean, prune, force-push, repack or reflog expiration without separate validated policy and authority. If safety cannot be established, retain the object as BLOCKED/UNKNOWN and continue independent work.

Report comparable before/after sizes and counts, executed actions, measured savings, rebuild costs, retained/skipped items, verification, remaining debt and next inventory.
