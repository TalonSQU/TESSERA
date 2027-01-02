# TESSERA CI performance

[Русский — оригинал](CI_PERFORMANCE.md) | **English — translation**

## Summarizing supplied timings

For multiple attempts, use `--attempt-windows --last-attempt N` instead of
`--attempt N`. Obtain the latest attempt number independently from the current run.
Supply a JSON `attempts` array of completed run metadata in order from 1.
The tool checks IDs, SHAs and non-overlapping `run_started_at` and `updated_at`
intervals. The latter is a reported window boundary. Time between windows is
reported separately. These values do not measure job runtime or billing.
GitHub responses can carry forward jobs, so their durations are not summed across
attempts. Input authenticity and acceptance remain NOT_VERIFIED.

The [saved slice](audits/ci-attempts-53186454064.json) for
[53186454064](https://github.com/TalonSQU/TESSERA/actions/runs/53186454064)
reports 780 seconds for the first window, 495 for the retry and 68 between
windows. The reported total is 1343 seconds. The first attempt failed and the retry
succeeded. The operator observed an API limit in the CI log, which this slice does
not verify.

`python -B tools/ci_timing.py --run-id ID --attempt N --head-sha SHA` reads a
GitHub Actions jobs JSON response from stdin. Combine all pages of one attempt
into `total_count` and `jobs`, retaining the original job fields. Obtain the
expected ID, attempt and SHA independently. Incomplete, mixed or unfinished data
is rejected. Input is limited to 8 MiB and 1000 jobs.

`wall_seconds` spans the first start to the last completion, `job_seconds` sums
job durations, and `peak_overlap` counts the maximum overlapping intervals.
Queue time before the first start, billing and workflow dependencies are outside
the measurement. The summary does not verify API authenticity or CI acceptance.
Each job requires `id`, `name`, `run_id`, `run_attempt`, `head_sha`, `status`,
`conclusion`, `started_at` and `completed_at`. Missing `run_attempt` blocks the
check. Job names may contain private values. Keep reports local and inspect names
before publishing.

For [run 53181769266](https://github.com/TalonSQU/TESSERA/actions/runs/53181769266),
attempt 1, SHA `a31fad349276503a4bf479a8f4f196365c6ef0ce`: 15 jobs,
769 s elapsed, 5377 job-seconds, peak 11. The longest was history_shard_0 at 733 s.
The saved response SHA-256 is `21c750699cb4f4aa8da438a7b2e6140194b4c2f80d9a4817c0e91b7312275949`
and the summary is `0cb1d9435e2c169d39b17d97354f9e52a8dad2907c1ca259c56ed83068e921e5`.
The raw response is retained locally. One run cannot establish the cause of delay.

## Windows unit-suite separation

PR #317 measured 721 s for windows_skill_checks, including 436 s for the
catalog unit suite, 119 s for skill tests and 151 s for pin acceptance.
The candidate moves only the unit suite to windows_unit_checks. Skill tests
and real pin checks remain together. Both Windows jobs retain the same pinned
setup, exact-SHA check and mandatory validate gate. The estimated critical
Windows path is roughly 436 s plus setup, subject to runner availability and
variation. Actual speed and runner cost require a hosted run. The profile applies from 0.2.38.

## First T19.02 candidate

Move the host/Docker Gitleaks history pair into independent history_checks. All other existing checks remain in catalog_checks. Both run on the same GitHub SHA with full history, without persisted credentials, using existing pinned Actions and mandatory Docker preflight. Image and binary retain their pinned digests. No report caching or blob exclusions. Host/container compare the same reachable-local-ref snapshot within history job; unfetched remote refs are not covered. Only minimal setup is duplicated, not the audit.

Required check retains its name validate: always runs and requires result=success from both jobs. Failure, cancellation and skipped required group do not satisfy gate. tag_microversion retains needs: validate. Workflow and pinned Action guards updated and regression scenarios added. Candidate CI remains NOT_VERIFIED. Do not assign root microversion until integration slot.

Baseline main 45568501762: 943 s; history 488 s. PR 45569400436: 700 s; history 345 s. Ideal calculation without overhead — max(488,455)=488 s and max(345,355)=355 s; not a forecast of actual speed. Two runners may queue; setup and catalog growth affect time. Acceptance: compare real p50/p95 and queue/runner-minutes on comparable runs, demonstrate both groups mandatory and tag. If no improvement, measure cause; do not add complexity for job count.

Local Bash control (25 November 2026): all 16 success/failure/cancelled/skipped combinations PASS, only success/success accepted; missing either variable rejected (2/2). This proves command logic, not GitHub scheduling. Add repeatable CI control and named-job checking in Release Core.

## T19.03 — second parallelization candidate

Main v0.0.69 (CI 45584865396): 625 s through validate, catalog 621 s, history 401 s. Four independent Gitleaks source/path steps took 111+66+25+25=227 s; integrated NVIDIA Tier 1 (129 s) remains in catalog. Move only the four steps into source_secret_checks, preserving host/container pairs in one job, exact SHA, full checkout, pinned Gitleaks and Docker preflight; catalog retains Gitleaks for integrated Tier 1 and Go checks. History and tag job unchanged byte-for-byte. Required validate demands success of three groups. Tests cover 64 status combinations (4³), three missing variables, mandatory source scope and three-group independent report. Historical two-group reports remain compatible; presence of source job requires both original groups. Without checking historical workflow configuration a wholly omitted new group in forged API data is not detected by this report; live gate mandatory. Idealized maximum without overhead: max(621−227,401,227)=401 s, not forecast. Third runner adds usage and may queue; accept only with live CI and measurements. NOT_VERIFIED, no version assigned.

## 2026-12-08 — history scan reserve before first release

PR #144, run 48145038014: HISTORY_TIMEOUT at 480 s. Same failure class on PR #142. Host budget 660 s, container 660 s, job 25 min: 1500−660−660=180 s reserve. Scope, pinned binary, host/container parity and required validate unchanged. New CI required.

## Recovering main CI 0.1.10 (2026-12-10)

[Run 48631632079](https://github.com/TalonSQU/TESSERA/actions/runs/48631632079), exact main `7d2b5286c3f13b77c9e95abe6871ae57fd720862`: host history scan completed in 564.18 s (difference between the two step-start timestamps); isolated serial scanner reached 2304/2423 blobs in 626.86 s, then failed HISTORY_CONTAINER_BATCH_TIMEOUT on its final batch under the 660 s total limit. Full coverage and parity not verified; v0.1.10 absent, no retrospective tag. Linear estimate at the 2560-object ceiling: 626.86 × 2560 / 2304 ≈ 696.51 s, not a duration guarantee (size and content vary). Narrow recovery candidate 0.1.11: isolated total deadline 840 s, host 660 s, job 28 min (1680−660−840=180 s reserve). Preserve 300 s per-container limit, CPU/RAM limits, byte/blob limits, scanner config, all reachable UTF-8 blobs, negative fixtures, host parity and every required gate. Do not retry unchanged without addressing the causal factor. New CI required. This increases the time allowance, not confirmed speed or readiness. Debt: measure history growth and investigate equivalent coverage/isolation optimization before the 2560 blob cap. Historical pins draft preserved separately; assign next version only from recovered main.

## 2026-12-14 — stage 1 of the exact refs witness (#165/#176)

Baseline v0.1.40, main `61c2da516e46e7491891212e6026e6bbc093d892`, [run 49168909420](https://github.com/TalonSQU/TESSERA/actions/runs/49168909420), 8/8 SUCCESS. Wall time 650 s; job durations total 2384 s (39.73 runner minutes, not billing). Catalog 625 s, Windows 501 s, history shards 432/491 s, source 311 s. Catalog is the critical path.

The candidate reuses the Git runner and blob validator, binds local ref names/raw OIDs/symbolic targets + HEAD, and compares frozen OID roots with the previous full `--all HEAD`. Shard schema 2 includes the refs digest; old/mixed receipts and refs drift even with unchanged blobs fail. Additional worktrees block the sharded scope rather than silently narrowing it. Non-sharded baseline retained. Existing limits and required host/Docker gates remain; Git plumbing may add cost. 15 local Git fixtures (Python 3.13.5, Git 2.47.3) took 0.804 s, fixture validator, not full production gate. Measure exact PR/main CI and p50/p95 across comparable runs.

Limits: independent observations in each checkout, not a single trusted producer; no atomic remote lock or A→B→A detection between observations, no separate run ID/attempt binding. Unfetched refs/unreachable objects are not scanned; cooperative refs freeze remains. Next stage: same-run producer, run/attempt binding and freshness before tagging. Full candidate CI NOT_VERIFIED.

## Infrastructure Drift Gate (#165/#183)

Input to the existing acceptance process: `tools/ci_evidence.py`, pure function `classify(contract, reports)`. An independently declared contract contains scope (repository_id, run_id, attempt — positive integers; source_sha, workflow_sha — 40 hex; contract_sha — 64 hex), groups (comparison group ID → list of replica IDs), environment_fields, artifact_ids and max_attempts (1–3, including the first attempt). Report contains id, the same scope, product (PASS/FAIL/UNKNOWN for a separate criterion, not job exit code), environment (exact field set, ASCII), artifacts (exact ID set → SHA-256). Compare within groups only; cross-OS identity is not required. Up to 128 expected and 256 supplied records. Compare structured observations, not arbitrary log text.

PRODUCT_FAILURE, ARTIFACT_MISMATCH, INFRASTRUCTURE_DRIFT, INCOMPLETE_EVIDENCE do not hide one another; missing, duplicate, unexpected, stale or other-attempt reports block acceptance. Mixed findings require REVIEW_EVIDENCE. Only isolated environment drift permits a RECOMMEND_FULL_RERUN recommendation within the predeclared max_attempts; exhausted budget yields RETRY_BUDGET_EXHAUSTED. Do not change the original contract, rerun failed jobs only when a shared attempt is mandatory, or make empty commits. This function does not verify input authenticity, artifact bytes, live GitHub state or cross-run budget; it does not trigger CI or grant authority. MATCH_RECORDED does not replace required CI. Before a real retry independently reobserve exact SHA, workflow, attempt, permissions and total budget; a new run ID does not reset that budget.

Practical case: tinvest-devkit PR #56, run 49606920545, attempt 1 — 4 producer jobs succeeded, comparator failed (runner environment mismatch). Windows reports differ in image_version 20261213.340.1 and 20261207.335.1 while recorded SHA-256 of both packages match within OS. Attempt 2 — all 5 jobs succeeded with unchanged SHA. Reports, not wheel bytes, were downloaded. See [GitHub reruns](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/re-run-workflows-and-jobs), [runner images](https://github.com/actions/runner-images). Candidate: 8/8 local test methods, Linux Python 3.13.5; Windows and integration into a specific workflow pending.


## SkillSpector and NVIDIA parallel candidate

In [CI 52292739490](https://github.com/TalonSQU/TESSERA/actions/runs/52292739490) for main `f84cafc`, catalog_checks took 1341 s. Step timestamps show 481 s for integrated NVIDIA Tier 1, 183 s for standalone SkillSpector on the host and 195 s for Docker parity. History shards took 838 and 845 s. The candidate moves the SkillSpector pair into required skillspector_checks and integrated Tier 1 into separate required integrated_nvidia_checks. Host and Docker stay on the same runner with the existing checks and pinned dependencies. Exact CI must measure speed and runner minutes. The profile is selected from the checked commit's VERSION.

## Four history shards — candidate

[PR #315, run 52297559421](https://github.com/TalonSQU/TESSERA/actions/runs/52297559421): history shards took 672 and 1095 s versus 838 and 845 s in [baseline 52292739490](https://github.com/TalonSQU/TESSERA/actions/runs/52292739490). Imbalance lengthened the critical path. Four independent runners retain the global 5120-blob and 128 MiB limits, host/Docker parity and full receipt reconciliation. Live speedup remains unverified. The 0.2.34 boundary follows acceptance of 0.2.33. In [main CI 52306296805](https://github.com/TalonSQU/TESSERA/actions/runs/52306296805), the shards took 866 and 1117 s. Different runs do not guarantee a speedup.

[PR #317 CI](https://github.com/TalonSQU/TESSERA/actions/runs/52311127027) produced four passing receipts, but the final job lost three snapshot roots after branches were deleted during the run. Preserve refs containing active snapshot roots until their CI completes. An unavailable root blocks verification with `HISTORY_SNAPSHOT_ROOT_UNAVAILABLE`; the check never substitutes current refs. A successful rerun is required to assess performance.
## NVIDIA Tier 1 split candidate

In [CI 52339261508](https://github.com/TalonSQU/TESSERA/actions/runs/52339261508),
integrated_nvidia_checks took 675 s, including 621 s for the integrated call.
In [CI 52336593353](https://github.com/TalonSQU/TESSERA/actions/runs/52336593353),
the corresponding times were 668 and 611 s. The wrapper processed 15 skills
sequentially. In the first run catalog_checks took 509 s, the longest history
shard 567 s, and skillspector_checks 554 s. In the second run the longest history
shard took 571 s. These times limit the potential improvement.

The candidate divides the sorted skill list into two disjoint parts. Each part
runs the existing checks and controls in a separate job. The required validate
gate checks both results. CI must measure elapsed time and runner minutes. The
provisional 0.2.51 profile boundary must match the integration version.

## GitHub transport timeout

A process timeout emits a fixed endpoint category and PROCESS_TIMEOUT in
`GH_TRANSPORT_DIAGNOSTIC`. It does not expose commands, paths or ref values.
No HTTP status was observed, and no retry is authorized by this diagnostic.
The separate rate-limit overview is not evidence that the timed-out request
could have succeeded. Check the exact job and attempt before deciding recovery.

### 31 December 2026 — 0.2.108 control run

[CI 52843322827](https://github.com/TalonSQU/TESSERA/actions/runs/52843322827)
completed on its first attempt with 15 jobs. The interval from the first
started_at to validate completion was 710 s. The longest jobs were
history_shard_1 at 668 s and skillspector_checks at 600 s. This single
observation excludes queue time and tagging. The cause of variation between
commits is unknown.

### Image pull failure

In [CI 52845589144](https://github.com/TalonSQU/TESSERA/actions/runs/52845589144)
the preflight reported only DOCKER_PREFLIGHT_PULL_FAILED. The cause is unknown.
Future runs classify bounded daemon message markers. Raw stderr and addresses
are not printed. A category describes a text marker only. No automatic retry
takes place.


## Three sequential #176 cycles

[GitHub Actions snapshots](audits/ci-cycles-457-459.json) contain main CI attempts
for PRs #457–#459, exact SHAs and job metadata. PR open-to-merge times were
1165, 3529 and 764 s. Main CI windows were 2835, 833 and 1422 s, including
retry windows of 808, 0 and 546 s. Summed job times were 16345, 5062 and
11848 s. Job time is a proxy for runner time. Billing and quota use are unknown.

The interval from the first PR opening to the last main CI completion was
8312 s, or 1.30 accepted slices per hour in this window. PR time approximates
READY-to-accepted. One skipped job with a negative one-second interval was
excluded from job time and its original record retained. Differences in
changes and retries prevent a causal speedup claim. API authenticity was
not independently verified. Three cycles do not establish a sustained gain.
