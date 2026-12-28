# Checkout evidence checks

[Русский — оригинал](CHECKOUT.md) | [English](CHECKOUT.en.md)

Run `python scripts/checkout_assurance.py --input <observations.json>`. Supply JSON with `schema_version: 1`, `snapshot` (full SHA-1 or SHA-256), `mode` and `observations`. Modes are `manual_order` and `online_payment`. Each observation contains `snapshot`, `result` (PASS, FAIL or UNKNOWN) and `evidence` (a private reference or evidence ID without secrets).

Both modes require these scenarios

- server_recalculates — the server recalculates prices from a trusted catalog.
- order_review — the buyer can review the items and total and correct data before confirmation.
- invalid_input — the server rejects invalid data and the interface reports the error.
- duplicate_submit — repeated submission does not create a second order.

For online_payment also record payment_verified (server verifies status), payment_replay (a repeated notification does not fulfill twice) and payment_amount_currency (amount, currency and order ID are checked).

Missing evidence or UNKNOWN yields NOT_VERIFIED. A different revision yields STALE. Exit 0 means PASS_RECORDED, 1 means FAIL_RECORDED, and 2 means incomplete or invalid input. Input is limited to 64 KiB and the report includes its SHA-256. The checker does not run the application or authenticate evidence. Do not create real orders or payments without permission. Use FlowParity and project tests for the full journey. See [OWASP](https://cheatsheetseries.owasp.org/cheatsheets/Third_Party_Payment_Gateway_Integration_Cheat_Sheet.html) for payment guidance and [W3C](https://www.w3.org/WAI/tutorials/forms/notifications/) for accessible notifications.
