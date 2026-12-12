# GitHub Resource Governor — классификация отказа REST API

[**Русский — оригинал**](GITHUB_RESOURCE_GOVERNOR.md) | [English — перевод](GITHUB_RESOURCE_GOVERNOR.en.md)

GR03 / #176. Кандидат, только advisory. Переиспользует существующее разделение между redacted gh diagnostics и core quota observations; не меняет ни один transport, CI, quota probe или native skill update. Не заменяет общий планировщик задач и не создаёт ещё один механизм блокировки.

`tools/github_rate_failure.py:classify_failure` принимает только нормализованные данные одного неуспешного REST-ответа: status, evidence, observed_at, now, read_only, optional remaining/reset/retry_after, secondary_reported. Время — целые секунды UTC epoch, retry_after — целые секунды задержки. HTTP_RESPONSE и CLI_REPORTED не взаимозаменяемы: текстовый статус CLI не связывается с заголовками или результатом отдельного GET rate_limit. Явное сообщение secondary должен подтвердить будущий проверяемый адаптер того же ответа; сам модуль не проверяет происхождение входа.

| Вход | Результат |
| --- | --- |
| 403/429 + remaining=0 того же ответа | PRIMARY_EXHAUSTED; срок — более поздний из reset и retry-after, если представлены |
| 403/429 + явно наблюдавшееся сообщение secondary | SECONDARY_REPORTED; retry-after или минимум 60 секунд при отсутствии заголовка; при одновременном primary учитываются оба ограничения |
| 429 без уточнения | RATE_UNSPECIFIED; не устанавливает тип лимита |
| 403 без установленной причины | RATE_OR_ACCESS_UNKNOWN; retry-after учитывается только как время, а не доказательство причины |
| CLI-reported status | REPORTED_STATUS_ONLY; без присоединения чужих заголовков |
| 503 с retry-after | SERVICE_UNAVAILABLE; срок учитывается, но не как доказательство quota |

Срок рассчитывается от момента наблюдения ответа, а не текущего вызова. Истечение срока не означает доступность или право повтора. При отсутствии reset нельзя объявлять primary budget восстановленным. Неопределённая операция записи требует reconciliation, даже после срока ожидания. Всегда scope UNKNOWN, retry_authorized=false, execution_authorized=false, automatic_retry=false. Нет вывода raw headers/body, credential identity, сетевых запросов, sleep, изменения CI или глобальной резервации.

Источники, проверенные 13.12.2026: [rate limits](https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api), [troubleshooting](https://docs.github.com/en/rest/using-the-rest-api/troubleshooting-the-rest-api), [best practices](https://docs.github.com/en/rest/using-the-rest-api/best-practices-for-using-the-rest-api). GitHub рекомендует serial queue и ограниченный backoff. Этот модуль намеренно не реализует повторы. 403/429 и отдельный положительный core snapshot не доказывают secondary limit; предыдущие CI failures остаются без установленной причины.

Изолированный Linux pilot: Python 3.13.5, 12/12 unittest methods PASS, без сети и подменённых зависимостей. Exact source blob 9aac97fd9cf3c6f758e470b215dafeebdd6ef882, test blob 620299446f5413162d11a87f2cfc8c220c40d534; совпали с локальными git hash-object. Полный CI, Windows, actual failed-response adapter и scope identity NOT_VERIFIED. Кандидат не назначает версию: один integration slot, #159 сохраняет приоритет.

Далее: ограниченный адаптер фиксированных полей реального failed response (без GH_DEBUG=api), отдельная модель scope (user/IP/installation/repository/resource), очередь admission с reserve и freshness; затем независимая двухпроектная приёмка по #176. Никаких новых токенов, изменения квот, обхода ограничений или неподтверждённой автоматизации.
