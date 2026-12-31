# Repository Workflow

[**Русский — оригинал**](README.md) | [English — перевод](README.en.md)

**Версия исходников: [0.0.21](VERSION).** Граница каталога 0.1.0: ручное планирование и проверяемые рекомендации для локального Git и GitHub. Начать с [SKILL.md](SKILL.md); [процесс](references/WORKFLOW.md), [задачи](references/TASKS.md), [CI](references/CI.md), [долг](references/DEBT.md), [приёмка](references/ACCEPTANCE.md), [дорожная карта](references/ROADMAP.md). Планировщик не исполнитель и не блокировка; новая версия требует CI и аннотированного тега.

Опциональный Python планировщик работает только с явно предоставленным снимком. Windows 11 / Python 3.14.3: 17/17 тестов. Планировщик не проверяет истинность доказательств и не блокирует запись; реальные агентные оценки остаются NOT_VERIFIED. Навык не требует платных API, внешней БД или сервиса-оркестратора.

Из доверенного checkout TESSERA: `python core/release_preflight.py --repo . --skill repository-workflow --version 0.0.7 --config release-checks-repository-workflow.json --plan`. План ничего не исполняет и не создаёт тег.

Опциональный кандидат [Worktree Inventory](references/WORKTREE_INVENTORY.md) сверяет два переданных бинарных снимка, не вызывает Git и не удаляет ветки. 21/21 изолированных Linux-тестов (Git 2.47.3), включая реальную одноразовую Git fixture. Полный CI и Windows нового модуля открыты.

[ScopeAnchor — контракт задачи](references/TASK_CONTRACT.md) — опциональный офлайн helper, шаблон, структурная проверка и компиляция для явной передачи. 27/27 адресных Linux-тестов, полный CI/native ожидаются. Не доказывает семантику, полномочия или исполнение.

[Version Boundary Coverage](references/COVERAGE_PROFILE.md) — опциональная сверка переданного профиля и результатов между версиями; не доказательство исполнения или эквивалентности; CI ожидается.

Переносимое продолжение: `python scripts/plan_tasks.py --tasks snapshot.json --cycle --research-stream research` (если явно задан такой поток). Навык содержит тот же алгоритм бюджета записи, что адаптер каталога. См. [TASKS](references/TASKS.md); без сети и автоматического исполнения.

Канонический снимок GitHub: `python -B scripts/task_snapshot.py --input capture.json` сверяет две переданные проекции Issues/PR и использует существующий планировщик. См. [TASKS](references/TASKS.md); без автоматического сбора, полномочий или исполнения.

[Наблюдения проверок PR](references/CHECK_OBSERVATION.md) разбирают предоставленные проверки без полномочий на merge.

[Сбор проверок PR](references/CHECK_OBSERVATION.md) использует существующий транспорт gh и повторно сверяет метаданные PR.

[Привязка проверок к задачам](references/CHECK_OBSERVATION.md) учитывает предоставленные проверки PR.
