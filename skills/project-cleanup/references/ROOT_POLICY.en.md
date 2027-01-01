# Project root policy

[Русский — оригинал](ROOT_POLICY.md) | **English — translation**

`scripts/root_policy.py:evaluate(entries, policy)` compares a supplied list of immediate root entries with project policy. Reuse existing inventory and independently check coverage, including hidden and ignored entries. PC01 private_top_level is bounded by group count and is not a complete root listing.

Policy is a dictionary keyed by exact entry name. Each row contains `class` and an `evidence` list of references. REQUIRED_ROOT and JUSTIFIED_ROOT retain verified tool requirements and usability needs, while PRIVATE retains private material. MOVE_CANDIDATE requires `consumers=VERIFIED` and a relative `destination`. REPRODUCIBLE requires producer evidence and `consumers=VERIFIED`. UNKNOWN, missing evidence and unknown consumers yield REVIEW. Move and reproducibility results remain review recommendations.

Example `evaluate(["go.mod"], {"go.mod": {"class": "REQUIRED_ROOT", "evidence": ["go module discovery"]}})`. Check nested modules, dynamic calls, CI, shortcuts and external consumers before deciding. Repeat after input changes. Preserve unique reports and update links and producer paths during any separately authorized move.

The helper does not read disk or verify evidence, completeness, freshness or recoverability. It rejects ambiguous names and stale policy keys. No result authorizes mutation.

`review_outputs(outputs, allowed)` compares supplied producer/path pairs with exact paths declared for each producer in project policy. Unknown paths, producers and collisions yield REVIEW. An explicitly justified root path may be included in policy. MATCH confirms only equality of supplied strings. Verify actual output, references and repeated workload separately. The helper performs no writes.

## Temporary workspace placement

Add `--verify-ignore` to a project-local check to have Git confirm the directory
is ignored and contains no tracked files. The check verifies the repository root
and disables global excludes. Missing Git, an unverified root or tracked files
produce BLOCKED. The check grants no creation authority and provides no atomic
snapshot guarantee.

`python -B skills/project-cleanup/scripts/workspace_target.py --project <project-root> --name <new-name>` checks an unused name under an existing `.tessera-local`. For a separately approved external parent, pass `--external-root <absolute-directory>`. Verify ignore rules separately. The check rejects links, reparse points, overlapping roots and existing names, including case variants. It creates nothing.

For another project policy, pass `--local-directory <hidden-directory-name>` for an existing direct child of the project. Verify that Git ignores it.

Existing worktrees, repositories and directories with browser profile markers are preserved. A profile marker does not establish process activity. For a worktree or repository, `--status-capture <file>` accepts output from `git status --porcelain=v1 -z --untracked-files=all`. CLEAN_REPORTED and DIRTY_REPORTED describe the supplied snapshot, whose binding to the target remains NOT_VERIFIED. Every existing directory is blocked.

The parent check is a read-time observation without atomicity or creation authority. Recheck boundaries before separately authorized work and create without overwriting. Preserve unique data on failure. For a previously moved file, use existing [PC03](CLEANUP_EXECUTION.en.md) only in an authorized disposable scope.
