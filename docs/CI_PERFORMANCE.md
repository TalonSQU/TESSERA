# Производительность CI TESSERA

[**Русский — оригинал**](CI_PERFORMANCE.md) | [English — перевод](CI_PERFORMANCE.en.md)

## Разделение Windows unit suite

В PR #317 windows_skill_checks занял 721 с, включая 436 с для unit suite
каталога, 119 с для тестов навыков и 151 с для проверки pins. Кандидат
переносит только unit suite в windows_unit_checks. Тесты навыков и реальные
проверки pins остаются вместе. Обе Windows jobs сохраняют закреплённую
подготовку, сверку SHA и обязательный gate validate. Расчётный критический
путь Windows составляет около 436 с плюс подготовка, с учётом очереди runner
и разброса времени. Реальные скорость и стоимость требуют запуска CI. Профиль применяется с 0.2.38.

## Первый кандидат T19.02

Перенос пары host/Docker Gitleaks history в независимую job history_checks. Остальные прежние проверки остаются в catalog_checks. Обе запускаются на том же GitHub SHA с полной историей, без persist credentials, с прежними pinned Actions и обязательным Docker preflight. Образ и бинарник закреплены прежними хешами. Не использовать кеши отчётов и не исключать blobs. Host/container сравнивают один снимок достижимых локальных refs внутри history job; неполученные remote refs не покрыты. Дублируется только минимальная подготовка, не сам аудит.

Обязательный check сохраняет имя validate: всегда запускается и требует result=success от обеих jobs. Отказ, отмена и пропуск обязательной группы не удовлетворяют gate. tag_microversion сохраняет needs: validate. Проверки существующего workflow и закреплённых Actions актуализированы, добавлены регрессионные сценарии. Результат CI нового кандидата пока NOT_VERIFIED. Не назначать корневую микроверсию до интеграционного слота.

Baseline main 45568501762: 943 с; история 488 с. PR 45569400436: 700 с; история 345 с. Идеальный расчёт без дополнительных расходов — max(488,455)=488 с и max(345,355)=355 с; не прогноз фактической скорости. Два runner могут ждать очередь, подготовка и рост каталога влияют на время. Приёмка: сравнить реальные p50/p95 и очередь/runner-minutes по сопоставимым запускам, подтвердить обязательность обеих групп и тег. Если нет выигрыша — измерить причину, не усложнять систему ради количества jobs.

Локальный контроль Bash (25.11.2026): все 16 сочетаний success/failure/cancelled/skipped — PASS, только success/success принят; отсутствие каждой из двух переменных отвергнуто (2/2). Это проверка логики команды, не доказательство планирования GitHub. В CI добавлен повторяемый контроль и проверка named jobs в Release Core.

## T19.03 — второй кандидат параллелизма

Из main v0.0.69 (CI 45584865396): 625 с до validate, catalog 621 с, history 401 с. Четыре самостоятельных шага Gitleaks source/path заняли 111+66+25+25=227 с; интегрированный NVIDIA Tier 1 (129 с) остаётся в catalog. Перенос только четырёх шагов в source_secret_checks, сохраняя host/container пары в одной job, точный SHA, полный checkout, pinned Gitleaks и Docker preflight; каталог сохраняет Gitleaks для интегрированного Tier 1 и проверки Go. История и tag job побайтово не меняются. Итоговый validate требует успеха трёх групп. В тестах предусмотрены 64 комбинации статусов (4³) и три отсутствующих переменных, контроль обязательного source scope, трёх групп в независимом отчёте. Старые две группы сохраняют совместимость отчётов; наличие source job требует обе исходные группы. Без проверки исторической конфигурации отсутствие целой новой группы в подложных данных API этим отчётом не обнаруживается; реальный gate обязателен. Теоретический максимум без накладных расходов: max(621−227,401,227)=401 с, не прогноз. Третий runner увеличивает расходы и может ждать очередь; принять только после реального CI и измерения. NOT_VERIFIED, версия ещё не назначена.

## 08.12.2026 — запас времени истории перед первым релизом

PR #144, run 48145038014: HISTORY_TIMEOUT при 480 с. Такой же класс отказа на PR #142. Host budget 660 с, container 660 с, job 25 мин: 1500−660−660=180 с резерва. Охват, pinned binary, host/container parity и обязательность validate не меняются. Новый CI необходим.

