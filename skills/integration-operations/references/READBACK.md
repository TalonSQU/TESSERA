# Контракт сверки Integration Operations

[**Русский — оригинал**](READBACK.md) | [English — перевод](READBACK.en.md)

Python standard library. IO01/IO02 #209. Доверенные файлы и родители, без конкурентных писателей. JSON до 64 KiB, обычный конечный файл с одной hardlink, проверка symlink/reparse, дубликатов ключей и размеров; не песочница и не полный race guard.

## Offline

Отдельно задай expectation, не выводи его из проверяемого receipt. Ниже синтетический исторический пример; не подходит для живого запроса. Для Cloudflare profile cloudflare-deployment: target account_id (32 lowercase hex) и worker (узкое ASCII имя); previous — deployment row (id, created_on, source, strategy, versions, один version_id с 100%), desired — version UUID. Для Telegram profile telegram-webhook: target bot_id, previous пустой url либо узкая конфигурация, desired обычный HTTPS webhook, явные allowed_updates, max_connections. Удаление webhook не поддерживается.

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

Receipt schema_version 2: expect_sha256 (SHA-256 Python JSON sort_keys=True, separators=(',', ':'), ensure_ascii=True, allow_nan=False; ASCII bytes, не RFC 8785), outcome (not-attempted/acknowledged/ambiguous/rejected), attempted_at (null только not-attempted), as_of UTC, observations. Каждая запись phase (Telegram before/after; CF list-before/detail/list-after), observed_at, target, source_sha256, response. Telegram response содержит get_me с id/is_bot и webhook_info; Cloudflare response — deployment row. Отдельная область и точные хеши не аутентифицируют автора или внешние данные. Окно ≤1 часа. Для offline as_of — записанное время, не проверка текущих часов.

```text
python -B scripts/bound_readback.py --expect expect.json --receipt receipt.json
```

Exit 0 TARGET_STATE_RECORDED, 3 требуется read-only review/reconciliation, 2 отказ ввода. Все write/retry/rollback_authorized false. Общий readback.py и отдельный provider_readback.py — вспомогательные низкоуровневые схемы, не использовать для доказательства identity/authority. Никакой записи в файлы.

## Разрешённое чтение Telegram

Только в доверенном процессе с утверждённым прокси/CA, выбранным собственным тестовым ботом и отдельным свежим expectation. Передай секрет через штатный секретный механизм среды в TESSERA_TELEGRAM_BOT_TOKEN, не через аргументы/чат/лог. Флаг --live обязателен. Без него — отказ до сети.

```text
python -B scripts/telegram_readonly.py --expect expect.json --live
```

Фиксированный HTTPS api.telegram.org, getMe/getWebhookInfo дважды (4 вызова при завершении), TLS verification, redirect refused, SSLKEYLOGFILE refused, JSON до 64 KiB, 10 s на blocking operation, не полный deadline. Не переключает сеть и не повторяет запрос. Никаких setWebhook/deleteWebhook/getUpdates/sendMessage. Token Bot API шире read-only; ограничения обеспечивает код. Audit hooks, окружение и доверенный прокси могут видеть token URL. Отчёт только derived fields, hashes и pending counts, без исходного URL/token/error text. Не доказательство доставки, secret header, актуального исходного SHA или глобальной сходимости. Не поддерживает custom certificate, split traffic, webhook без явных allowed_updates/max_connections, произвольные endpoints, автоматический откат. Cloudflare live API пока не реализован. Не запускать против production без отдельного основания и одобрения.

## Доказательства

98/98 адресных Linux-тестов (R3 94 + 4 shared loader), исходный R3 7 CLI controls, синтетические данные. Первый перенос в каталог — candidate 0.0.1, полный CI/тег/native и живые API ожидаются. Применение инструментов TESSERA для собственного проекта — #183/#209. Происхождение: опыт 21percent 0.2.10, commit 8feb2f0b22b01021a4f36599bf7335c2f3ff45c8; перенос общих контрактов, не продуктового бота или секретов. [Telegram Bot API](https://core.telegram.org/bots/api) · [Cloudflare deployment list](https://developers.cloudflare.com/api/workers/deployments/methods/list/) · [deployment detail](https://developers.cloudflare.com/api/workers/deployments/methods/get/) · [urllib](https://docs.python.org/3/library/urllib.request.html).
