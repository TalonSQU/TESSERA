# Наблюдения проверок PR

[**Русский — оригинал**](CHECK_OBSERVATION.md) | [English — перевод](CHECK_OBSERVATION.en.md)

`python -B scripts/check_observation.py < input.json` разбирает только предоставленные записи. Код 0 означает корректный разбор, включая WAIT_CI и REVIEW_CI. Код 2 означает недопустимый вход. Команда не обращается к GitHub и ничего не объединяет.

Вход содержит три поля:

- `scope` — `repository_id`, `pr_head`, `target_sha`. SHA должны быть полными. Связь target с текущим PR проверяется отдельно.
- `expected` — непустой список пар `name`, `app_id`. Источник политики определяет вызывающая сторона. Проверка не извлекает настройки защиты ветки.
- `observation` — `repository_id`, `target_sha`, `total_count`, `runs`. Каждая запись содержит `id`, `name`, `app_id`, `head_sha`, `status`, `conclusion`. Поле app_id соответствует app.id ответа GitHub. Все страницы должны быть собраны до передачи. Несовпадение числа записей или SHA отклоняется.

SUCCESS_RECORDED требует единственной завершённой успешной записи для каждой ожидаемой пары. WAIT_CI означает незавершённую проверку, REVIEW_CI — иной итог, REOBSERVE — отсутствующую или неоднозначную запись. Neutral и skipped требуют отдельного рассмотрения. Источник, связь SHA с PR и политика остаются NOT_VERIFIED. Commit statuses не проверяются. Перед интеграцией отдельно сверяй текущие PR head/base, требуемые проверки, источник приложения и статусы коммитов. Результат не разрешает merge.

В тесте воспроизводится предоставленная проекция публичного PR #405 на SHA `f0bfecabe45f96a96ff08641c1924ca72dcb0f0a`. Через GitHub connector получены 12 записей check runs, включая завершённый history_ref_snapshot и выполнявшийся history_shard_0. Две ожидаемые пары выбраны для теста, это не политика защиты ветки. Снимок исторический и не отражает текущее состояние PR.

Источники — [GitHub Check Runs API](https://docs.github.com/en/rest/checks/runs) и [проверки защищённой ветки](https://docs.github.com/en/pull-requests/how-tos/merge-and-close-pull-requests/troubleshooting-required-status-checks).
