# Integration Operations readback contract

[Русский — оригинал](READBACK.md) | **English — translation**

Python standard library. IO01–IO03 #209. Trusted files and parents, no concurrent writers. JSON up to 64 KiB, ordinary final file with one hardlink, symlink/reparse, duplicate key and size checks; not a sandbox or full race guard.

## Offline

Define expectation independently of the checked receipt. Synthetic historical example below, unsuitable for live requests. Cloudflare profile cloudflare-deployment: target account_id (32 lowercase hex) and worker (narrow ASCII name); previous is deployment row (id, created_on, source, strategy, versions with one version_id at 100%), desired is version UUID. Telegram profile telegram-webhook: target bot_id, previous empty url or narrow configuration, desired ordinary HTTPS webhook with explicit allowed_updates and max_connections. Webhook deletion unsupported.

```json
{
  "schema_version": 2,
  "profile": "telegram-webhook",
  "mode": "LOCAL",
  "source_sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "target": {
    "bot_id": 123
  },
  "previous": {
    "url": ""
  },
  "desired": {
    "url": "https://example.invalid/webhook",
    "allowed_updates": [
      "message"
    ],
    "max_connections": 1
  },
  "valid_from": "2026-12-14T08:00:00Z",
  "valid_until": "2026-12-14T09:00:00Z"
}
```

Receipt schema_version 2: expect_sha256 (SHA-256 of Python JSON sort_keys=True, separators=(',', ':'), ensure_ascii=True, allow_nan=False; ASCII bytes, not RFC 8785), outcome (not-attempted/acknowledged/ambiguous/rejected), attempted_at (null only for not-attempted), as_of UTC, observations. Each row has phase (Telegram before/after; CF list-before/detail/list-after), observed_at, target, source_sha256 and response. Telegram response has get_me with id/is_bot and webhook_info; Cloudflare response is a deployment row. Separate scope and exact digests do not authenticate authors or external data. Window ≤1 hour. Offline as_of is recorded time, not current clock validation.

```text
python -B scripts/bound_readback.py --expect expect.json --receipt receipt.json
```

Exit 0 TARGET_STATE_RECORDED, 3 read-only review/reconciliation required, 2 input refused. All write/retry/rollback_authorized false. Generic readback.py and separate provider_readback.py are lower-level helper schemas, not proof of identity/authority. No file writes.

## Authorized Telegram reads

Only in a trusted process with approved proxy/CA, selected owned test bot and fresh independent expectation. Supply secret through the approved environment secret mechanism as TESSERA_TELEGRAM_BOT_TOKEN, not argv/chat/logs. --live required. Without it, refuse before network.

```text
python -B scripts/telegram_readonly.py --expect expect.json --live
```

Fixed HTTPS api.telegram.org, getMe/getWebhookInfo twice (4 calls on completion), verified TLS, redirect refused, SSLKEYLOGFILE refused, JSON up to 64 KiB, 10 s per blocking operation, not total deadline. No network switching or retries. No setWebhook/deleteWebhook/getUpdates/sendMessage. Bot API token has broader rights; code constrains use. Audit hooks, process environment and trusted proxies may see token URL. Output only derived fields, hashes and pending counts, not raw URL/token/error text. Not evidence of delivery, secret header, current source SHA or global convergence. Custom certificates, split traffic, webhooks without explicit allowed_updates/max_connections, arbitrary endpoints and automatic rollback unsupported. Do not use against production without separate justification and approval.

## Authorized Cloudflare reads

Only an owned authorized test Worker, trusted process/CA/proxy and independent fresh schema v2 expectation (example tests/cf-expect.json). Separate least-scope token: Individual Workers Metadata Read-Only for the selected Worker where available; verify actual permissions separately. Supply the secret through the approved environment as TESSERA_CLOUDFLARE_API_TOKEN, not argv/chat/logs.

```text
python -B scripts/cloudflare_readonly.py --expect expect.json --live
```

Fixed HTTPS api.cloudflare.com, GET list page=1/per_page=1, detail by ID of the first deployment, repeat list. The documented first list entry actively serves traffic. Exact detail ID and one version with 100% of traffic required. Verified TLS, redirect refused, SSLKEYLOGFILE refused, strict JSON 64 KiB, 10 s per blocking operation, not total deadline, no retry or network switching. Without --live refuse before network, exit 2. Derived report only; no raw account/deployment IDs, author, annotations, token or error text. HTTP/response mismatch refused; exit 0 TARGET_STATE_RECORDED, 3 review required. Not evidence of attribution, actual token authority, current source SHA, global convergence, real delivery or storage rollback. No split traffic, write, retry or rollback. Never use a production token for demonstration. [List](https://developers.cloudflare.com/api/workers/deployments/methods/list/) · [Detail](https://developers.cloudflare.com/api/workers/deployments/methods/get/) · [Least permissions](https://developers.cloudflare.com/workers/authorization/workers/).

R4: 115/115 Linux Python 3.13.5 tests (98 + 17), 8/8 previously repeated synthetic CLI controls. Exact three new blobs checked; CI/tag/live/native pending.

## Evidence

98/98 focused Linux tests (94 R3 + 4 shared loader), original R3 7 CLI controls, synthetic data. First catalog candidate 0.0.1: full CI/tag/native and live API pending. TESSERA dogfood #183/#209. Origin: experience from 21percent 0.2.10, commit 8feb2f0b22b01021a4f36599bf7335c2f3ff45c8; common contracts, not the product bot or secrets. [Telegram Bot API](https://core.telegram.org/bots/api) · [Cloudflare deployment list](https://developers.cloudflare.com/api/workers/deployments/methods/list/) · [deployment detail](https://developers.cloudflare.com/api/workers/deployments/methods/get/) · [urllib](https://docs.python.org/3/library/urllib.request.html).
