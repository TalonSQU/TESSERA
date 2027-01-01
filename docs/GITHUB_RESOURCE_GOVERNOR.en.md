# GitHub Resource Governor — REST API failure classification

[**Русский — оригинал**](GITHUB_RESOURCE_GOVERNOR.md) | [English — translation](GITHUB_RESOURCE_GOVERNOR.en.md)

GR03 / #176. Advisory-only candidate. Retains the distinction between existing redacted gh diagnostics and core quota observations; changes no transport, CI, quota probe or native skill update. Does not replace the common task planner or introduce another locking mechanism.

`tools/github_rate_failure.py:classify_failure` accepts only normalized data from one failed REST response: status, evidence, observed_at, now, read_only, optional remaining/reset/retry_after, secondary_reported. Time is integer UTC epoch seconds, retry_after is integer delay seconds. HTTP_RESPONSE and CLI_REPORTED are not interchangeable: a CLI-reported status is not combined with headers or a separate GET rate_limit result. A future verified adapter must recognize an explicit secondary indication in that same response; this module does not establish input provenance.

| Input | Result |
| --- | --- |
| 403/429 + remaining=0 in the same response | PRIMARY_EXHAUSTED; later of reset and retry-after if present |
| 403/429 + explicitly observed secondary message | SECONDARY_REPORTED; retry-after or minimum 60 seconds without the header; both constraints are retained when primary evidence coexists |
| 429 without further evidence | RATE_UNSPECIFIED; no type inference |
| 403 with unestablished cause | RATE_OR_ACCESS_UNKNOWN; retry-after is timing evidence only |
| CLI-reported status | REPORTED_STATUS_ONLY; no unrelated headers |
| 503 with retry-after | SERVICE_UNAVAILABLE; wait is respected, but not as quota evidence |

Deadline is calculated from the response observation time, not the current call. Expiry proves neither availability nor permission to retry. Missing reset cannot establish that the primary budget recovered. An uncertain write requires reconciliation even after cooldown. Always scope UNKNOWN, retry_authorized=false, execution_authorized=false, automatic_retry=false. No raw headers/body output, credential identity, network requests, sleep, CI modification or global reservation.

