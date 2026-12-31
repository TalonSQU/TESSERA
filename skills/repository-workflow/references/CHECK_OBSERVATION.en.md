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
