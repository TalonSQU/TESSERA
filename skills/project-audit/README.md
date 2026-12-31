# Project Audit

[**Русский — оригинал**](README.md) | [English — перевод](README.en.md)

**Версия исходников: [0.0.31](VERSION).** Граница каталога 0.1.0: ручной доказательный аудит выбранного проекта без автоматических исправлений. Начать с [SKILL.md](SKILL.md), затем [направления](references/DIRECTIONS.md), [доказательства](references/EVIDENCE.md), [отчёт](references/REPORT.md), [приёмка](references/ACCEPTANCE.md) и [дорожная карта](references/ROADMAP.md). Новая версия требует CI и аннотированного тега.

Устанавливается вся папка навыка по правилам конкретной Agent Skills-системы. P04 явно применён в Codex CLI на каталоге 0.0.172 (pin 0.0.7); автоактивация и полная клиентская приёмка NOT_VERIFIED; нет обязательных сторонних библиотек.

Опциональный помощник [Inventory Engine](references/INVENTORY.md) работает без сети и Git. Linux unit-тесты кандидата Inventory Engine 21/21; историческая Windows-ошибка v0.0.74 (#80) исправлена и принята в нативном CI v0.0.76; TOCTOU остаётся открытым. Не использовать метаданные вместо хеша содержимого.

Из доверенного checkout TESSERA: `python -B tools/run_skill_tests.py --skill project-audit` запускает только тесты Project Audit (из корня каталога). Для отдельного preflight с `--skill`: `python core/release_preflight.py --repo . --skill project-audit --version 0.0.17 --config release-checks-project-audit.json --plan`. `--execute` только с разрешением. Это не требует GitHub, не создаёт тег и не подтверждает поведение агента. Release Core принят в v0.0.70; CI v0.0.78 подтверждён; отдельный запуск preflight не считается доказанным только по общему CI.

Опциональный [Git Inspector](references/GIT_INSPECTOR.md): 13/13 локальных тестов Linux, счётчики статуса и refs без вывода имён и адресов remote. Только доверенный Git checkout. Не заменяет проверку целостности; для проекта без Git используй Inventory Engine и другие доступные доказательства.

Опциональный [Evidence Core](references/EVIDENCE_CORE.md): принимает только явно переданный JSON-реестр и проверяет формат, связи, область и привязку к объявленному снимку. Windows 11 / Python 3.14.3: 15/15 тестов. Не читает проект, не запускает проверки и не удостоверяет источники или факты; CI 45658775191 SUCCESS и точный независимый тег подтверждены; реальный агентный запуск NOT_VERIFIED.

Опциональный [DELTA planner](references/DELTA_PLAN.md) — кандидат, сравнивает два объявленных графа и планирует повторные проверки без переноса evidence. 14/14 изолированных Linux-тестов; полный CI и агентная приёмка открыты.

Опциональный [Semantic Evidence Adapter](references/SEMANTIC_EVIDENCE.md) — кандидат для раздельной оценки CI и машинных отчётов; 46/46 локальных Linux-тестов, точная совместимость формата с Evidence Core. Без сети, записи и автоматической приёмки. Полный CI, тег и native ожидаются.

Опциональный [Test Fixture Integrity](references/FIXTURE_INTEGRITY.md): 22/22 собственных и 2/2 межкомпонентных локальных тестов, точная причина отказа, контроль исходной фикстуры до/после. Без нового тестового фреймворка. Полный CI, тег и native ожидаются.

Опциональный [Semantic Preservation Gate](references/SEMANTIC_PRESERVATION.md) сверяет переданные независимые контроли protocol/SDK/application/storage. Заявленная потеря требует приёмки, не PASS; синтетические сценарии с временной SQLite, реальный producer/native ожидаются.

Опциональный [Runtime Symbol Provenance](references/RUNTIME_SYMBOL.md) сверяет идентичность доверенных Python dataclass и переданные wire-описания; повторное использование наблюдений блокируется. Не доказывает происхождение пакета, фактическое исполнение или независимое получение данных.

Опциональный [Coverage Ledger](references/COVERAGE_LEDGER.md) сверяет предъявленные пофайловые декларации с Inventory Engine. 8/8 адресных Linux тестов и 3/3 проверок композиции; не доказывает содержательный аудит, Windows и native ожидаются.

Сверка переданных байтов доступна через `scripts/verify_coverage_bytes.py`. Для явно разрешённых локальных путей доступен `scripts/local_coverage_bytes.py`. Контракт и ограничения описаны в [Coverage Ledger](references/COVERAGE_LEDGER.md).

Опциональный синтаксический анализ Python описан в [Python stub analysis](references/PYTHON_STUB_ANALYSIS.md).
