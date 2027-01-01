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

[Установка](UPDATE.md) · [Каталог](CATALOG.json) · [Архитектура](https://github.com/TalonSQU/TESSERA/blob/main/docs/ARCHITECTURE.md) · [Документация](https://github.com/TalonSQU/TESSERA/blob/main/docs/INDEX.md) · [Безопасность](https://github.com/TalonSQU/TESSERA/blob/main/SECURITY.md)

### Установить через Codex

Отправь Codex одну из просьб с этой ссылкой:

- «Установи TESSERA глобально» — все навыки и маршрутизатор.
- «Установи глобально Project Audit и Project Cleanup» — только эти навыки и маршрутизатор.
- «Установи Repository Workflow в этот проект» — в указанный проект.

Codex сверяет проверенный тег каталога и версии выбранных навыков. Совпадающие
установки пропускаются, конфликтующие файлы сохраняются. После установки открой
новый сеанс Codex. Подробности и ограничения — в [порядке установки](UPDATE.md#новая-установка-для-codex).

<!-- tessera:status:start -->
Версия исходников: `0.3.17`. Навыков в каталоге: 15. Версия исходников сама по себе не подтверждает публикацию.
<!-- tessera:status:end -->

**Подтверждённый публичный immutable [Release 0.3.2](https://github.com/TalonSQU/TESSERA/releases/tag/v0.3.2)** (проверено 01.01.2027). См. [примечания к выпуску](https://github.com/TalonSQU/TESSERA/blob/v0.3.2/docs/RELEASE_NOTES_0_3_2.md). Исторический тег v0.1.0 не был опубликован.

## 01 / Каталог навыков

| Навык | Назначение | Версия каталога и поддержка |
| --- | --- | --- |
| [Capability Discovery](skills/capability-discovery/README.md) | Исследование внешних возможностей, gap matrix и план доказательств внедрения | 0.0.6 — кандидат; реальный внешний эксперимент не подтверждён |
| [Customer Value Assessment](skills/customer-value-assessment/README.md) | Денежные потоки, TCO, ROI и доказательный пилот | 0.0.6 — кандидат; реальная клиентская приёмка ожидается |
| [Commercial Readiness](skills/commercial-readiness/README.md) | Проверка коммерческой готовности и сценариев роста | 0.0.9 — кандидат |
| [Deep Research](skills/deep-research/README.md) | Исследование источников, карта тезисов и противоречий | 0.0.6 — кандидат; фактическое исследование и native требуют приёмки |
| [Design Direction](skills/design-direction/README.md) | Дизайн, визуальная полировка, цветовой контракт, архив PNG и локальный UI-каталог и интерактивные фигуры | 0.0.21 — кандидат; native и production не подтверждены |
| [FlowParity](skills/flow-parity/README.md) | Функциональный паритет, пользовательские сценарии, доказательная приёмка | 0.0.2 — принят в каталог; native discovery не подтверждён |
| [Integration Operations](skills/integration-operations/README.md) | Сверка интеграций, ограниченное чтение Telegram Bot API, Cloudflare deployments и Mutation Recovery | 0.0.3 — проверенный pin; live/native не подтверждены |
| [Microversion Release](skills/microversion-release/README.md) | Микроверсии, обязательные аннотированные Git-теги релизов, переносимость между агентами | 0.0.17 — проверка рубежа .99 и ручного запроса выпуска |
| [Naming Studio](skills/naming-studio/README.md) | Нейминг, технические идентификаторы и проверка коллизий в предъявленном снимке | 0.0.3 — кандидат; внешняя доступность и native не подтверждены |
| [Photo Collage Print](skills/photo-collage-print/README.md) | Фотоколлажи из оригинальных фото, контроль DPI, SHA-256 и офлайн-экспорт | 0.0.13 — кандидат; визуальная и печатная приёмка отдельно |
| [Project Audit](skills/project-audit/README.md) | Доказательный аудит, инвентаризация, семантика и сверка пофайлового охвата | 0.0.35 — кандидат; без автоматических исправлений |
| [Real Asset Composer](skills/real-asset-composer/README.md) | Обрезка, поворот и ограниченные преобразования RGB-фото с проверкой пикселей | 0.0.5 — кандидат; визуальная приёмка отдельно |
| [Repository Workflow](skills/repository-workflow/README.md) | Локальный Git и GitHub, независимые задачи, CI, интеграция, технический долг и ScopeAnchor | 0.0.28 — кандидат; переносимое продолжение, контракт задач, диагностика origin и покрытия, пилот gh и планирования |
| [Project Bootstrap](skills/project-bootstrap/README.md) | Требования, безопасный план создания файлов и проверяемый MVP | 0.0.6 — кандидат; реальная агентная приёмка ожидается |
| [Project Cleanup](skills/project-cleanup/README.md) | Инвентаризация, безопасная очистка локального проекта и GitHub, контроль роста | 0.0.21 — кандидат; инвентаризация, REVIEW-план и сверка recovery-манифестов и политика корня и сравнение роста, путей вывода и сроков хранения |

В таблице указаны текущие pins каталога. Pin сам по себе не подтверждает публичный Release или клиентскую приёмку. См. [переход FlowParity](https://github.com/TalonSQU/TESSERA/blob/main/docs/FLOWPARITY_MIGRATION.md) и [исторические клиентские испытания](https://github.com/TalonSQU/TESSERA/blob/main/docs/AGENT_PILOT.md).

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

TESSERA предоставляет переносимые инструкции и проверяемые локальные помощники для доверенных проектов с ручным контролем. Автоматическая активация, production-обновление профиля и нативная приёмка требуют отдельных доказательств. См. [границы испытаний](https://github.com/TalonSQU/TESSERA/blob/main/docs/AGENT_PILOT.md) и [критерии выпуска](https://github.com/TalonSQU/TESSERA/blob/main/docs/RELEASE_0_1_0.md).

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

[Воспроизводимый ZIP и attestation](https://github.com/TalonSQU/TESSERA/blob/main/docs/TRUSTED_BUILD.md) · [Проверка содержимого ZIP](https://github.com/TalonSQU/TESSERA/blob/main/docs/CATALOG_VERIFICATION.md) · [CI и защита GitHub](https://github.com/TalonSQU/TESSERA/blob/main/docs/GITHUB_SECURITY.md) · [История версий](https://github.com/TalonSQU/TESSERA/blob/main/CHANGELOG.md).

Проверки безопасности относятся к точному запуску CI и коммиту. Исторический подписанный ZIP и замечания Raw Tier 1 не подтверждают безопасность нового пакета. См. [обзор безопасности](https://github.com/TalonSQU/TESSERA/blob/main/docs/SKILLSPECTOR_REVIEW.md) и [защиту GitHub](https://github.com/TalonSQU/TESSERA/blob/main/docs/GITHUB_SECURITY.md).

## 05 / Разработка и участие

[Документация](https://github.com/TalonSQU/TESSERA/blob/main/docs/INDEX.md) · [Дорожная карта](https://github.com/TalonSQU/TESSERA/blob/main/docs/ROADMAP.md) · [Правила разработки](https://github.com/TalonSQU/TESSERA/blob/main/AGENTS.md) · [Как участвовать](https://github.com/TalonSQU/TESSERA/blob/main/CONTRIBUTING.md) · [Сообщить о проблеме безопасности](https://github.com/TalonSQU/TESSERA/blob/main/SECURITY.md).

Каталог и навыки имеют отдельные версии; аннотированные теги создаются только после обязательного CI. Не изменяйте опубликованные теги. Русский — основной язык, английский перевод синхронизируется.

MIT · [Лицензия](LICENSE) · [Профиль разработчика](https://github.com/TalonSQU)