Sources checked on 13 December 2026: [rate limits](https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api), [troubleshooting](https://docs.github.com/en/rest/using-the-rest-api/troubleshooting-the-rest-api), [best practices](https://docs.github.com/en/rest/using-the-rest-api/best-practices-for-using-the-rest-api). GitHub recommends a serial queue and bounded backoff. This module intentionally performs no retries. A 403/429 and a separate positive core snapshot do not prove a secondary limit; earlier CI failures remain causally unresolved.

Isolated Linux pilot: Python 3.13.5, 12/12 unittest methods PASS, no network or mocked dependencies. Exact source blob 9aac97fd9cf3c6f758e470b215dafeebdd6ef882, test blob 620299446f5413162d11a87f2cfc8c220c40d534; matched local git hash-object. Full CI, Windows, actual failed-response adapter and scope identity NOT_VERIFIED. No version allocated: one integration slot, #159 retains priority.

Next: bounded adapter of fixed fields from actual failed responses (no GH_DEBUG=api), separate scope model (user/IP/installation/repository/resource), admission queue with reserve and freshness, then independent two-project acceptance under #176. No new tokens, quota changes, limit bypass or unverified automation.

## 0.1.39 integration — advisory queue

Existing plan_tasks, plan_work and plan_team_work are retained. `github_rate_response` normalizes allowed fields from one supplied failed REST response, preserves duplicates via Message.raw_items, rejects ambiguous headers; Retry-After supports delta-seconds and strict IMF-fixdate. No raw headers/body in the result. `github_quota_admission.assess` uses declared scope and resource, one observation per bucket, reserve and earlier estimated outstanding operations; shared USER for PAT/OAUTH_USER/APP_USER, ACTIONS_REPOSITORY for GITHUB_TOKEN, separate declared installation/anonymous and REST resource. UNKNOWN scope, unresolved rate failure, incomplete outstanding, expired reset or stale response do not imply available budget; require a fresh response after cooldown. Freshness up to 300s is local policy, not a GitHub guarantee. Unequal user entitlement ceilings require a separately evidenced conservative bound.

`plan_repo_resources.project` accepts existing team snapshot and explicit effects per task, projects shared repo-<numeric-id>-refs for history CI and ref writers, rejects unknown effects and read-only ref writers. All-ref history remains the existing gate; do not change Git refs during acceptance, even on independent branches. `review_governor_queue.review` accepts planning, estimates, quota, delegates selection to the existing planner and assess, excludes one quota-ineligible recommendation per pass, preserving CI_FAILED as WAIT_OWNER in projection. Does not mutate source snapshot; at most one rejection per task; no optimality claim. One aggregate primary REST estimate per READY/CI_FAILED remote task; split multi-bucket operations first. GITHUB_TOKEN must match all task repository IDs. Namespaced local paths across projects required. OFFLINE_ONLY is declared, not proof of no network use.

Run: `python -B tools/review_governor_queue.py --snapshot <private-snapshot.json>` (bounded read-only CLI), tests `python -B -m unittest discover -s tests -v`. Input scope/credentials, freshness, completeness of effects, actual outstanding and consumption NOT_VERIFIED. No global admission, authenticated reservation, execution/retry authorization, runner budget, transport, background work or protection against false declarations. Actual connector quota unknown; a separate /rate_limit response does not replace headers of the actual response. Do not claim GitHub Actions concurrency blocks arbitrary Git/API writes.

Local integrated Python 3.13.5 pilot: 62/62 methods PASS (12 classifier + 18 HTTP adapter including 2 loopback + 17 quota + 15 composition/CLI), 960 budget combinations, 128 tasks / 127 refusals with offline fallback, 12 ref-write classes, no external API or new packages. Repeated 62/62; all ten source/test blobs match local files. Full exact-source CI pending. Actual derived snapshot 24 rows / 20 Issues: history CI conflict deferred integration and selected independent directions; counterfactual completed CI with UNKNOWN scope still WAIT_SCOPE. Advisory self-use, not a real reservation. Private snapshots/paths/reports not published. Next GR04: actual observations in two authorized projects and a separate coordinator, not another speculative model. #176 #162 #165 #183.

Sources: [GitHub REST limits](https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api), [best practices](https://docs.github.com/en/rest/using-the-rest-api/best-practices-for-using-the-rest-api), [Actions concurrency](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-workflow-concurrency), [RFC 9110 Retry-After](https://datatracker.ietf.org/doc/html/rfc9110#section-10.2.3). Do not substitute documented defaults for observed scope.


## R7 timeline evidence

`tools/pr_cycle_evidence.py:measure` accepts a supplied PR timeline and measures the interval from an explicit ready_for_review event to merged. A conversion to draft resets readiness. Missing events and ambiguous ordering remain UNKNOWN. A merge is not proof of product acceptance. A PR opened ready may lack an explicit readiness event and is therefore excluded. The caller must establish repository/PR identity, complete pagination and provenance. This helper performs no network calls.

GitHub documents [event types](https://docs.github.com/en/rest/using-the-rest-api/issue-event-types) and [workflow runs](https://docs.github.com/en/rest/actions/workflow-runs). Collect run attempts, job times, quota observations and acceptance separately. Three comparable accepted cycles are still required for R7. No throughput or quota conclusion follows from this interval alone.

Run `python tools/plan_repo_resources.py --timeline timeline.json` to measure a supplied JSON array. Use `--tasks` for the existing planning mode. Input is bounded by the existing JSON size limit. Neither mode performs network calls or authorizes execution.

## Observed TESSERA CI failure

[Run #456](https://github.com/TalonSQU/TESSERA/actions/runs/53197844762), job 164737889396 reported HTTP 403, core remaining 0 and reset 1798839294. The [decision snapshot](audits/github-quota-53197844762.json) supplies unknown scope and unresolved reconciliation. `assess` returned WAIT_RATE_RECONCILIATION. The queued request estimate is illustrative. Outstanding completeness and budget identity remain unverified. No retry or reservation was authorized.
