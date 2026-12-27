# Контракт проверки

[Русский — оригинал](CHECK.md) | [English](CHECK.en.md)

Передай JSON с полями `schema_version: 1`, `snapshot` и `checks`. Ключи checks — catalog, pricing, checkout, delivery, returns, contact. Каждая запись содержит result (PASS, FAIL или UNKNOWN) и evidence (ссылка на проверенное свидетельство без секретов).

Отсутствующие записи и пустые свидетельства дают NOT_VERIFIED. Коды 0, 1, 2 означают PASS_RECORDED, FAIL_RECORDED и NOT_VERIFIED или ошибку. Хеш связывает результат с входом, но не подтверждает истинность свидетельств. Проверяй полноту и актуальность независимо.
