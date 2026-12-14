# Integration Operations changelog

[Русский — оригинал](CHANGELOG.md) | **English — translation**

## 0.0.3 — Added ambiguous mutation recovery

- IO06a #209: Mutation Recovery, separate later read-only observation window up to one hour, independent canonical JSON SHA-256 origin pin; preserves outcome, attempt and original conflict. No write/retry/rollback authority. CLI 3 even for a recorded target, 2 on refusal. Repeated archive trial 145/145 Linux (115 retained + 30 new); Windows/CI/tag/live/native, durable guard and owner acceptance pending. No new dependencies.

## 0.0.2 — Added Cloudflare reads

- IO03: optional narrow Cloudflare GET list/detail/list, explicit --live, independently scoped Worker, scoped read-only token, no write, retry or rollback. 115/115 Linux PASS (98 retained + 17 new), 8 synthetic CLI controls. CI/tag/live API/native pending. No proof of authority or production.

## 0.0.1 — Added integration reconciliation

- IO01/IO02: common algorithm and provider projections, bound offline readback, narrow Telegram transport. 94 R3 tests plus four common bounded loader regressions, 98/98 PASS Linux. No mutations, automatic retries, rollback or production gate. CI/tag/native/live API pending.
