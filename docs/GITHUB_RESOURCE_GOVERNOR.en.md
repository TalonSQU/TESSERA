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
