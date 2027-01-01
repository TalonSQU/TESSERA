# GitHub Resource Governor — классификация отказа REST API

[**Русский — оригинал**](GITHUB_RESOURCE_GOVERNOR.md) | [English — перевод](GITHUB_RESOURCE_GOVERNOR.en.md)

GR03 / #176. Только advisory. Переиспользует существующее разделение между redacted gh diagnostics и core quota observations; не меняет ни один transport, CI, quota probe или native skill update. Не заменяет общий планировщик задач и не создаёт ещё один механизм блокировки.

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

Изолированный Linux pilot: Python 3.13.5, 12/12 unittest methods PASS, без сети и подменённых зависимостей. Exact source blob 9aac97fd9cf3c6f758e470b215dafeebdd6ef882, test blob 620299446f5413162d11a87f2cfc8c220c40d534; совпали с локальными git hash-object. Полный CI, Windows, actual failed-response adapter и scope identity NOT_VERIFIED. Первоначальный pilot не назначал версию; после приёмки 0.1.38 интегрирован в кандидат 0.1.39. Один integration slot, #159 сохраняет приоритет.

Далее: ограниченный адаптер фиксированных полей реального failed response (без GH_DEBUG=api), отдельная модель scope (user/IP/installation/repository/resource), очередь admission с reserve и freshness; затем независимая двухпроектная приёмка по #176. Никаких новых токенов, изменения квот, обхода ограничений или неподтверждённой автоматизации.

## Интеграция 0.1.39 — advisory queue

Существующие plan_tasks, plan_work и plan_team_work не заменены. `github_rate_response` нормализует только разрешённые поля одного supplied failed REST response, сохраняет дубли при чтении Message.raw_items, отказывает при неоднозначных заголовках; Retry-After поддерживает delta-seconds и строгую IMF-fixdate форму. Никаких raw headers/body в результате. `github_quota_admission.assess` использует declared scope и resource, одно наблюдение на bucket, резерв и ранее оценённые outstanding операции; общий USER для PAT/OAUTH_USER/APP_USER, ACTIONS_REPOSITORY для GITHUB_TOKEN, раздельные declared installation/anonymous и REST resource. Scope UNKNOWN, незавершённый rate failure, неучтённые outstanding, истёкший reset или stale response не превращаются в доступный бюджет; fresh response после cooldown обязателен. Допустимая freshness до 300s — локальная политика, не гарантия GitHub. Разные user entitlement ceilings требуют отдельно доказанной консервативной границы.

`plan_repo_resources.project` принимает существующий team snapshot и explicit effects на задачу, выводит общий repo-<numeric-id>-refs для history CI и ref writers, отказывает при неизвестном эффекте или read-only ref writer. История всех refs остаётся текущим gate; во время её приёмки не менять Git refs, даже в независимой ветке. `review_governor_queue.review` принимает planning, estimates, quota, делегирует выбор existing planner и assess, исключает одну quota-ineligible рекомендацию за проход, сохраняя CI_FAILED как WAIT_OWNER в проекции. Не изменяет исходный snapshot; максимум один отказ на задачу; без оптимальности. Один aggregate primary REST estimate на READY/CI_FAILED remote задачу; multi-bucket операции разбить заранее. GITHUB_TOKEN должен соответствовать всем repository IDs задачи. Локальные paths в разных проектах должны быть namespaced. OFFLINE_ONLY — декларация, не доказательство отсутствия сети. 

Запуск: `python -B tools/review_governor_queue.py --snapshot <private-snapshot.json>` (только bounded read-only CLI), тесты `python -B -m unittest discover -s tests -v`. Входные scope/credentials, freshness, полнота effects, реальные outstanding и actual consumption NOT_VERIFIED. Нет global admission, authenticated reservation, execution/retry authorization, runner budget, транспорта, фоновой работы или защиты от ложной декларации. Реальная квота коннектора неизвестна; /rate_limit отдельно не подменяет заголовки фактического ответа. Не заявлять, что GitHub Actions concurrency блокирует произвольные Git/API writes.

Локальный интеграционный pilot Python 3.13.5 — 62/62 методов PASS (12 classifier + 18 HTTP adapter, из них 2 loopback + 17 quota + 15 composition/CLI), 960 комбинаций бюджета, 128 задач / 127 отказов с offline fallback, 12 ref-write classes, без внешнего API и новых пакетов. Повторно 62/62; все 10 source/test blobs совпали с локальными. Полный exact-source CI ожидается. Реальный derived snapshot 24 строки / 20 Issues: конфликт с history CI отложил integration и выбрал независимые направления; контрфактический завершённый CI при UNKNOWN scope оставил WAIT_SCOPE. Это advisory self-use, не real reservation. Приватные snapshots/paths/отчёты не публикуются. Следующий этап GR04: фактические наблюдения в двух разрешённых проектах и отдельный coordinator, не очередная теоретическая модель. #176 #162 #165 #183.

Источники: [GitHub REST limits](https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api), [best practices](https://docs.github.com/en/rest/using-the-rest-api/best-practices-for-using-the-rest-api), [Actions concurrency](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-workflow-concurrency), [RFC 9110 Retry-After](https://datatracker.ietf.org/doc/html/rfc9110#section-10.2.3). Не заменять observed scope документированными defaults.


## Свидетельства R7 из истории PR

`tools/pr_cycle_evidence.py:measure` принимает предоставленную историю PR и измеряет интервал от явного ready_for_review до merged. Перевод в черновик сбрасывает готовность. При отсутствии событий или неоднозначном порядке результат UNKNOWN. Слияние не подтверждает приёмку продукта. PR, открытый сразу готовым, может не иметь явного события готовности и исключается из измерения. Вызывающая сторона проверяет репозиторий, номер PR, полноту страниц и происхождение данных. Функция не обращается к сети.

GitHub описывает [типы событий](https://docs.github.com/en/rest/using-the-rest-api/issue-event-types) и [запуски workflows](https://docs.github.com/en/rest/actions/workflow-runs). Попытки CI, время jobs, квоты и приёмку собирают отдельно. Для R7 по-прежнему нужны три сопоставимых принятых цикла. Один интервал не подтверждает пропускную способность или квоту.

Запусти `python tools/plan_repo_resources.py --timeline timeline.json` для переданного JSON-массива. Для существующего планирования используй `--tasks`. Размер JSON ограничен существующим лимитом. Оба режима не обращаются к сети и не разрешают выполнение.

## Наблюдаемый отказ CI TESSERA

[Запуск #456](https://github.com/TalonSQU/TESSERA/actions/runs/53197844762), job 164737889396 сообщил HTTP 403, core remaining 0 и reset 1798839294. [Срез решения](audits/github-quota-53197844762.json) передаёт неизвестную область и незавершённое согласование. `assess` вернул WAIT_RATE_RECONCILIATION. Число запросов в очереди условное, полнота outstanding и идентичность бюджета не подтверждены. Повтор и резервирование не разрешены.
