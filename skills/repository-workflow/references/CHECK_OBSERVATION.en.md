# PR check observations

[Русский — оригинал](CHECK_OBSERVATION.md) | **English — translation**

`python -B scripts/check_observation.py < input.json` classifies supplied records only. Exit 0 means valid input, including WAIT_CI and REVIEW_CI. Exit 2 means invalid input. The command does not contact GitHub or merge anything.

Input has three fields.

- `scope` contains `repository_id`, `pr_head`, `target_sha`. Use full SHAs. Verify the target's relation to the current PR separately.
- `expected` is a nonempty list of `name`, `app_id` pairs. The caller supplies the policy. This tool does not read branch protection.
- `observation` contains `repository_id`, `target_sha`, `total_count`, `runs`. Each run has `id`, `name`, `app_id`, `head_sha`, `status`, `conclusion`. app_id corresponds to app.id in the GitHub response. Collect all pages before passing the data. A count or SHA mismatch is rejected.

SUCCESS_RECORDED requires exactly one completed successful run for each expected pair. WAIT_CI means a run is unfinished, REVIEW_CI means another conclusion, and REOBSERVE means a missing or ambiguous run. Neutral and skipped require separate review. Source, SHA relation and policy remain NOT_VERIFIED. Commit statuses are unchecked. Before integration, separately verify current PR head/base, required checks, app source and commit statuses. The result grants no merge authority.

The test replays a projection of public PR #405 at SHA `f0bfecabe45f96a96ff08641c1924ca72dcb0f0a`. The GitHub connector returned 12 check runs, including completed history_ref_snapshot and running history_shard_0. The two expected pairs were selected for the test and do not represent branch protection policy. This historical snapshot does not describe the current PR state.

Sources are the [GitHub Check Runs API](https://docs.github.com/en/rest/checks/runs) and [required status checks](https://docs.github.com/en/pull-requests/how-tos/merge-and-close-pull-requests/troubleshooting-required-status-checks).

## Read-only collection

`python -B scripts/github_check_observation.py < request.json` uses installed gh authentication and GET only. Supply `scope` with `repository`, `repository_id`, `pr_number`, `pr_head`, `base_sha`, `target_sha`, and `expected` as above. Target must match the open PR head or its currently reported test merge SHA. The collector checks repository identity and PR metadata before and after bounded pagination. It returns the same advisory classification. Exit 2 means collection or input failed. Per-request and total limits are configurable with `--timeout` and `--total-timeout`.

The two reads do not establish atomicity. A test merge SHA can be unavailable while GitHub computes it. Check runs omit commit statuses and branch protection rules. The collector never authorizes integration. Tests use a fake transport; live gh acceptance remains separate.

An opt-in Linux CI pilot observes the running catalog check on the current PR head through gh. It uses a selected test expectation, not branch protection policy. On main or without opt-in it skips. Transport failure or observed drift is reported as NOT_VERIFIED. Check the log for GITHUB_CHECKS_OBSERVED before claiming a live observation.

## Task planning

`python -B scripts/task_check_binding.py < input.json` accepts schema_version 1, an existing `snapshot` for task_snapshot and a `checks` list. Each binding contains `pr_number`, `base_sha` and `data` for the supplied check classifier. Repository, PR head and base must match the two-scan snapshot. Only head checks are supported here. A pending check can mark a PR WAIT_CI. Every other outcome, including missing checks or success, leaves it BLOCKED for separate reconciliation. No check result authorizes integration. The planner still needs explicit task scopes and independently verified policy.
 An unambiguous completed failure or timed_out with all other expected checks successful yields CI_FAILED and a FIX_CI recommendation. Mixed pending, missing, ambiguous and other results remain BLOCKED.

## Commit statuses

`python -B scripts/commit_status_observation.py < input.json` classifies a supplied combined status API projection. Input contains `scope` with repository_id and target_sha, a nonempty list of names in `expected`, and `observation` with repository_id, target_sha, total_count, statuses. Each record contains id, context, state. Supply the latest record per context and all pages. Duplicate contexts and identity mismatches are rejected.

SUCCESS_RECORDED covers only supplied contexts. WAIT_STATUS, REVIEW_STATUS and REOBSERVE require further review. Source, policy completeness and status provenance remain unverified. GitHub App checks are classified separately. The command does not contact the network or authorize integration.

## PR status collection

`python -B scripts/github_commit_status_observation.py < request.json` uses the existing gh installation and GET only. Supply repository, repository_id, pr_number, pr_head, base_sha and target_sha in scope, and context names in expected. Collection checks the repository and open PR before and after bounded combined-status pagination. The target must match the head or confirmed test merge SHA. Both collectors share scope validation.

PR drift, response identity mismatch or count drift blocks the result. Two reads do not establish atomicity. Status provenance and policy completeness remain unverified. The command does not authorize integration. Tests use a fake transport, and a real gh run requires separate verification.

## Joint planning

Schema 2 for task_check_binding.py adds `status_checks` to schema 1 fields. Each entry contains pr_number, base_sha and data for commit_status_observation.py. A matching check-run binding is required. Repository, head and base are checked against the snapshot. Incomplete data yields BLOCKED. Pending checks yield WAIT_CI and unambiguous completed failures yield CI_FAILED only when no results remain pending or unknown. Success remains BLOCKED until separate policy verification. Schema 1 retains its previous behavior.
