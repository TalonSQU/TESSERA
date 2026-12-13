# Доказательная приёмка и QA

[**Русский — оригинал**](ACCEPTANCE_AND_QA.md) | [English — перевод](ACCEPTANCE_AND_QA.en.md)

Предпочитай действующий журнал и реальные тесты проекта. При необходимости локальный CLI из каталога навыка:

```console
python -B scripts/flow_parity.py init --out flow.json --name "Example"
python -B scripts/flow_parity.py validate flow.json --json
python -B scripts/flow_parity.py cases flow.json
python -B scripts/flow_parity.py report flow.json --json
python -B scripts/flow_parity.py gate flow.json --json
```

`init` создаёт только новый намеренно неполный файл в существующем контролируемом каталоге. CLI не ходит в сеть и не запускает приложение. `validate` проверяет структуру и взаимные связи, `cases` выводит идеи, `report` резюмирует записи, `gate` проверяет записанные must-have, тесты и ручные аттестации. Код 0 у gate не разрешает выпуск; `release_authorized=false`, `execution=NOT_RUN`, `evidence_authenticity=NOT_VERIFIED` всегда. Используй Project Audit Evidence Core для привязки отдельных критериев к точному снимку, если нужен доказательный реестр; не заменяй его этим JSON.

Формат schema_version 1: project, reference {label,basis}, sources, features, flows, tests, evidence, review. ID SRC-/FEAT-/FLOW-/TEST-/EV- с 3–5 цифрами. Источник: kind owned/authorized/public, locator, observed_on; authorized требует permission_note. Функции: title, priority must/should/could, status planned/partial/verified/blocked/out_of_scope, source_ids, evidence_ids; out_of_scope требует notes и недопустим для must. Сценарий: title, steps, expected, feature_ids, test_ids. Тест: flow_id, status not_run/passed/failed/blocked, evidence_ids. Доказательство: kind test/manual/artifact, locator, summary. Review: approved_for_release boolean, security_review/license_review not_run/passed/failed. Verified и passed требуют ссылки; тест и сценарий должны ссылаться друг на друга. Каждый must должен быть verified, связан со сценарием и иметь общий ID доказательства с passed-тестом этого сценария. Это проверка заявленных связей, не проверка содержимого файлов или отдельных утверждений.

Лимит 1 MiB, глубина 64, до 1000 записей на группу и ссылок в списке. Дубликаты ключей, ошибочные ссылки, невалидные даты и несогласованные связи отклоняются. Код 2 — неверный вход, 3 — валидный manifest с заблокированным recorded gate; report может вернуть 0 при BLOCKED. Приватный реестр и вывод сохраняй только в разрешённой области. Создание не перезаписывает файл и проверяет известные symlink/reparse ancestors, но не является песочницей, атомарной транзакцией или защитой от враждебной гонки.

QA локальной реализации: положительный/отрицательный исход, пустые/некорректные/длинные/Unicode входы, повторные действия, потеря связи, ограниченный доступ, сохранение после перезапуска, поддерживаемая ОС и viewport, доступные роли. N/A только с обоснованием. S1 — потеря данных/безопасность, S2 — основной сценарий без обходного пути, S3 — есть обходной путь, S4 — косметика. Не выдумывай дефекты. Публикация требует самостоятельной проверки и полномочия.