## Восстановление main CI 0.1.10 (10.12.2026)

[Run 48631632079](https://github.com/TalonSQU/TESSERA/actions/runs/48631632079), exact main `7d2b5286c3f13b77c9e95abe6871ae57fd720862`: host history scan завершился за 564,18 с (разница timestamps начала двух шагов); isolated scanner serial, 2304/2423 blobs за 626,86 с, отказ HISTORY_CONTAINER_BATCH_TIMEOUT на последнем пакете при общем лимите 660 с. Фактическое покрытие и parity не подтверждены; v0.1.10 отсутствует, не создавать тег задним числом. Линейная оценка для верхней границы 2560 объектов: 626,86 × 2560 / 2304 ≈ 696,51 с, не гарантия длительности (разный размер и содержимое). Адресный recovery candidate 0.1.11: общий isolated deadline 840 с, host 660 с, job 28 мин (1680−660−840=180 с резерва), per-container 300 с, CPU/RAM limits, byte/blob limits, scanner config, all reachable UTF-8 blobs, negative fixtures, host parity и все required gates сохранены. Не повторять тот же запуск без изменения причинного фактора. Новый CI обязателен. Это увеличение предельного времени, а не ускорение или подтверждённая готовность. Долг: измерить рост истории и исследовать ускорение с сохранением эквивалентной полноты/изоляции до достижения 2560 blob cap. Черновик historical pins сохранён отдельно, следующий номер назначать только от восстановленной main.

## 14.12.2026 — этап 1 точного witness refs (#165/#176)

Baseline v0.1.40, main `61c2da516e46e7491891212e6026e6bbc093d892`, [run 49168909420](https://github.com/TalonSQU/TESSERA/actions/runs/49168909420), 8/8 SUCCESS. Полное время 650 с, сумма jobs 2384 с (39,73 runner-минуты, не billing). Catalog 625 с, Windows 501 с, history shards 432/491 с, source 311 с. Критический путь — catalog.

Кандидат переиспользует Git runner и blob validator, связывает local ref names/raw OIDs/symbolic targets + HEAD и сверяет frozen OID roots с полным прежним `--all HEAD`. Shard schema 2 содержит digest refs; старые/смешанные receipts и дрейф refs даже при одинаковом blob snapshot отвергаются. Дополнительные worktrees блокируются в sharded scope, не сужаются молча. Non-sharded baseline сохранён. Лимиты и обязательные host/Docker gates не ослаблены; возможна дополнительная стоимость Git plumbing. 15 локальных Git fixtures (Python 3.13.5, Git 2.47.3) 0,804 с, fixture validator, не полный production gate. Измерить exact PR/main CI и p50/p95 на сопоставимых запусках.

Ограничения: независимые наблюдения в каждом checkout, а не один trusted producer; нет атомарного remote lock и защиты от A→B→A между наблюдениями, нет отдельной привязки run ID/attempt. Не сканируются unfetched refs/unreachable objects; cooperative refs freeze сохраняется. Следующий этап — same-run producer, run/attempt binding и freshness перед тегом. Полный CI кандидата NOT_VERIFIED.

## Infrastructure Drift Gate (#165/#183)

Вход существующего процесса приёмки: `tools/ci_evidence.py`, чистая функция `classify(contract, reports)`. Независимо заданный contract содержит scope (repository_id, run_id, attempt — положительные целые; source_sha, workflow_sha — 40 hex; contract_sha — 64 hex), groups (ID сравнительной группы → список ID реплик), environment_fields, artifact_ids и max_attempts (1–3, включая первую попытку). Report содержит id, тот же scope, product (PASS/FAIL/UNKNOWN по отдельному критерию, не exit code job), environment (точный набор полей, ASCII), artifacts (точный набор ID → SHA-256). Только сравнение внутри группы; совпадение разных ОС не требуется. До 128 ожидаемых и 256 переданных записей. Сравнение структурированных наблюдений, не распознавание текста логов.

PRODUCT_FAILURE, ARTIFACT_MISMATCH, INFRASTRUCTURE_DRIFT, INCOMPLETE_EVIDENCE не скрывают друг друга; пропущенный, дублирующий, неизвестный, устаревший или относящийся к другой попытке отчёт блокирует приёмку. Смешанные причины требуют REVIEW_EVIDENCE. Только чистое расхождение среды допускает рекомендацию RECOMMEND_FULL_RERUN в пределах установленного заранее max_attempts; после исчерпания — RETRY_BUDGET_EXHAUSTED. Не изменять исходный контракт, не перезапускать только failed job при обязательной общей попытке, не делать пустые коммиты. Функция не проверяет достоверность входа, байты артефактов, фактическое состояние GitHub или внешний бюджет других run ID, не запускает CI, не выдаёт полномочия; MATCH_RECORDED не заменяет обязательный CI. До реального повтора нужна независимая актуальная проверка exact SHA, workflow, попытки, разрешений и общего бюджета; не считать новый run ID сбросом бюджета.

Практический случай: tinvest-devkit PR #56, run 49606920545, attempt 1 — 4 producer jobs success, comparator failure (runner environment mismatch). В отчётах Windows различаются image_version 20261213.340.1 и 20261207.335.1 при равных записанных SHA-256 двух пакетов внутри ОС. Attempt 2 — все 5 jobs success без смены SHA. Скачивались отчёты, не wheel bytes. См. [GitHub reruns](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/re-run-workflows-and-jobs), [runner images](https://github.com/actions/runner-images). Кандидат: 8/8 локальных тестовых методов, Linux Python 3.13.5; Windows и интеграция в конкретный workflow ожидаются.


## Кандидат параллельных проверок SkillSpector и NVIDIA

В [CI 52292739490](https://github.com/TalonSQU/TESSERA/actions/runs/52292739490) для main `f84cafc` catalog_checks занял 1341 с. По timestamps интегрированный NVIDIA Tier 1 занял 481 с, SkillSpector на хосте 183 с и Docker parity 195 с. Исторические части заняли 838 и 845 с. Кандидат переносит пару SkillSpector в обязательный skillspector_checks, интегрированный Tier 1 в отдельный обязательный integrated_nvidia_checks. Хост и Docker остаются на одном runner с прежними проверками и закреплёнными зависимостями. Ускорение и расход runner-минут требуют измерения точного CI. Профиль выбирается по VERSION проверяемого коммита.

## Четыре части истории — кандидат

[PR #315, run 52297559421](https://github.com/TalonSQU/TESSERA/actions/runs/52297559421): history shards заняли 672 и 1095 с против 838 и 845 с в [baseline 52292739490](https://github.com/TalonSQU/TESSERA/actions/runs/52292739490). Перекос увеличил критический путь. Четыре независимых runner сохраняют общий лимит 5120 blobs и 128 MiB, host/Docker parity и полную сверку receipts. Реальное ускорение не подтверждено. Порог 0.2.34 выбран после приёмки 0.2.33. В [main CI 52306296805](https://github.com/TalonSQU/TESSERA/actions/runs/52306296805) части заняли 866 и 1117 с. Сравнение разных запусков не гарантирует ускорения.

CI [PR #317](https://github.com/TalonSQU/TESSERA/actions/runs/52311127027) подтвердил четыре receipts, но итоговый job не получил три корня снимка после удаления веток во время запуска. Сохраните refs, содержащие корни активного снимка, до завершения его CI. При недоступном корне проверка блокируется с `HISTORY_SNAPSHOT_ROOT_UNAVAILABLE`; она не заменяет снимок текущими refs. Ускорение требует успешного повторного CI.
## Кандидат разделения NVIDIA Tier 1

В [CI 52339261508](https://github.com/TalonSQU/TESSERA/actions/runs/52339261508)
integrated_nvidia_checks занял 675 с, из них интегрированный вызов 621 с.
В [CI 52336593353](https://github.com/TalonSQU/TESSERA/actions/runs/52336593353)
соответствующие значения составили 668 и 611 с. Обход 15 навыков выполнялся
последовательно. В первом запуске catalog_checks занял 509 с, самый долгий
исторический shard — 567 с, skillspector_checks — 554 с. Во втором исторический
shard занял до 571 с. Эти времена ограничивают возможный выигрыш.

Кандидат делит отсортированный список навыков на две непересекающиеся части.
Каждая часть выполняет прежние проверки и контрольные примеры в отдельном
задании. Обязательный validate проверяет успех обеих частей. Результат по
времени и расходу runner-минут требует измерения в CI. Граница профиля 0.2.51
предварительная и должна совпасть с версией интеграции.
