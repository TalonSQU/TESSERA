# План проверки внедрения

[**Русский — оригинал**](ADOPTION_PLAN.md) | [English — перевод](ADOPTION_PLAN.en.md)

Опциональный помощник `scripts/adoption_plan.py` принимает один UTF-8 JSON из stdin, до 64 KiB. Не обращается к сети, не читает проект, не скачивает и не исполняет внешнее ПО, не изменяет файлы. Формирует только пустой Evidence Core v1 register и отдельный subject. Использовать для одного кандидата и одной стадии, не как второй реестр или обязательный установщик.

Вход содержит ровно шесть полей:

| Поле | Смысл |
| --- | --- |
| schema_version | Целое 1 |
| stage | EXPERIMENT или INTEGRATION |
| as_of | Заявленное время снимка UTC, секунды, формат YYYY-MM-DDTHH:MM:SSZ |
| baseline_sha256 | SHA-256 отдельно сохранённого baseline-манифеста |
| candidate_sha256 | SHA-256 отдельно сохранённого манифеста кандидата |
| context_sha256 | SHA-256 отдельно сохранённого контракта контекста и критериев |

Все три digest — ненулевые 64 строчные шестнадцатеричные цифры. Манифесты должны содержать точные идентичности, исходник/ref/commit/tree и применимые artifact digest, модель/harness/ОС, ограничения, разрешённую область и независимые критерии. Не вычислять digest из произвольной строки вместо фактических манифестов. Помощник не удостоверяет содержимое, независимость, права или наличие этих материалов.

EXPERIMENT создаёт девять обязательных областей: capability_gap, authorized_scope, source_pin, license_review, dependency_review, security_review, compatibility, isolation, recovery_plan. INTEGRATION добавляет comparative_benefit, integration_tests и rollback_test. Ни одна запись не получает PASS. Дополнительные проектные критерии фиксируй в существующем контракте контекста и Evidence Core, не удаляй базовые области. Каждый критерий требует независимой наблюдаемой проверки; scorecard или README не заменяют результат. Стадия и три digest вместе с базовыми критериями образуют subject; его SHA-256 рассчитывается по компактному JSON с сортировкой ключей, ASCII-экранированием, без пробелов и завершающего перевода строки. as_of влияет на срок наблюдения, но не на идентичность subject. При изменении стадии, исходников или контекста не переносить старые записи как новые CHECK.

Выход 0 PLAN_PREPARED — шаблон создан; отдельный объект register можно передать существующему Evidence Core из Project Audit. Храни исходный subject и пустой шаблон отдельно, заполняй только фактическими доказательствами, сохраняй все FAIL, противоречия и пропуски. Перед решением сверяй исходный шаблон, полное множество критериев, scope, fingerprint, актуальность и независимую подлинность наблюдений. REGISTER_VALIDATED означает корректную структуру, не разрешение на внедрение. Exit 2 BLOCKED — невалидный ввод, дубликат ключа или лимит. Всегда authorization_granted=false, acceptance=NOT_VERIFIED, execution=NOT_RUN; выводит только предоставленные digest, фиксированные поля и пустые записи. Не передавай секреты в манифестах и не публикуй внутренние digest без необходимости.

Источники: [GitHub REST rate limits](https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api), [REST best practices](https://docs.github.com/en/rest/using-the-rest-api/best-practices-for-using-the-rest-api), [OpenSSF Scorecard](https://openssf.org/projects/scorecard/), [SLSA v1.2 artifact verification](https://slsa.dev/spec/v1.2/verifying-artifacts). Используем соответствующие контракты и сигналы, не реализуем новый scanner или SLSA verifier и не утверждаем соответствие стандартам.

Адресная Linux fixture: 9/9 PASS, Python 3.13.5, 3.656 с. Дополнительное композиционное испытание 6/6 PASS с точным принятым Evidence Core blob f57005206950aa4a4cc19e6ef463ba81b490cb44: для обеих стадий пустой register даёт только NOT_VERIFIED; синтетический старый fingerprint даёт STALE, пара PASS/FAIL сохраняется как CONFLICTING. Это проверка формата и отрицательных контролей, не реальная оценка внешнего инструмента. Windows, полный CI, native, сетевой acquisition и практический CD08 остаются открытыми. #166 #183.

## Сверка заполненного реестра

Сохрани исходный вывод `adoption_plan.py` отдельно от заполненного register.
Запусти `python -B scripts/adoption_binding.py --plan plan.json --register register.json`.
Помощник пересоздаёт план из его параметров, сверяет snapshot, полный набор
критериев и scope, проверяет ссылки на все записи evidence. Каждая запись должна иметь одну ссылку из соответствующего scope. Неучтённые или неверно назначенные записи отклоняются, чтобы не скрыть отрицательный результат.
Код 0 означает только BINDING_VALIDATED и возвращает SHA-256 реестра.
Код 2 означает BLOCKED. Затем проверь исходный register через
`skills/project-audit/scripts/evidence_core.py --register register.json` из
корня репозитория и отдельно подтверди подлинность источников и полномочия.
Помощник не оценивает доказательства и не разрешает внедрение. При отдельно
установленных навыках используй доверенную копию Evidence Core.

## Публичное наблюдение GitHub

`python -B scripts/github_public.py --repo owner/repository` получает метаданные
явно заданного публичного репозитория и один commit/tree через анонимные GET.
Для выбора ref добавь `--ref <branch-tag-or-sha>`. При полном SHA сверяется ответ.
Перенаправления запрещены. Лимит ответа 1 МиБ, тайм-аут сокета 10 с на запрос,
не более двух запросов. При ограничении соблюдай reset/retry-after, не обходи
лимит. Код 2 означает NOT_VERIFIED. Приватный, удалённый или переименованный
репозиторий не подтверждается этим маршрутом. Это не обход содержимого и не
проверка лицензии, безопасности или полномочий.
[Метаданные](https://docs.github.com/en/rest/repos/repos) ·
[Коммиты](https://docs.github.com/en/rest/commits/commits) ·
[Лимиты](https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api).

## Подготовка решения по проверкам

Сохрани JSON-вывод доверенного Evidence Core в `report.json` для того же
реестра. Запусти `python -B scripts/adoption_review.py --plan plan.json --register register.json --report report.json`.
Помощник сверяет хеш реестра, критерии, ссылки и прямые PASS. При FAIL,
конфликте, устаревшем, косвенном или отсутствующем доказательстве возвращает
REVIEW_REQUIRED (код 2). READY_FOR_REVIEW (код 0) означает готовность к
человеческому рассмотрению. Отчёт и источники нужно проверить независимо.
Ни один результат не выдаёт полномочия на установку или внедрение.
