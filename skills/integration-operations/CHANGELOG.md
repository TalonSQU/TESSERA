# История Integration Operations

[**Русский — оригинал**](CHANGELOG.md) | [English — перевод](CHANGELOG.en.md)

## 0.0.3 — Добавил восстановление после неопределённой записи

- IO06a #209: Mutation Recovery, отдельное окно позднего read-only наблюдения до часа, независимый SHA-256 исходной canonical JSON квитанции; сохраняет outcome, attempt и первоначальный конфликт. Запись/retry/rollback не разрешаются. CLI 3 даже при совпадении цели, 2 при отказе. 145/145 Linux (115 прежних + 30 новых), повторное испытание архива; Windows/CI/tag/live/native, долговременная защита и owner acceptance ожидаются. Без новых зависимостей.

## 0.0.2 — Добавил чтение Cloudflare

- IO03: опциональный ограниченный Cloudflare GET list/detail/list, явный --live, scope отдельного Worker, scoped read-only token, без записи, retry или rollback. 115/115 Linux PASS (98 прежних + 17 новых), 8 CLI controls на синтетике. CI/тег/live API/native ожидаются. Не доказывает полномочия или production.

## 0.0.1 — Добавил сверку интеграций

- IO01/IO02: общий алгоритм и provider projections, привязанный offline readback, ограниченный Telegram transport. 94 теста R3 и четыре регрессии общего bounded loader, 98/98 PASS Linux. Никаких мутаций, автоматических повторов, rollback или production gate. CI/тег/native/live API ожидаются.
