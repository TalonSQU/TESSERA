# Проверка свидетельств оформления заказа

[Русский — оригинал](CHECKOUT.md) | [English](CHECKOUT.en.md)

Запусти `python scripts/checkout_assurance.py --input <observations.json>`. Передай JSON с `schema_version: 1`, `snapshot` (полный SHA-1 или SHA-256), `mode` и `observations`. Режимы — `manual_order` и `online_payment`. Каждое наблюдение содержит `snapshot`, `result` (PASS, FAIL или UNKNOWN) и `evidence` (непубличная ссылка или идентификатор свидетельства без секретов).

Обязательные сценарии для обоих режимов

- server_recalculates — сервер пересчитывает цену из доверенного каталога.
- order_review — покупатель видит состав, сумму и может исправить данные до подтверждения.
- invalid_input — сервер отклоняет неверные данные, интерфейс сообщает об ошибке.
- duplicate_submit — повторная отправка не создаёт второй заказ.

Для online_payment дополнительно требуются payment_verified (сервер проверяет статус), payment_replay (повторное уведомление не исполняет заказ дважды) и payment_amount_currency (проверяются сумма, валюта и ID заказа).

Отсутствующее свидетельство или UNKNOWN дают NOT_VERIFIED, другая ревизия даёт STALE. Код 0 означает PASS_RECORDED, 1 — FAIL_RECORDED, 2 — неполные данные или ошибку. Вход ограничен 64 KiB, результат содержит его SHA-256. Проверка не запускает приложение и не подтверждает подлинность свидетельств. Не создавай реальные заказы или платежи без разрешения. Для сквозного маршрута используй FlowParity и реальные тесты проекта. Рекомендации по оплате — [OWASP](https://cheatsheetseries.owasp.org/cheatsheets/Third_Party_Payment_Gateway_Integration_Cheat_Sheet.html), доступные уведомления — [W3C](https://www.w3.org/WAI/tutorials/forms/notifications/).
