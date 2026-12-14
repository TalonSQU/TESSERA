# История Integration Operations

[**Русский — оригинал**](CHANGELOG.md) | [English — перевод](CHANGELOG.en.md)

## 0.0.2 — Добавил чтение Cloudflare

- IO03: опциональный ограниченный Cloudflare GET list/detail/list, явный --live, scope отдельного Worker, scoped read-only token, без записи, retry или rollback. 115/115 Linux PASS (98 прежних + 17 новых), 8 CLI controls на синтетике. CI/тег/live API/native ожидаются. Не доказывает полномочия или production.

## 0.0.1 — Добавил сверку интеграций

- IO01/IO02: общий алгоритм и provider projections, привязанный offline readback, ограниченный Telegram transport. 94 теста R3 и четыре регрессии общего bounded loader, 98/98 PASS Linux. Никаких мутаций, автоматических повторов, rollback или production gate. CI/тег/native/live API ожидаются.
