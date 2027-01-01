# Подключение Microversion Release к мультиагентным системам

[**Русский — оригинал**](INTEGRATION.md) | [English — перевод](INTEGRATION.en.md)

## Единая переносимая основа

Структура навыка `SKILL.md + scripts/ + references/` соответствует соглашению Agent Skills. Нет обязательной зависимости от Codex, DeepSeek Harness, Claude Code, Hermes, MCP, отдельного сервера или сетевой авторизации. Для скриптов проверки нужен Python 3, для тегов Git — установленный Git и соответствующие права.

В разных средах **различаются** папки загрузки навыков, условия обнаружения, доверие к проекту и способ принудительного выполнения. Наличие `SKILL.md` не означает автоматическое исполнение после каждого изменения.

## Минимальные полномочия (LP3)

| Операция | Требуемый доступ и граница |
| --- | --- |
| Расчёт версии | Python, без записи проекта |
| Проверка релизного тега | Чтение выбранного репозитория, доверенный Git |
| Проверки проекта | Только согласованные команды проекта |
| Установка | Явный --apply, запись только нового каталога навыка |
| Коммит и создание тега | Разрешённая запись выбранного репозитория, без изменения существующего тега |
| Публикация | Отдельное разрешение, доверенный remote, минимальный токен |

Поле allowed-tools в [спецификации Agent Skills](https://agentskills.io/specification) экспериментальное и задаёт предварительно одобренные инструменты, а не верхнюю границу разрешений. Не добавляем его ради устранения LP3. Эта таблица описывает намерение, но не устанавливает системный sandbox. Реальные ограничения Codex, Harness и других клиентов нужно проверить отдельно. Хук не заменяет независимую приёмку Git/CI; сбой хука не считается доказательством прохождения проверки.

## Быстрая безопасная установка

Из корня клонированной TESSERA (замените `<project-root>` на каталог целевого проекта):

```bash
python skills/microversion-release/scripts/install.py --platform codex --project-root <project-root>
python skills/microversion-release/scripts/install.py --platform codex --project-root <project-root> --apply
```

Без `--apply` программа **ничего не изменяет** и только показывает путь. С `--apply` копирует целый навык; существующий каталог не перезаписывается, секреты и чужие файлы не затрагиваются.

Варианты: `--platform codex|harness|claude|hermes|shared`. `shared` использует общий для Codex и Hermes проектный каталог `<project-root>/.agents/skills/`. Для нестандартного профиля или других систем задайте явно `--platform generic --target-root <skills-dir> --apply`. Пользовательские установки выполняйте только после проверки активного каталога соответствующей системы.

## Стандартный канал распространения

**Историческая проверка GitHub CLI 2.105.0:** пройдены изолированные проверки CI: `gh skill publish --dry-run`, локальная установка, удалённая установка из публичного каталога по полному тегу/commit SHA и staged re-pin/rollback. Это не доказательство установки и активации в реальном профиле агента. Локальная установка может заменить файлы существующего каталога: сначала проверьте назначение, для обновления используйте отдельный staging. Минимальный установщик на Python остаётся офлайн-резервом и отказывается работать при существующем назначении. Подробности каталога доступны в публичном репозитории TESSERA: [GH_SKILL_INSTALL](https://github.com/TalonSQU/TESSERA/blob/main/docs/GH_SKILL_INSTALL.md).

TESSERA не требует стороннего менеджера навыков. `skills-ref`, NVIDIA SkillEvaluator Tier 1 и статические сканеры относятся к контуру качества разработки, а не к зависимостям среды исполнения. Обязательные платные AI API и оценка Tier 2/3 исключены. Навык содержит собственную [лицензию MIT](../LICENSE.txt); [политика зависимостей каталога](https://github.com/TalonSQU/TESSERA/blob/main/docs/DEPENDENCIES.md) — дополнительное чтение, а не локальное требование установки.

## Codex (OpenAI)

Проект: `<project-root>/.agents/skills/microversion-release/SKILL.md`. Пользовательский уровень: `<user-home>/.agents/skills/microversion-release/SKILL.md`. Codex находит навыки по описанию или через явный выбор в интерфейсе. Используйте его актуальные механизмы загрузки и, при необходимости, проектный `AGENTS.md` для обязанности применять навык. **Загрузка не гарантирует обязательного тегирования** без независимой проверки Git/CI.

Документация: https://developers.openai.com/codex/skills

### Диагностика TD17 (#81)

В исходной сессии Codex, **без изменения её окружения**, выполните:

```bash
python -B scripts/release_tag.py context
```

Запускайте из каталога установленного навыка или укажите путь к проверенной копии. Команда не запускает Git и не требует корня проекта, ничего не записывает. Сохраните только JSON, код выхода, версию клиента и ОС. GIT_CONTEXT_UNSAFE (код 1) — блокировка; NO_BLOCKING_CONTEXT_OBSERVED (код 0) — отсутствие известных блокирующих имён, не подтверждение безопасности. При блокировке не удаляйте переменные и не обходите policy. Согласуйте с владельцем отдельный запуск проверок в доверенной среде вне агента с сохранением действующих ограничений; результаты такого запуска не доказывают совместимость Codex. Ограниченный контракт safe.directory и раздельный сценарий создания владельцем и проверки клиентом описаны в RELEASE_TAGS и ENFORCEMENT. На Windows Codex CLI 0.166.0, точный кандидат 8b06d90cf16ebe48a5a72da43f5a3cbcc1f59cab: создание владельцем, отказ без opt-in, проверка с opt-in и структурный gate прошли в одноразовом репозитории; запись .git/HEAD в sandbox запрещена. UTF-8 вывод Python захватывался как ASCII-совместимый JSON. Реальный Stop hook, Desktop и полная клиентская приёмка остаются открытыми (#81).

## DeepSeek Harness

Проектный каталог: `<project-root>/.dsh/skills/microversion-release/`. Пользовательский — `<DSH_HOME>/skills/microversion-release/`, где `DSH_HOME` определяется реально работающим профилем. Убедитесь, что в конфигурации включены `dsh-skill`, `dsh-skill-filesystem` и потребитель `dsh-tool-skill`. Проверьте видимость навыка в каталоге сессии.

Для **обязательных** проверок перед остановкой агента требуется отдельный проверенный хук Harness, а не только SKILL.md. Не включайте новые плагины без аудита версии и прав.

Документация: https://github.com/deepseek-ai/deepseek-harness/blob/master/packages/skill/skill-filesystem/README.md

## Claude Code (Anthropic)

Проект: `<project-root>/.claude/skills/microversion-release/SKILL.md`. Пользовательский каталог: `<user-home>/.claude/skills/microversion-release/SKILL.md`. Claude может применять навык автоматически по описанию; ручной вызов зависит от версии клиента. Для обязательного контроля добавьте проектные инструкции в `CLAUDE.md` и независимую проверку в CI или Git Hooks. Никаких специальных полей только для Claude в исходном YAML не требуется.

Документация: https://code.claude.com/docs/en/skills

## Hermes Agent (Nous Research)

Проектный каталог: `<project-root>/.hermes/skills/microversion-release/` **или** общий `<project-root>/.agents/skills/microversion-release/`. Пользовательский профиль по умолчанию использует `<user-home>/.hermes/skills/`, но альтернативные профили необходимо проверять отдельно. По требованиям Hermes проектные навыки **не загружаются из неизвестного репозитория без доверия**; решение о доверии принимайте после просмотра файлов, затем в проекте можно выполнить `hermes skills trust`.

TESSERA также подходит для штатного каталога Hermes (tap):

```bash
hermes skills tap add TalonSQU/TESSERA
hermes skills search microversion-release
hermes skills install TalonSQU/TESSERA/skills/microversion-release
```

Команды показаны на основании официального синтаксиса Hermes; установка и обнаружение в конкретном пользовательском Desktop/CLI пока **NOT_VERIFIED**. Проверяйте отчёт сканера безопасности и активный профиль.

Документация: https://hermes-agent.nousresearch.com/docs/user-guide/features/skills

## Другие агенты и оркестраторы

Для среды, поддерживающей Agent Skills, используйте `--platform generic --target-root <skills-dir>`. Для платформ без поддержки стандарта нужна отдельная интеграция, читающая `SKILL.md`, предоставляющая модели документацию и вызывающая детерминированный скрипт проверки перед релизом.

Для нескольких агентов, работающих с одним репозиторием: единый источник версии, сериализация коммитов и релизов, повторная проверка HEAD, запрет перезаписи существующих тегов и совместный контроль средствами CI. Модель и Agent Skills сами по себе не являются системой распределённых блокировок.

## Приёмка интеграции

1. Проверить фактическую версию клиента и корневую папку навыков.
2. Установить весь каталог и убедиться, что навык доступен агенту.
3. Проверить вычисление `0.0.99 → 0.0.100` для незавершённой задачи.
4. В **изолированном тестовом репозитории Git** выполнить релиз `0.1.0`: реальные проверки, содержательный коммит, аннотированный тег и `release_tag.py verify`.
5. Убедиться, что отсутствующий/неправильный тег даёт `BLOCKED / RELEASE_NOT_TAGGED`.
6. Отдельно проверить автоматическую активацию, если она требуется: наличие навыка не доказывает её.
7. Не объявлять все платформы проверенными только по одному успешному CI.

## Официальные источники

- https://agentskills.io/specification
- https://developers.openai.com/codex/skills
- https://code.claude.com/docs/en/skills
- https://github.com/deepseek-ai/deepseek-harness/blob/master/packages/skill/skill-filesystem/README.md
- https://hermes-agent.nousresearch.com/docs/user-guide/features/skills

Кандидат обязательного исполнения T13: [Completion Gate и Guarded Run](ENFORCEMENT.md). Внешний контроль обязателен, Stop — дополнительная обратная связь; реальные Codex/Harness NOT_VERIFIED. Не включать в продуктивном профиле до приёмки.

Кандидат защиты контекста нативных фикстур: setup изменяющих Git unit tests отклоняет наследуемые имена Git_* кроме GIT_PAGER до создания временного каталога или запуска Git. Production-политика и полномочия не изменяются. Не очищать окружение ради PASS. Позитивные реальные Git-тесты выполнять из обычного доверенного терминала с естественно допустимым контекстом; FIXTURE_GIT_CONTEXT_UNSAFE означает BLOCKED, не клиентскую приёмку. Синтетическая Linux-проба двух временных репозиториев подтвердила, что Git -C не предотвращает перенаправление локальной записи config через GIT_DIR; неполная индексированная пара вызвала exit 128. Это доказательство риска фикстуры, не причина каждого ERROR из отчёта владельца. Новый regression test требует CI.
## Дополнительная граница TD17 — кандидат 27.11.2026

При изучении source v0.0.91 найден реальный пробел: release_tag отвергал известные перенаправления, но мог молча отбрасывать другие Git_* ограничения, например GIT_ALLOW_PROTOCOL/GIT_PROTOCOL_FROM_USER, GIT_NO_LAZY_FETCH или GIT_OPTIONAL_LOCKS. Теперь все неизвестные/несогласованные GIT_* имена блокируют вызов (фиксированная метка GIT_CONTEXT_OTHER, без произвольного имени и значений); только явно передаваемые identity names и неиспользуемый GIT_PAGER допускаются. Сохраняется XDG_CONFIG_HOME (путь protected global config) в tag и completion gate; локальный tag child явно запрещает Git lazy-fetch/protocol access и terminal prompt. Это не сетевой sandbox для доверенных внешних signing helpers. Не менять среду Codex и не разрешать wrapper policy по догадке. [Git environment](https://git-scm.com/docs/git), [protected config](https://git-scm.com/docs/git-config). Добавлены 3 regression methods и усилен existing env test; полный CI и реальный клиент требуют проверки. #81 OPEN, никаких новых полномочий.

Изолированное доказательство на Linux: exact release_tag.py blob 0131746a5a60597860a796e471956cd86fcf443b совпал с GitHub; четыре отдельные probe tests PASS (Python 3.13.5, Git 2.47.3, 1.097 s). 7 unsafe name subcases отказали до вызова Git, CLI redaction PASS, allowlist/defaults PASS. Реальный одноразовый repo использовал приватный синтетический XDG global config в временном каталоге: restrictive inherited protocol BLOCKED без тега, затем с естественно допустимым контекстом создан, независимо проверен и повторно подтверждён annotated v0.1.0 только fixture, exact HEAD и чистое дерево, tagger из XDG config. Не менялись host Git config или production env; patch.dict только в тестовом процессе. Это отдельные probes, не полный unit suite или actual Codex/Harness. Completion gate source/test также обновлены, native/full CI pending. Старый agent-pilot-readiness head d7cd15a80d45dd6e7c74ae813406a9a4c6eb6281 сохранён вторым parent, unique historical docs сверить перед auto-delete; общая версия ещё не назначена. #81 OPEN.
