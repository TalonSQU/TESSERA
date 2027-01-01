# TESSERA

Экспериментальный [модуль интерактивных SVG-фигур](https://github.com/TalonSQU/TESSERA/tree/main/tools/interactive-figures)
доступен в исходном репозитории.

[**Русский — оригинал**](README.md) | [English — перевод](README.en.md)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/TalonSQU/TalonSQU/5a14d0c06cb521ee8b1f6b3025f6df5028301068/assets/projects/tessera-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="https://raw.githubusercontent.com/TalonSQU/TalonSQU/5a14d0c06cb521ee8b1f6b3025f6df5028301068/assets/projects/tessera-light.svg">
  <img src="https://raw.githubusercontent.com/TalonSQU/TalonSQU/5a14d0c06cb521ee8b1f6b3025f6df5028301068/assets/projects/tessera-dark.svg" alt="TESSERA — Agent Skills / Git / CI" width="100%">
</picture>

**Библиотека независимых навыков для AI-агентов.** Версионируйте проекты, проверяйте факты, планируйте работу и контролируйте рост репозитория. Переносимый формат [Agent Skills](https://agentskills.io/), Python standard library, Git; без обязательных платных API и сервиса-оркестратора.

[Установка](UPDATE.md) · [Каталог](CATALOG.json) · [Архитектура](https://github.com/TalonSQU/TESSERA/blob/v0.1.1/docs/ARCHITECTURE.md) · [Границы поддержки](https://github.com/TalonSQU/TESSERA/blob/v0.1.1/docs/RELEASE_0_1_0.md) · [Безопасность](https://github.com/TalonSQU/TESSERA/blob/v0.1.1/SECURITY.md)

### Установить через Codex

Отправь Codex одну из просьб с этой ссылкой:

- «Установи TESSERA глобально» — все навыки и маршрутизатор.
- «Установи глобально Project Audit и Project Cleanup» — только эти навыки и маршрутизатор.
- «Установи Repository Workflow в этот проект» — в указанный проект.

Codex сверяет проверенный тег каталога и версии выбранных навыков. Совпадающие
установки пропускаются, конфликтующие файлы сохраняются. После установки открой
новый сеанс Codex. Подробности и ограничения — в [порядке установки](UPDATE.md#новая-установка-для-codex).

**0.1.1 — [первый подтверждённый публичный immutable Release](https://github.com/TalonSQU/TESSERA/releases/tag/v0.1.1).** Версия исходников: [VERSION](VERSION). [GitHub Releases](https://github.com/TalonSQU/TESSERA/releases) — публикацию подтверждают только immutable Release и проверенный аттестованный ZIP. Тег 0.1.0 сохранён как исторический непубликованный кандидат. Проверенная база навыков: v0.0.133, main CI 48159272514, attempt 2 SUCCESS.

## 01 / Каталог навыков

| Навык | Назначение | Версия каталога и поддержка |
| --- | --- | --- |
| [Capability Discovery](skills/capability-discovery/README.md) | Исследование внешних возможностей, gap matrix и план доказательств внедрения | 0.0.6 — кандидат; реальный внешний эксперимент не подтверждён |
| [Customer Value Assessment](skills/customer-value-assessment/README.md) | Денежные потоки, TCO, ROI и доказательный пилот | 0.0.5 — кандидат; реальная клиентская приёмка ожидается |
| [Commercial Readiness](skills/commercial-readiness/README.md) | Проверка коммерческой готовности и сценариев роста | 0.0.9 — кандидат |
| [Deep Research](skills/deep-research/README.md) | Исследование источников, карта тезисов и противоречий | 0.0.6 — кандидат; фактическое исследование и native требуют приёмки |
| [Design Direction](skills/design-direction/README.md) | Дизайн, визуальная полировка, цветовой контракт, архив PNG и локальный UI-каталог и интерактивные фигуры | 0.0.19 — кандидат; native и production не подтверждены |
| [FlowParity](skills/flow-parity/README.md) | Функциональный паритет, пользовательские сценарии, доказательная приёмка | 0.0.2 — принят в каталог; native discovery не подтверждён |
| [Integration Operations](skills/integration-operations/README.md) | Сверка интеграций, ограниченное чтение Telegram Bot API, Cloudflare deployments и Mutation Recovery | 0.0.3 — проверенный pin; live/native не подтверждены |
| [Microversion Release](skills/microversion-release/README.md) | Микроверсии, обязательные аннотированные Git-теги релизов, переносимость между агентами | 0.0.16 — проверка рубежа .99 и ручного запроса выпуска |
| [Naming Studio](skills/naming-studio/README.md) | Нейминг, технические идентификаторы и проверка коллизий в предъявленном снимке | 0.0.3 — кандидат; внешняя доступность и native не подтверждены |
| [Photo Collage Print](skills/photo-collage-print/README.md) | Фотоколлажи из оригинальных фото, контроль DPI, SHA-256 и офлайн-экспорт | 0.0.12 — кандидат; визуальная и печатная приёмка отдельно |
| [Project Audit](skills/project-audit/README.md) | Доказательный аудит, инвентаризация, семантика и сверка пофайлового охвата | 0.0.32 — кандидат; без автоматических исправлений |
| [Real Asset Composer](skills/real-asset-composer/README.md) | Обрезка, поворот и ограниченные преобразования RGB-фото с проверкой пикселей | 0.0.5 — кандидат; визуальная приёмка отдельно |
| [Repository Workflow](skills/repository-workflow/README.md) | Локальный Git и GitHub, независимые задачи, CI, интеграция, технический долг и ScopeAnchor | 0.0.26 — кандидат; переносимое продолжение, контракт задач, диагностика origin и покрытия, пилот gh и планирования |
| [Project Bootstrap](skills/project-bootstrap/README.md) | Требования, безопасный план создания файлов и проверяемый MVP | 0.0.5 — кандидат; реальная агентная приёмка ожидается |
| [Project Cleanup](skills/project-cleanup/README.md) | Инвентаризация, безопасная очистка локального проекта и GitHub, контроль роста | 0.0.18 — кандидат; инвентаризация, REVIEW-план и сверка recovery-манифестов и политика корня и сравнение роста, путей вывода и сроков хранения |

Таблица соответствует текущему CATALOG.json; четыре исторических pin сохранены, добавлены FlowParity, Design Direction, Integration Operations, Deep Research, Project Bootstrap, Customer Value Assessment, Naming Studio и Capability Discovery. [Переход FlowParity](https://github.com/TalonSQU/TESSERA/blob/main/docs/FLOWPARITY_MIGRATION.md): канонический источник — TESSERA, отдельный пилот заменён обычным использованием владельцем; исходный репозиторий удалён владельцем (owner report + API 404, #203 закрыта). Опубликованный Release v0.1.1 не включает восемь новых навыков. Microversion Release изменён документально; Project Audit дополнен опциональным семантическим адаптером. Клиентские испытания относятся к исторической базе v0.0.133. Используйте новые pin только после проверки CI и аннотированных тегов. [Исторические pin и SHA](https://github.com/TalonSQU/TESSERA/blob/v0.1.1/docs/AGENT_PILOT.md).

## 02 / Быстрый старт

1. Выберите навыки в [CATALOG.json](CATALOG.json) точного проверенного тега; не используйте плавающий main.
2. После независимой проверки ZIP распакуйте его в новый пустой каталог. Скопируйте **всю папку** выбранного навыка в поддерживаемый project-local skill root (например `.agents/skills` для Codex); не перезаписывайте существующие навыки. [Установка и ограничения](UPDATE.md). Не используйте gh skill install в рабочем профиле: даже --dir пишет пользовательский lockfile.
3. Откройте свежий сеанс совместимого агента и явно попросите применить навык. Проверяйте область проекта и результат независимо. В Codex CLI на 0.0.132 наблюдались обнаружение четырёх навыков и P01–P04; полная автоактивация не подтверждена.
4. Для Git-операций и записи файлов требуются доверенная среда и отдельное разрешение владельца; при неизвестном Git-контексте остановитесь.

Пример самостоятельного калькулятора, без записи:

```bash
python skills/microversion-release/scripts/next_version.py 0.0.99 --mode work
python skills/microversion-release/scripts/next_version.py 0.0.100 --mode release
```

Ответы: `0.0.100` и `0.1.0`. Расчёт номера не подтверждает выпуск.

Поиск по локальному каталогу без установки и сетевых запросов

```bash
python -B tools/catalog_index.py search "аудит проекта" --limit 3
python -B tools/catalog_index.py search "audit project architecture risks" --limit 3
python -B tools/catalog_index.py search project-audit --limit 1 --json
```

Поиск сопоставляет слова запроса с именами, описаниями и доступными английскими
переводами навыков. JSON содержит
каталожный pin, версию локального исходника и совпавшие слова. Результат
помогает выбрать навык и не подтверждает происхождение или разрешение установки.
Явно отрицательные части, начинающиеся с «не», `do not`, `don't` или `not` и
отделённые точкой с запятой, исключаются из поиска. «Не только» и `not only`
сохраняются. Остальные формулировки по-прежнему обрабатываются лексически.

## 03 / Границы первого релиза

Линия 0.1.x — каталог переносимых инструкций и проверяемых локальных помощников для доверенных проектов, с ручным контролем. НЕ система обязательного исполнения, sandbox, автоматический менеджер обновлений или универсальный агент. Guarded Run, Stop hooks, автоактивация, изоляция профиля, production update/rollback и реальная очистка остаются экспериментальными; не включайте их в рабочем профиле. Claude Code/Hermes/Harness не объявляются полностью принятыми. [Матрица испытаний](https://github.com/TalonSQU/TESSERA/blob/v0.1.1/docs/AGENT_PILOT.md) · [Критерии выпуска](https://github.com/TalonSQU/TESSERA/blob/v0.1.1/docs/RELEASE_0_1_0.md).

## 04 / Доказательства и проверка

Linux/Python 3.13 и Windows/Python 3.14 — проверенные CI-среды; это не сертификация всех ОС и клиентов. Для разработчиков из доверенного checkout:

```bash
python tools/validate_skills.py
python tools/check_public_paths.py
python tools/check_translations.py
python tools/check_repository_version.py
python -m unittest discover -s tests -v
python tools/run_skill_tests.py
```

[Воспроизводимый ZIP и attestation](https://github.com/TalonSQU/TESSERA/blob/v0.1.1/docs/TRUSTED_BUILD.md) · [Проверка содержимого ZIP](https://github.com/TalonSQU/TESSERA/blob/v0.1.1/docs/CATALOG_VERIFICATION.md) · [CI и защита GitHub](https://github.com/TalonSQU/TESSERA/blob/v0.1.1/docs/GITHUB_SECURITY.md) · [История версий](https://github.com/TalonSQU/TESSERA/blob/v0.1.1/CHANGELOG.md).

Исторический подписанный ZIP v0.0.21 независимо проверен; доказательство не переносится на новый пакет. Raw Tier 1 policy не пройдена: замечания не подавляются, ограничения описаны в [security review](https://github.com/TalonSQU/TESSERA/blob/v0.1.1/docs/SKILLSPECTOR_REVIEW.md). Проверки не являются гарантией отсутствия уязвимостей.

## 05 / Разработка и участие

[Документация](https://github.com/TalonSQU/TESSERA/blob/v0.1.1/docs/INDEX.md) · [Дорожная карта](https://github.com/TalonSQU/TESSERA/blob/v0.1.1/docs/ROADMAP.md) · [Правила разработки](https://github.com/TalonSQU/TESSERA/blob/v0.1.1/AGENTS.md) · [Как участвовать](https://github.com/TalonSQU/TESSERA/blob/v0.1.1/CONTRIBUTING.md) · [Сообщить о проблеме безопасности](https://github.com/TalonSQU/TESSERA/blob/v0.1.1/SECURITY.md).

Каталог и навыки имеют отдельные версии; аннотированные теги создаются только после обязательного CI. Не изменяйте опубликованные теги. Русский — основной язык, английский перевод синхронизируется.

MIT · [Лицензия](LICENSE) · [Профиль разработчика](https://github.com/TalonSQU)
