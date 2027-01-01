# PC03: reversible execution

[Русский — оригинал](CLEANUP_EXECUTION.md) | **English — translation**

## Status and scope

`cleanup_executor.py` implements a bounded PC03 operation for one ordinary regular file. `stage` moves the file from its original path to `.cleanup-quarantine/<operation-id>/payload`; `restore` returns it to the original path if the destination is free. The CLI has no permanent-delete operation.

The operation is PARTIAL: tests use only synthetic temporary projects. No real project, user profile or physical space reclamation has been accepted. The file remains on the same volume inside quarantine; the result explicitly reports `deletion_authorized=false` and `physical_reclaimable_bytes=null`. Do not describe the file's logical size as reclaimed space.

## Preconditions

- First prepare a fresh PC02 plan using [CLEANUP_PLAN](CLEANUP_PLAN.en.md) from two separate Git captures of the same explicitly selected root.
- The plan must contain the exact relative path to one ordinary file. The executor rechecks the source, object, parent directories and Git marker immediately before staging.
- The caller must obtain explicit owner confirmation for that path. `--confirm` checks string equality; it does not establish identity or authority.
- Do not select a directory, link, reparse point, nested Git repository, path outside the root, or object changed since planning. Do not run batches.

## Commands

Use only in a separate disposable fixture after reviewing its contents and plan:

```bash
python -B scripts/cleanup_executor.py stage --root <project-root> --plan <reviewed-plan.json> --relative-path <exact-relative-file> --confirm <exact-relative-file>
python -B scripts/cleanup_executor.py restore --root <project-root> --operation-id <operation-id>
```

Keep the `stage` JSON response: it contains `operation_id`, logical bytes and the file SHA-256. `restore` accepts only that ID and the same root. If the original path is occupied, the quarantined payload remains in place and the command refuses without overwriting. If interruption occurs after creating a second link but before removing the source name, an explicit `restore` retry completes recovery. Do not manually delete quarantine to simulate reclaimed space.

## PC03 checks

Fixtures cover confirmed stage/restore, refusal when a file changes after planning, destination conflict, quarantine collision, and recovery after interrupted stage and restore. The positive scenario compares the same before/after size and SHA-256; no physical savings are claimed. Status remains PARTIAL until Linux/Windows CI passes for the exact SHA and any later operation has a separate rationale.
## Staging a scoped untracked candidate

Use `stage` only in a separate disposable fixture under the
[SKILL.md](../SKILL.md) boundary. Working projects remain read-only.

Plans include ignored files by default. `--review-untracked` adds only
cache/build/temp/dependency candidates within the exact scope. After separate
plan review, `stage` requires exact path confirmation and rechecks the file's
untracked Git state. It moves the source into quarantine without replacement.
After interruption, retain the operation ID from the operation directory and
use the existing `restore` command. It checks bytes and destination conflicts.
Unique data and unexpected states require review. Git and filesystem checks
do not form an atomic snapshot.

For ignored candidates, current Git ignore status and absence from the index are
checked before linking and again before removing the source name.

## Untracked file recovery in a fixture

`restore-untracked-fixture` checks content recovery of one file in a separately created disposable Git project. Its root must contain an ordinary `.workspace-recovery-fixture` file with the exact text `TESSERA_DISPOSABLE_FIXTURE_V1` followed by a newline. The marker alone does not establish isolation or authority. Use the command only with synthetic data.

Before simulating failure, save the file SHA-256 and `git status --porcelain=v1 -z --untracked-files=all` output. After moving the file within the fixture, supply its original relative path and the saved file under `.tessera-local/recovery/<name>`.

~~~bash
python -B scripts/cleanup_executor.py restore-untracked-fixture --root <fixture-root> --status-capture <capture-file> --source .tessera-local/recovery/<name> --destination <original-relative-path> --sha256 <expected-sha256> --confirm-fixture <original-relative-path>
~~~

The command creates only a missing file, verifies its bytes and retains the source copy. An interrupted partial file remains for review. Overwriting is forbidden. File metadata and the Git capture's binding to the target remain unverified. Postconditions cover content and source preservation. This route remains unaccepted for real projects.
