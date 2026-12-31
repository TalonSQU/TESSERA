# CI speed and evidence

[Русский — оригинал](CI.md) | **English — translation**

Speed is a process quality criterion. Measure runner queue time, time to first useful result, full critical path, p50/p95, reruns and runner-minutes. Do not confuse individual job durations with wall-clock.

1. Run existing native local checks before pushing. FAST — format, metadata and affected tests; FULL — every mandatory check. Do not call FAST full acceptance.
2. With GitHub Actions, measure job/step timings first; move heavy independent checks into parallel jobs. Preserve read-only permissions, pinned Actions, identical SHA, validated inputs and isolation. Final required check always runs and requires success of each mandatory stage; skipped/cancelled/failure means rejection. Do not skip an entire required workflow using paths.
3. Use native matrix, needs, concurrency, dependency caching and reusable workflows only when they simplify the process. Cancel only obsolete non-release checks for the same candidate; never cancel release/acceptance of a unique accepted SHA. CI queue does not replace integration queue.
4. Select affected tests using changes and evidenced dependencies; unknown dependencies require FULL. Cache only verifiable data tied to tool versions, configuration and source digests; do not trust PR caches for privileged releases. Do not reduce secrets history coverage without demonstrating equivalence.
5. Bind successful PR checks to exact HEAD and current base; verify the actual integration result and tag separately. Fix failures in the same branch. Never disable checks for speed.

Sources: [GitHub required checks](https://docs.github.com/en/pull-requests/how-tos/merge-and-close-pull-requests/troubleshooting-required-status-checks?apiVersion=2022-11-28), [concurrency](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-workflow-concurrency), [dependency caching](https://docs.github.com/en/actions/concepts/workflows-and-actions/dependency-caching), [reusable workflows](https://docs.github.com/en/actions/concepts/workflows-and-actions/reusing-workflow-configurations).

GitHub Actions keeps one pending run per group by default and replaces it with the newest. `queue: max` allows up to 100 pending runs and cannot be combined with `cancel-in-progress: true`. Ordering depends on when waiting starts and does not guarantee dispatch order. Groups apply within a repository and do not lock Git or API writes. Verify the exact SHA and integration slot separately. This is a documentation review, not a test of this configuration.

## Diagnosing gh installation

In gh v2.106.1, `FetchBlob` issues a Git Blobs API GET per invocation and `walkTree` fetches trees separately. This can explain request consumption during installation. It does not establish the cause of a particular 403. Main CI on 31 Dec 2026 reported `api rate limit exceeded` during installation, while separate core quota probes before and after showed a nonzero balance. Headers from the failed response were not retained, so its resource and reset time remain unconfirmed. A retry after the expected reset is a separate decision.

[gh v2.106.1 source](https://github.com/cli/cli/blob/v2.106.1/internal/skills/discovery/discovery.go).

## Rate-limit evidence

Main CI for v0.2.124 recorded a blob GET 403 with core remaining 0, used 5000, limit 5000 and reset 1798698316. A separate quota probe reported a nonzero balance. These observations cannot establish that both requests used the same rate-limit bucket. Windows reported a tag lookup failure without response headers, so its cause remains unknown.

GitHub documents a 1,000 requests/hour per-repository limit for GITHUB_TOKEN. The observed 5,000 limit must be investigated independently before attributing it to that token. Use headers from the failed request for diagnosis, and retry failed jobs only after a justified cooldown. [GitHub rate limits](https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api).
