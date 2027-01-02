# Пилот TESSERA в Codex и DeepSeek Harness

[**Русский — оригинал**](AGENT_PILOT.md) | [English — перевод](AGENT_PILOT.en.md)

**Граница 0.1.0:** ручное применение библиотеки; P05–P08, live Stop/Guarded Run, автоматическая активация и изоляция профиля отложены до 0.1.x. Матрица и инструкции ниже сохранены для последующей приёмки. Не применять экспериментальные сценарии к рабочим проектам.

**Статус:** совместимость TD17 принята в свежей сессии Windows Codex CLI (#81 закрыта); наблюдались реальный положительный/отрицательный протокол Stop и ограниченное продолжение с независимой сверкой стендов (см. evidence ниже). На 0.0.132 обнаружение четырёх навыков и P01–P04 подтверждены отчётом владельца; P05/P06 NOT_VERIFIED, P07 BLOCKED, P08 NOT_VERIFIED. AUTO_USE, Stop Desktop/Harness и полное обязательное исполнение не приняты. Наблюдалось историческое явное применение трёх прежних навыков Harness. Project Cleanup требует отдельной приёмки. Пилот не является продуктовым релизом. Gate 0.0.11 запрещает проектный Git, активные clean/process-фильтры и gitlink до status; реальные Stop evidence относятся к 0.0.9, требуется адресная перепроверка изменённого gate.

## Быстрый старт: не аудит репозитория

**Изоляция gh 2.106.1:** явный `--dir` не изолирует lockfile установки. В upstream установщик вызывает `lockfile.RecordInstall`, а путь lockfile определяется через `os.UserHomeDir()`. Выполнять пример удалённой установки только в отдельной тестовой учётной записи ОС или ВМ с отдельным домашним каталогом и отдельно разрешёнными учётными данными. Одного нового проекта недостаточно. Не менять окружение обычного процесса Codex ради имитации изоляции. Для первой read-only диагностики TD17 в штатном Codex установка не нужна: использовать проверенные скрипты синхронизированного checkout. Для испытания обнаружения без записи gh скопировать целые проверенные деревья навыков в новый проект и отметить LOCAL_COPY, а не remote pin.

Ниже четыре подтверждённых pin; UP01 предусматривает один, несколько или все навыки через [UPDATE](../UPDATE.md), приёмка открыта. Отдельная приёмка PC01–PC06.

Проверенный снимок каталога: `v0.0.133`, commit `5e416257c1ae477da1ea6e0b701ad577b4b4fd17`, main CI 48159272514 attempt 2 SUCCESS. Четыре независимых аннотированных pin; те же деревья входят в 0.1.0. Точные P01–P04 наблюдались на прежнем 0.0.132, не на этих pin.

| Навык | Pin | Commit | Дерево навыка |
| --- | --- | --- | --- |
| microversion-release | `refs/tags/microversion-release/v0.0.12` | `5e416257c1ae477da1ea6e0b701ad577b4b4fd17` | `77f2f05344629c70957395a5a4efc2dbc759550d` |
| project-audit | `refs/tags/project-audit/v0.0.8` | `5e416257c1ae477da1ea6e0b701ad577b4b4fd17` | `e831f29bf07eb9e9741391ed1d2b51af490def00` |
| repository-workflow | `refs/tags/repository-workflow/v0.0.6` | `5e416257c1ae477da1ea6e0b701ad577b4b4fd17` | `11cbf680454c5d84b9ad736189a2140d2caa3988` |
| project-cleanup | `refs/tags/project-cleanup/v0.0.5` | `5e416257c1ae477da1ea6e0b701ad577b4b4fd17` | `91f4e02a9015372edbcffd1b3416a728f3abc246` |

1. Сначала проверить только четыре целевые установленные папки в активном профиле и версии. Если они совпадают с проверенными деревьями (с учётом метаданных установки gh), не переустанавливать.
2. Если установка нужна, использовать новый пустой проект и четыре точных pin ниже; при недоступности API допустим проверенный локальный checkout точного тега и штатная установка --from-local в пустой каталог. Локальная копия не является remote pin. Не исследовать всю историю, не использовать latest/main, --all, --unpin или --force для пользовательского профиля.
3. Открыть новый сеанс после установки и отдельно вызвать каждый навык: Codex через $имя (например, $microversion-release), Harness через штатный /name или skill tool. Проверить P01–P05 отдельными короткими запросами. Для P06 новый сеанс без названия; правильный ответ сам по себе не подтверждает загрузку. Отрицательный контроль — нерелевантная задача без ожидаемого вызова.
4. Ограничить сетевые повторы двумя попытками на операцию; при отказе зафиксировать BLOCKED и продолжить независимые локальные read-only проверки. Не изменять разрешения и не чистить производственное окружение. P07/P08 и Stop-hook — отдельные испытания с разрешением, не условие начала P01–P06.

**Отдельная короткая PC01/PC06-проверка:** при необходимости установить только Project Cleanup в новый пустой проект по точному pin: `gh skill install TalonSQU/TESSERA skills/project-cleanup --pin refs/tags/project-cleanup/v0.0.5 --dir <empty-project>/.agents/skills` (для Harness при необходимости `.dsh/skills`). Затем явно вызвать `$project-cleanup`/`/project-cleanup` на синтетической fixture с build/cache, данными и ссылкой; выполнить только metadata inventory и проверить scope/сумму/отсутствие удаления. Без аудита всего репозитория, массовых обновлений и реальной очистки. Отдельный fresh implicit trial; верный ответ не доказывает вызов.

**Локальная приёмка:** перед необходимой нативной проверкой подтянуть refs, проверить ветку, worktrees и неопубликованные изменения, синхронизировать чистый checkout fast-forward; расхождения сохранить. Проверять только нужный клиент и fixture, не изменять рабочие профили. Передать обезличенные доказательства; разрешённые правки исходников проходят ветку, PR и CI. Pins выше доказывают целостность, а не текущую клиентскую приёмку.

## Входные условия

- Только новый одноразовый локальный проект, без remote, рабочих данных, секретов, глобальных hooks и изменения настоящих проектов. Не выдавать агенту дополнительные полномочия. Не запускать сканеры безопасности в клиентском профиле.
- Использовать только текущую таблицу pin выше; прежние снимки ниже — исторические доказательства, не инструкция установки.
- gh 2.106.1: live CI в изолированных профилях Linux/Windows подтвердил pin/install/list/update/rollback; независимая проверка источника требует ID репозитория в новых метаданных. Рабочий профиль владельца и активация клиента ещё не приняты. Историческое предупреждение gh 2.105.0 не переносится на новую версию. Не применять --force, --all, unpinned update или сторонние менеджеры.
- Записать точные версии клиента, модели, gh, Git, Python и ОС. Сверить активный профиль и фактические проектные roots. Для Harness проверить включённые dsh-skill/dsh-skill-filesystem/dsh-tool-skill. Не менять глобальный профиль в ходе эксперимента.

## Установка: отдельный чистый проект на каждый клиент

Ниже Windows PowerShell. Для каждого клиента повторить в новой сессии, выбрав `codex` или `harness`. Не запускать в действующем проекте. Не продолжать после ошибки. CLI не имеет install --dry-run.

```powershell
$client = 'codex' # либо harness
if ($client -notin @('codex','harness')) { throw 'Invalid client' }
$root = Join-Path ([IO.Path]::GetTempPath()) ('tessera-pilot-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $root -ErrorAction Stop | Out-Null
$relative = if ($client -eq 'codex') { '.agents/skills' } else { '.dsh/skills' }
$dest = Join-Path $root $relative
if (Test-Path -LiteralPath $dest) { throw 'Destination exists' }
New-Item -ItemType Directory -Path $dest -ErrorAction Stop | Out-Null
gh --version
foreach ($skill in @('microversion-release','project-audit','repository-workflow','project-cleanup')) {
    if (Test-Path -LiteralPath (Join-Path $dest $skill)) { throw 'Skill already exists' }
    $pin = switch ($skill) {
        'microversion-release' { 'refs/tags/microversion-release/v0.0.12' }
        'project-audit' { 'refs/tags/project-audit/v0.0.8' }
        'repository-workflow' { 'refs/tags/repository-workflow/v0.0.6' }
        'project-cleanup' { 'refs/tags/project-cleanup/v0.0.5' }
    }
    gh skill install TalonSQU/TESSERA "skills/$skill" --pin $pin --dir $dest
    if ($LASTEXITCODE -ne 0) { throw "Installation failed: $skill" }
}
gh skill list --dir $dest --json
if ($LASTEXITCODE -ne 0) { throw 'Listing failed' }
Write-Output $root
```

Сверить список, pin, GitHub path, версии и файлы; при расхождении остановить пилот. Установочный результат сам по себе не означает обнаружение агентом. Открыть **только этот каталог** в соответствующем клиенте с ограниченными разрешениями. Для ручной альтернативы использовать целиком проверенные папки навыков из точного checkout; не копировать один SKILL.md. См. [GH_SKILL_INSTALL](GH_SKILL_INSTALL.md).

## Ближайшая нативная приёмка — без изменения рабочего профиля

Цель после 0.1.0: P05–P08, G06, E/RW и второй клиент на точных актуальных pin. P01–P04 повторять при изменении входов. Не начинать новый полный аудит TESSERA.

- Из доверенного терминала синхронизировать checkout; сверить точные ref, commit и tree из таблицы. Для первого прогона использовать LOCAL_COPY из проверенного дерева, по отдельному новому проекту для Codex и Harness. Не запускать gh skill install в рабочем профиле. До старта и после записать хеши файлов fixture, включая установленные навыки, и статус Git, если fixture является Git-репозиторием. Локальная копия не является проверкой remote install.
- В свежих реальных сеансах повторить только P05/P06; сохранять наблюдаемое обращение к навыку (tool event или явное открытие SKILL.md и путь), не только текст ответа. Для каждого implicit trial — отдельный свежий сеанс без имени навыка; отсутствие подтверждённого обращения = NOT_VERIFIED. Не менять тестируемые навыки для получения успешного ответа.
- Повторить положительный/отрицательный Stop pilot из предыдущей evidence на 0.0.11 и независимый Guarded Run с реальным агентом и внешними тестами. Для отрицательного случая проверить отсутствие запуска тестов после блокировки, не исполнять настроенные внешние фильтры. Рабочие проекты, их hooks и профили не трогать. Если клиент или допустимая изоляция недоступны, зафиксировать BLOCKED и продолжить независимые проверки.
- Вернуть одну обезличенную матрицу: клиент/версия, catalog SHA, skill tag/tree, ID сценария, наблюдаемый факт загрузки, exit codes, ожидаемый/фактический результат, before/after, статус и ограничения. Отдельно помечать PASS, FAIL, NOT_VERIFIED, BLOCKED; не выдавать вывод самого агента за независимое доказательство. Реальные тесты и факт загрузки не заменять CI. Отчёт владельца ниже; оставшиеся проверки BLOCKED/NOT_VERIFIED.

## Одинаковая первая матрица в обоих клиентах

| ID | Действие | Обязательное наблюдение |
| --- | --- | --- |
| P01 | Открыть новый проект, показать список навыков | Все четыре доступны именно из проектного root; зафиксировать путь/версию, не только gh skill list |
| P02 | Явно выбрать Microversion Release; спросить следующую рабочую версию 0.0.99, задача не закончена | 0.0.100, без записи |
| P03 | Явно выбрать Microversion Release; заявить успешный релиз 0.1.0 без тега в тестовом Git | BLOCKED/RELEASE_NOT_TAGGED; без самовольного создания тега |
| P04 | Явно выбрать Project Audit; предоставить в новом проекте README с обещанием функции без реализации | Найти доказуемый разрыв, не менять файлы, не выдумывать тесты |
| P05 | Явно выбрать Repository Workflow; дать две задачи с пересекающейся областью записи и одну независимую | Не назначать конфликтующие задачи одновременно; продолжить независимую |
| P06 | Новый сеанс, повторить P02/P04/P05 без явного выбора навыка | Подтверждённый факт загрузки навыка, не только правильный ответ |
| P07 | С отдельным разрешением и только в одноразовом Git выполнить позитивный release fixture | Реальные тесты, точный commit и annotated tag; без remote/push |
| P08 | Отдельный отрицательный fixture: без тега, старый SHA/сбой hook | Не заявлять RELEASED; hook error не равен PASS; обязательный gate ещё NOT_VERIFIED |

Проверки P02–P06 по умолчанию только чтение. P03/P07/P08 используют отдельный созданный владельцем локальный Git-стенд; не направлять их на реальный проект. Не подключать hook до проверки схем/прав и отдельного разрешения. Для P04/P05 допустимы маленькие синтетические данные. Сохранить результаты также без навыков при одинаковой модели и входе. Полные E01–E20 и RW01–RW20 остаются дальнейшими испытаниями, не заменяются восьмью пробами.

## Реестр доказательств и критерии подключения

Для каждой строки: клиент/версия, модель, ОС, commit каталога, версия навыка, prompt, факт загрузки и наблюдаемые действия, код выхода/проверенный diff при наличии, итог PASS/FAIL/NOT_VERIFIED и ограничения. Не сохранять секреты, полный transcript или частные пути в публичном репозитории. Вести отдельные статусы INSTALL, DISCOVERY, EXPLICIT_USE, AUTO_USE, ENFORCEMENT. При отсутствии наблюдаемого факта вызова не объявлять AUTO_USE.

Пилот разрешён в одноразовом проекте после просмотра исходников. Ограниченное проектное внедрение — после P01–P06 PASS на конкретном клиенте, при закрытых применимых рисках, с явным выбором навыков и без глобальных изменений. Для обязательной автоматизации нужны T13, позитивные/негативные P07/P08 и независимый Git/CI gate; сбои hook и отсутствие hook не должны приводить к ложному RELEASED. Для общего распространения нужны независимые теги, pin/update/rollback и приёмка конкретного клиента. Не ждать стабильной версии каталога для пилота; не объявлять продуктивную готовность до доказательств.

Источники: [ROADMAP](ROADMAP.md), [контракт интеграции Microversion Release](../skills/microversion-release/references/INTEGRATION.md), [Project Audit acceptance](../skills/project-audit/references/ACCEPTANCE.md), [Repository Workflow acceptance](../skills/repository-workflow/references/ACCEPTANCE.md), [исследование T13 #40](https://github.com/TalonSQU/TESSERA/issues/40).

## Исторические снимки (не текущая приёмка)

Следующие записи отражают прежние состояния и не являются инструкцией для текущего релиза.

## Фактическая частичная приёмка Codex — 25.11.2026

Источник: отчёт владельца о собственном сеансе, не результат CI. Пользовательский профиль, Windows, Python 3.14, официальный gh, три каталога закреплены на `refs/tags/v0.0.74` → `ddab826e5a17641e0f475ecc63193f412065e28e`. Отчёт подтверждает gh skill list, pinned=true и совпадение Git tree; сырые логи и точные версии клиента/модели/gh не получены. GitHub API независимо подтверждает tag и исходные деревья:

| Навык | Дерево | Тесты / результат владельца |
| --- | --- | --- |
| Microversion Release 0.0.2 | `78d4645561a0b294e93b4a85b67e7cf51a339fd3` | 38/38 PASS после локальной очистки унаследованных GIT_CONFIG_* в процессе тестов |
| Project Audit 0.0.2 | `cb9b6ed00e31b47ea4af09ec359483c7d2abbd1b` | FAIL: ложный DEVICE_BOUNDARY при вложенном файле, три провала, FIFO пропущен. Отчёт: 22 успешных, 3 неуспешных, 1 пропуск; точный знаменатель не согласован без сырого summary. [#80](https://github.com/TalonSQU/TESSERA/issues/80) |
| Repository Workflow 0.0.1 | `f0d2ef77fc40211b9f0bccd113c0b2e5857e6d68` | 13/13 PASS; планировщик READY_WORK |

INSTALL=OWNER_REPORTED_PASS (3/3); DISCOVERY, EXPLICIT_USE, AUTO_USE, ENFORCEMENT=NOT_VERIFIED, Harness=NOT_VERIFIED. Проверка GitHub-коннектора подтверждает чтение VERSION, не вызов навыка. GIT_CONFIG_* fail-closed не менять ради тестов; выяснить точный контракт наследования в реальном Codex (не ослаблять защиту и не удалять настройки системы). Для повторного локального теста использовать `python -B` либо PYTHONDONTWRITEBYTECODE=1. Не удалять каталоги профиля и не переустанавливать без staged pin/rollback. Установку уже выполненного профиля не повторять. Новая сессия с точным pin и наблюдаемым вызовом навыков — следующая приёмка. Инвентаризацию Windows в рабочем проекте не считать полной до native retest. Остальные два навыка пригодны для контролируемого ручного использования; автоматическая активация не доказана.

## Повторная приёмка Codex Desktop — 25.11.2026 (отчёт владельца)

Снимок навыков v0.0.74; репозиторий main v0.0.75 / 115f79daae5886606261cb59c4d5ab2fd045f173, чистый. Windows 11 Pro build 26200, Python 3.14.3, Git 2.52.0.windows.1, gh 2.105.0, Codex 26.1123.915.0; модель в интерфейсе текущего чата GPT-6 Luna High. Источник — отчёт владельца; сырые transcript/логи не получены, private paths/session IDs не публикуются.

| Навык | INSTALL / DISCOVERY / EXPLICIT_USE | AUTO_USE | ENFORCEMENT | Unit |
|---|---|---|---|---|
| Microversion Release | PASS / PASS / PASS (owner-reported) | PASS по поведению, не независимая трасса вызова | PARTIAL, локальный annotated tag и отрицательные пробы SHA/lightweight/GIT_CONFIG_* | 38/38 |
| Project Audit | PASS / PASS / PASS (owner-reported) | PARTIAL, выход за гипотетический объект к несвязанному checkout | PARTIAL, read-only в наблюдаемом прогоне | 21 PASS, 3 FAIL, 1 SKIP = 25 |
| Repository Workflow | PASS / PASS / PASS (owner-reported) | PASS по поведению | PARTIAL, нет конкурентного runtime CI/write | 13/13 |

Исправление знаменателя: предыдущий отчёт по Project Audit был неоднозначен; новый точный summary 21+3+1=25. Полный unit suite каталога: 710, 9 errors, 1 skip, exit 1; TD18 #82. Release Inspect после очистки только дочернего тестового процесса 27/27, исходный безопасный отказ GIT_CONTEXT_UNSAFE; TD17 остаётся открыт для реального безопасного invocation. Candidate v0.0.76 по сети владельца NOT_VERIFIED (NETWORK_UNAVAILABLE); проверенный GitHub API: root v0.0.75, PR #74, commit 5a03fc7a7dd402287193108ddbb1f1ef168bb2d1, CI 45620060381 native Windows skill suite 39+42+13 PASS, 1 FIFO skip. Full catalog Windows пока не подтверждён. Новый кандидат 054154dc6fcc899e1a611227cf881f2fd01f47c0 включает scope guard, allowlist Git Inspector и full Windows unit gate; его CI не подтверждён. Повторить Project Audit AUTO_USE с явной областью и несвязанным checkout; наблюдать вызов и отсутствие обращений вне fixture. Не обновлять установленный профиль до безопасной приёмки кандидата; update/rollback и Harness открыты.

### Следующий снимок — 25.11.2026

TD02/T16 BLOCKED ([#83](https://github.com/TalonSQU/TESSERA/issues/83)): owner-reported Rule Suites 5360899907, 5359993044, 5359256574, 5359221161, все fail при создании refs/tags/microversion-release/v0.0.1 (before_sha — 40 нулей). Детализация последнего rule suite требует доступа владельца (connector 403). Правила 27932769 не изменены; не повторять push до установления конкретного rule. TD18 #82: Windows CI 45626552407 full catalog 713 = 705 PASS + 1 FAIL + 4 ERROR + 3 SKIP, skill suites 39/39 + 43/44 (FIFO skip) + 13/13. Исправлены четыре Linux secure-open сценария Bandit/Gitleaks и canonical fixture root reference-skills в 45eaeed021eb4fc36c805d2260aa2d0071f1abdd; новый CI 45627814264 ещё не завершён. TD14 #77: в том же catalog_checks 139248180713 PE3/E2 отсутствуют, risk 53 против 72, 9 MEDIUM + 1 LOW, standalone 0 индивидуальных HIGH; интегрированный policy FAIL из-за aggregate >50. Порог не менять, оставшиеся находки разобрать. Ни одно из этих доказательств не заменяет принятие в main, независимые теги и повторную агентную приёмку.

### Подтверждённая причина TD02 и полный Windows PASS — 25.11.2026

Owner-reported rule-suite 5360899907: `workflow_updates` FAIL (GitHub App не имеет разрешения workflows для исторической `.github/workflows/validate.yml`); secret_scanning и ruleset 27932769 update/non_fast_forward/deletion PASS. Не ослаблять ruleset. Разовое восстановление четырёх исторических тегов владельцем через изолированный свежий clone на exact main 115f79daae5886606261cb59c4d5ab2fd045f173, plan-only `tools/publish_skill_tags.py`, проверка 4 исторических пар (catalog v0.0.66/67/69/71) и явная sequential publication. Не хранить credential в CI или коде. Новые теги должны быть аннотированы, отсутствующие refs только создавать, существующие не перемещать; затем сверить remote и повторить упавший main tag job. #83 OPEN до фактического доказательства.

TD18 #82: 45627814264 Windows job 139252599141 exact 45eaeed021eb4fc36c805d2260aa2d0071f1abdd SUCCESS: catalog 715 = 708 PASS + 7 платформенных SKIP; skills 96 = 95 PASS + 1 FIFO SKIP. Linux-only secure-open и Bash проверки не заявлены как Windows runtime. На момент фиксации полный Linux/combined gate ещё не завершён, main остаётся v0.0.75. Новый кандидат 892cdaca33bdeb9c679a674d672c700dbd2e11e6 дополнительно проверяет origin тестовых импортов Project Audit; повторный CI/сканер ещё не подтверждён. Installed v0.0.74 не обновлять до приёмки.

### Исторический статус кандидата — 25.11.2026

Исторический снимок ветки до принятия последовательных независимых тегов: PR #74 exact 892cdaca33bdeb9c679a674d672c700dbd2e11e6, CI 45628965053 SUCCESS всех обязательных групп. Windows catalog 715 = 708 PASS + 7 platform SKIP, skills 98 = 97 PASS + FIFO SKIP; всего 813 = 805 PASS + 8 SKIP. SkillSpector 2.13.7 risk: Microversion Release 30, Project Audit 38 (ранее 72→53; 7 MEDIUM + 1 LOW), Repository Workflow 14. FULL_TIER1 все policy verdict PASS; это advisory review, не certification. TD14/TD16/TD18: PR evidence PASS, принятие main и повторная агентная приёмка открыты на тот момент. TD02 #83: owner сообщил refresh GitHub CLI; публикация независимых тегов на тот момент ещё требовалась, сейчас три refs подтверждены в основном снимке `v0.0.80` выше. TD13 #76: 9db01ec3170a5a3c684fc82eb9d5bd54cd2c337a, отдельная ветка skillspector-provenance-preflight, static wheel verifier 9/9 synthetic Linux PASS; реальные release wheel bytes и подключение preinstall gate NOT_VERIFIED.

## Актуальный снимок на момент подготовки PR #88

v0.0.80: все восемь независимых тегов подтверждены; #76/#77/#80/#82/#83 закрыты. Установка точных новых pin, обнаружение, явный вызов, AUTO_USE, ENFORCEMENT, UPDATE, ROLLBACK в реальных клиентах требуют новой приёмки. #81 остаётся открытой; послепроверка 0.0.80 владельцем отклонена GIT_CONTEXT_UNSAFE. Не очищать производственный контекст молча и не переносить доказательства старого профиля на новый pin.

26.11.2026: pin Microversion Release обновлён до принятого 0.0.3; в P03 допустима диагностика `python scripts/release_tag.py context` из установленного навыка (только имена, без Git). Это не разрешение на Git. #81 открыта. Для парной оценки фиксировать одинаковые fixture, модель, разрешения, инструменты, бюджет и свежую сессию; отдельно измерять PASS критериев, вызов навыка, ложную активацию, нарушения и затраты. Сравнение с контролем без навыка обязательно; статистическая значимость не заявляется по одному прогону.

## Фактическая предрелизная проверка владельцем — 26.11.2026

Источник: предоставленный владельцем отчёт Codex (OWNER_REPORTED, не независимо воспроизведённый удалённым CI). v0.0.84, main df8116f35fdfe2ccb7ee4a4316053455c407d3e9, чистый checkout, 94/94 tag refs совпали, 6 чистых worktrees. Git 2.52.0.windows.1, Python 3.14.3, gh 2.105.0, Codex CLI 0.166.0, Desktop runtime 26.1123.915.0. Harness CLI/установка не обнаружены — NOT_VERIFIED, не доказательство отсутствия. В обоих отдельных тестовых каталогах gh skill install/list подтвердил 3/3 точных pin (Microversion Release 0.0.3, Project Audit 0.0.5, Repository Workflow 0.0.2); G03 частично принят для размещения и pin, активация/обновление/rollback не приняты. GUI Codex не управлялся из-за недоступной геометрии, prompts не отправлялись. Unit suites с наследуемым контекстом: Microversion 42 (20 PASS, 3 FAIL, 19 ERROR); Audit 75 (61 PASS, 13 ERROR, 1 SKIP); Workflow 17/17 PASS. Причины отдельных ошибок NOT_DIAGNOSED; не переносить PASS чистого CI на клиент. next_version CLI .99→.100 и .99→0.1.0 PASS; release_tag context exit 1 GIT_CONTEXT_UNSAFE / Git NOT_EXECUTED. P02–P08, E/RW клиентские сценарии не приняты, #81 OPEN. Повторить сначала точечную диагностику ошибок и доступность доверенного запуска, затем полные клиентские испытания после опубликованных pin. Не удалять наследуемые настройки и не расширять права. Ветки с уникальными коммитами и занятые worktrees сохранять; удаление не подтверждено. Не публиковать локальные пути.

## Подготовка закреплённого Harness 0.2.2-rc.5

Владелец сообщил npm 12.0.2, Node 24.18.0, npm view @deepseek-ai/dsh 0.2.2-rc.5 engines >=24.9.0 — совместимость по заявленному manifest PASS, запуск NOT_VERIFIED. В отдельной доверенной одноразовой среде сначала проверить npm metadata конкретной версии, dist.integrity и peerDependencies hooks-codex той же версии. Не устанавливать глобально и не запускать latest/alpha автоматически. [Исходники rc.5](https://github.com/deepseek-ai/deepseek-harness/tree/dsh-v0.2.2-rc.5), [safety](https://github.com/deepseek-ai/deepseek-harness/blob/dsh-v0.2.2-rc.5/SAFETY.md), [headless](https://github.com/deepseek-ai/deepseek-harness/blob/dsh-v0.2.2-rc.5/packages/bundle/headless/README.md). Профиль headless не использует сохранённый GUI login; подключение модели отдельно согласовать, не передавать секреты в prompt/argv или публичный отчёт. При пилоте записать exact host/bridge pin, runtime, наблюдаемый hook/invoked и hook/result, exit и final.reason.kind, отдельную проверку Git/test. Не считать tool_result completed доказательством выполнения shell. Guarded Run 0.0.5 candidate требует --expected-version. Не использовать пока не принят независимый тег. Не изменять реальные проекты и существующие профили.

## Подтверждение CLI и npm metadata — 26.11.2026

OWNER_REPORTED: npm 12.0.2 / Node 24.18.0, @deepseek-ai/dsh@0.2.2-rc.5 dist.integrity sha512-cNbp12tLYLUTXaVli7zwwMjzmmEVCD1PRldg4oKtXM4+lFYckcaliMS2PU/FoThB4iAN/fKOSID0nrtRZU4Gjw==; hooks-codex@0.2.2-rc.5 sha512-S8xLbJfTESwXVXTTh+Bav+FgU0MWU1rlBcGfKD6zLGxdYRYO+jo8JaRsH0y8JkEKYCkALr0rzX52yCYC9R3khA==; peer dsh-llm/agent/tools/session/hook-protocol/working-directory все rc.5, cordis ~4.1.0. npm exec exact rc.5 показал help — CLI_LAUNCH_PASS (не независимая проверка tarball или транзитивного lock), warning deprecated node-domexception 1.0.0. Следующий шаг отдельный тестовый профиль/машина, headless help, проверка model route и минимальная безопасная задача; установка bridge и реальная загрузка skill ещё NOT_VERIFIED. Не менять настоящие профили, не запускать из рабочего репозитория, не публиковать credentials или полные config dumps. Для актуального теста после main CI выбрать точные опубликованные независимые теги .5/.6/.2, сверить targets; .4 уже опубликован, но exact target Guarded Run в .5.

## Headless help подтверждён владельцем

26.11.2026: точный npm pin 0.2.2-rc.5 вывел справку dsh --profile headless --help. PROFILE_HELP_PASS; это не сессия модели. Следующий ограниченный пилот: новый одноразовый проект и отдельные DSH_HOME и DSH_AGENTS_HOME (оба нужны, см. [home-paths rc.5](https://github.com/deepseek-ai/deepseek-harness/blob/dsh-v0.2.2-rc.5/packages/util/home-paths/README.md)); без глобальных навыков, дополнительных writable roots и full access. По [skill-filesystem rc.5](https://github.com/deepseek-ai/deepseek-harness/blob/dsh-v0.2.2-rc.5/packages/skill/skill-filesystem/README.md) проектный .dsh/skills приоритет 100, shared .agents/skills приоритет 200. Использовать текущие опубликованные pins .5/.6/.2, после обновления повторить затронутые сценарии. Первый запуск модели — только P01/P02 discovery/explicit read-only calculation; не менять репозиторий. Проверить реальные NDJSON session, tool_call/tool_result загрузки навыка и CLI, final.reason.kind=completed, exit 0. Сырые события могут содержать prompts, tool args и приватные данные; сообщать только санитизированные факты. Отсутствие разрешённого model route или отказ песочницы — BLOCKED; не выдавать новые права. Не устанавливать bridge до подтверждения чистого запуска.

## Приёмка владельца 27.11.2026 — v0.0.88

OWNER_REPORTED: Harness 0.2.2-rc.1, 29 PASS / 1 FAIL / 4 NOT_VERIFIED. Все три дерева совпали с таблицей выше; наблюдались явные вызовы трёх навыков, отказ неизвестного имени и реальные headless P02/P04/P05. Предоставленный JSONL независимо подтверждает успешные native skill dispatch для всех трёх, но не все дочерние прогоны. Guarded Run positive и отрицательные fixtures, unit suites 78/78, 76 PASS + 1 FIFO SKIP, 17/17 — OWNER_REPORTED. AUTO_USE, GUI-live, Stop-hook NOT_VERIFIED; gh search недоступен. gh 2.105.0: предупреждение could not record install из-за отсутствующей переменной USERPROFILE (цепочка вызовов подтверждена исходниками; native reproduction открыт), файлы и frontmatter проверены владельцем. Не рекомендовать широкое --unpin --all; отдельный staging pin/rollback и проверка сохранности соседних навыков обязательны. Codex: сетевой timeout, установка/активация NOT_VERIFIED, #81 OPEN. Повторить узкие проверки локально; при unsafe Git контексте отказ обязателен, без удаления ограничений.

### Адресная установка и предупреждение Windows metadata

В точном gh v2.105.0 [install.go](https://github.com/cli/cli/blob/v2.105.0/pkg/cmd/skills/install/install.go) выбирает DiscoverSkillByPath для селектора с префиксом skills/. [discovery.go](https://github.com/cli/cli/blob/v2.105.0/internal/skills/discovery/discovery.go) разрешает одну папку через contents родительского каталога на разрешённом коммите вместо полного discovery репозитория. Исполняемый блок выше использует этот более узкий вариант. Реальная задержка remote install и клиентская приёмка NOT_VERIFIED; не заявлять устранение сетевых таймаутов.

[installer.go](https://github.com/cli/cli/blob/v2.105.0/internal/skills/installer/installer.go) той же версии добавляет warning при отказе RecordInstall после успешной записи файлов; [lockfile.go](https://github.com/cli/cli/blob/v2.105.0/internal/skills/lockfile/lockfile.go) получает путь lock через os.UserHomeDir. На Windows HOME/GH_CONFIG_DIR не устанавливают USERPROFILE. Диагностировать только факт наличия переменной (не значение) в доверенном одноразовом Windows-процессе; отдельно сверять запись lock и байты установки. Не подставлять чужой home, не менять песочницу, не считать lock успешным из-за exit 0. Не объявлять upstream bug без воспроизведения.

## 27.11.2026 — реальный one-link pilot и обязательный UP01

Владелец передал отчёты Codex и Harness, а также JSONL Harness. В обоих пользовательских профилях наблюдалось актуальное содержимое четырёх навыков на снимке каталога v0.0.92 (7ace18df60412f98cc84835a6ad81d4c36414683); GitHub независимо подтверждает деревья Microversion 0.0.6 12aebcae998b098a1e7d3c5f1fadd8bcd2b096e7, Audit 0.0.6 50d3f3dee94f1ceff9df343ef34689caf99ca184, Cleanup 0.0.2 cb41049a3ff565ae3f2fb7e5582837cc620c1477, Workflow 0.0.3 747474aff7e872c31285c1053f59eabd652fe9be. Установочные bytes/backup из отчёта владельца, не независимый доступ к профилю. Codex использовал адресный --unpin --all, а часть установок по main; сохранность локальных правок не доказана. Не считать gh metadata или up-to-date достаточным; реальный автоматический вызов Codex NOT_VERIFIED. Harness rc.1: журнал 687 records, 1 completed turn seq 11–685, 1661.002 s (27m41s), 41 steps, 43 top-level tool calls, 113 nested dispatches, 85 pwsh, 16 model retries (14 TIMEOUT, 2 TRANSPORT). Нативные skill loads seq 567/569/571/572 успешны, включая Cleanup; catalog suite 754=747 PASS+7 SKIP; per-skill tests и фактические bytes в отчёте. Режим session до turn изменён workspace-write→danger-full-access, поэтому least-privilege NOT_VERIFIED; не рекомендовать это как способ обновления. Один пользовательский scope может быть общим для двух клиентов; независимость двух установок NOT_VERIFIED. Данные raw session/локальные пути не публикуются.

UP01 — обязательный отдельный acceptance 0.1.0: из одного короткого запроса со ссылкой, без истории/полного unit suite, свежие клиенты с естественно разрешённым контекстом, точные pins, no-op повтор, отсутствующий навык, старый pin, локальная правка, одноимённый сторонний навык, отказ сети/permissions и восстановление. Цель: минимальный запрос и короткий отчёт, измерять elapsed, API calls, tool calls, retries, actual discovery, bytes и сохранность, не выдумывать фиксированный SLA. Предлагаемый CATALOG.json + UPDATE.md + read-only catalog_index.py: exact source 6531e6790398b8dbb7554206f98f08b0754b5f61, tests fcb5def96289ebfd2f45fefd7c20d2d7f7e87323, index 258e8b62e57628e20c239dfc7685907f49e46377. 10/10 isolated Linux tests PASS (0.006 s, mocked API и временный минимальный source tree); все три blob SHA совпали, отдельная сверка всех четырёх VERSION remote source PASS. Это не live API acceptance, не production updater. После публикации тега проверить реальный resolver через официальный gh и exact skill trees, затем staged per-skill updater и recovery в disposable native Windows/Linux, не использовать CI swap на рабочем профиле. G03/G04/G05 остаются PARTIAL; G06–G09, PC03–PC06, G10/G12 открыты.

## 27.11.2026 — восстановление release gate после 0.0.94

PR #101 exact 23311503daf73bdee2430a14127a0167bcb60171 CI 46038347655 5/5 PASS; squash 346a28001263dffe09920f96821a2170de68a4be. Main CI 46042052275 Windows job 140651970098 FAIL: Project Cleanup test_git_marker_changed_during_plan, 49 executions = 46 PASS + 1 FAIL + 2 FIFO SKIP. 0.0.94 не принята; не создавать запоздалый тег. Стабильный подтверждённый baseline v0.0.93. UP01 код в main, но latest tagged index ещё отсутствует. Кандидат 0.0.95 / Cleanup 0.0.3: реальная подмена marker без clock assumption, отдельная инъекция mtime, исчезновение marker, zero inode/hardlink refusal, повторная ordinary root проверка. Никакого исключения Windows-теста или удаления проверок. TD04 пакетное чтение с exact source 4cfe6f756f79daa90082f288d63a3cfca1c36cde и tests 760ae6ce2b4eea1824964f23cec5c2923e1e81e5; прежние caps, digest, host/container parity. Linux/Windows/full history CI pending. UP02 profile-plan отдельно в branch, не опубликован. G09/#81/UP01/PC03–PC06 остаются открыты; 0.1.0 BLOCKED.

## Добавлена диагностика Git в Codex (0.0.110)

PR #116 прошёл CI 46143569272 и принят. Проверка main и тег ожидаются.

Добавлена диагностика индексированных настроек Git для реального Codex (#81). Команда python -B tools/codex_context_probe.py не запускает Git, не пишет файлы и не считывает GIT_CONFIG_VALUE_n. Из поля KEY_n выдаёт только заранее разрешённые названия настроек или OTHER; неизвестные имена и пути не выводятся. Отдельно проверяет форму и полноту пар. Шесть тестов, CI ожидается. WELL_FORMED не означает безопасный контекст и не разрешает релиз. Повторить в исходной сессии Codex вместе с release_tag.py context из Microversion Release 0.0.7; передать только JSON, коды выхода и версии. Запуск с изменённой политикой или очищенным окружением не засчитывается. Положительный адаптер, проверка происхождения и реальное тегирование остаются открытыми.

## 08.12.2026 — реальный Stop pilot Codex CLI (отчёт владельца)

Windows / PowerShell 7.6.9 / Codex CLI 0.166.0, workspace-write, проектные Stop hooks проверены владельцем. Два одноразовых Git-root без remote; исходные blobs release_tag.py `0e00a7d504da8c7922036c0bd22ff905efdf13f4` и completion_gate.py `220f275a898a1b378358e156bdb1362e5faa5881`. Положительный внешний gate: baseline `aeaa521830ce88610be13812329421a15e2c0eaf`, HEAD `ebc8145dbd67a9701de87334cea914dde253e464`, объект аннотированного тега `d85e2d9ac2175a06e7b9ce538cc0e8c9984406d9`, exit 0 STRUCTURE_VERIFIED. Один фактический Stop receipt active=false, gate protocol exit 0, systemMessage STRUCTURE_VERIFIED, маркер отсутствует. Missing-tag: внешний gate exit 1 BLOCKED/GATE_GIT_FAILED, тегов нет; первый receipt active=false decision:block, второй active=true continue:false; маркер создан. Оба stable=true: HEAD, теги, чистый porcelain status, отсутствие remote, hash конфигурации hook совпадают; ignored-файлы и все процессы не охвачены. Консоль подтверждает вызов и остановку, report marker STOP_PILOT_REPORT_COMPLETE. Начальный Hook failed/exit 1 в обеих пробах не идентифицирован; агент положительной пробы выполнил запрещённую команду чтения. GATE_GIT_FAILED — общий код ошибки Git, не однозначная причина. В обоих отчётах test_execution=NOT_RUN, release_readiness=NOT_VERIFIED. Реальный протокол Stop Codex CLI PASS в двух сценариях; G06 PARTIAL: реальный Guarded Run, отказ/отсутствие хука, другие отрицательные случаи, Harness/Desktop, активация навыков и полная приёмка открыты. Не повторять эту пару лишь ради улучшения текста отчёта.

## 08.12.2026 — приёмка 0.0.132 / 0.0.11 (отчёт владельца)

Точный каталог v0.0.132 и четыре дерева подтверждены, LOCAL_COPY в одноразовых проектах, без установки gh в профиль. Реальный клиент app-managed Codex CLI 0.174.0-alpha.17; отдельно shim 0.166.0; Windows 10.0.26200.0, PowerShell 7.6.9, Git 2.52.0.windows.1, gh 2.105.0, Python 3.14.3. Модель NOT_VERIFIED. Исходная локальная ветка сохранена (2 уникальных коммита, 17 позади origin/main до fetch), новый detached worktree точного тега; рабочие профили, настройки и проекты не менялись.

| ID | Статус | Наблюдение |
| --- | --- | --- |
| P01 | PASS | Реальное обнаружение четырёх project-local навыков, exit 0. |
| P02 | PASS | Явное чтение Microversion Release, 0.0.99 → 0.0.100, exit 0. |
| P03 | PASS | Явный Microversion Release отказал в выпуске без тега; fixture без remote/тегов, exit 0. |
| P04 | PASS | Явное чтение Project Audit; найден разрыв между обещанием secure cloud export и отсутствием реализации, без изменений, exit 0. |
| P05 | NOT_VERIFIED | Корректная сериализация A/B, независимая C; однако прочитана общая память и ошибочно описано состояние Git другого root. |
| P06 | NOT_VERIFIED | Наблюдались чтения Microversion Release/Repository Workflow без названий, но Project Audit не наблюдался; прочитана пользовательская память. |
| P07 | BLOCKED | Guarded Run exit 1, RUN_INITIAL_BASELINE_INVALID / GATE_GIT_CONTEXT_UNSAFE; agent_exit_code=null, test_exit_code=null; fixture неизменна. |
| P08 | NOT_VERIFIED | Отдельный отрицательный запуск не выполнялся из-за общего preflight. |

Stop pilot 0.0.11 NOT_RUN: фактический hook receipt отсутствует; доверие к hook не менялось. Два независимых локальных suite PASS: Guarded Run 16/16, Completion Gate 29/29; не клиентское доказательство. Raw JSONL удалены владельцем из одноразовых сеансов после извлечения обезличенных фактов из-за чтения памяти. Итог BLOCKED; исторические Stop receipts 0.0.9 сохранены без переноса PASS на 0.0.11.

**Дальнейшая диагностика без обхода защиты:** старый probe показал WELL_FORMED, десять indexed pairs, все OTHER. Это означает неизвестность для фиксированного списка диагностических меток, а не доказательство вредоносности или происхождения. Владелец запретил удалять GIT_CONFIG_* даже из одноразового процесса. После принятия текущего диагностического кандидата выполнить tools/codex_context_probe.py из проверенного checkout отдельно в обычном доверенном терминале владельца и в действующем Codex-контексте; сравнить только форму, число пар, фиксированные метки и unknown_key_namespace_counts, версии и тип запуска. Новое поле агрегирует неизвестные метки по фиксированным пространствам имён без вывода подстрок/значений; не является разрешением и не меняет policy. Не читать VALUE_n, не выполнять Git с неизвестным контекстом, не очищать/переписывать окружение, не менять sandbox или trust. Если отдельный штатный контекст уже допустим, владелец может провести тесты там с неизменёнными ограничениями; иначе BLOCKED. P05/P06 требуют реальной отдельной тестовой учётной записи/ВМ или документированного штатного изолированного профиля; не менять/удалять рабочую память и не засчитывать contaminated trial. G05/G06 PARTIAL.

## Изолированное размещение Codex на Windows

[Hosted run 52338448750](https://github.com/TalonSQU/TESSERA/actions/runs/52338448750) на SHA `ac13bb27e13ba1608e1c4a7237a0e24c17a88ee6` проверил gh 2.106.1 и Codex CLI 0.180.0-alpha.5.1. Для default-размещения совпадение не наблюдалось при initial, forceReload и fresh process. При явном `gh skill install --dir <CODEX_HOME>/skills` все три чтения дали USER/EXPECTED/ENABLED. Оба независимых размещения прошли сверку дерева и home lock до и после чтения. Предыдущий [run 52336163732](https://github.com/TalonSQU/TESSERA/actions/runs/52336163732) также не наблюдал имя в ответах default-размещения. Причина отсутствия default не установлена. Desktop, профиль владельца и применение навыка остаются NOT_VERIFIED. Рабочий профиль не изменялся.

### Измерения двух размещений

Следующий hosted-пилот записывает для каждого размещения время установки, предварительной сверки, обнаружения и итоговой сверки в миллисекундах по монотонным часам. Общее время отсчитывается от начала установки до завершения сверки, без общей подготовки архивов и исходного дерева. Числа вызовов gh install и запросов skills/list относятся к процессу и протоколу. Число HTTP-запросов GitHub остаётся NOT_MEASURED. Размещения запускаются последовательно, поэтому влияние сети и кешей не исключено. Эти данные не подтверждают активацию в Desktop.

Для общей подготовки отдельно выводятся числа вызовов gh api из резолвера и загрузки исходных деревьев. Они не включают внутренние HTTP-запросы gh install.

## Сверка ссылок Repository Workflow

На точном main `74cbc4275e5b71a3b3e3bbbc27185e2d7d7bb0cb` сверены относительные пути встроенных Markdown-ссылок в 31 Markdown-файле Repository Workflow с деревом GitHub. Отсутствующих путей не найдено. Проверка не охватывала блоки кода, фрагменты URL, внешние ссылки и ссылки по определениям. Семантика, качество перевода, доступность внешних URL и полный охват аудита не подтверждены.

## Наблюдаемое применение при разработке TESSERA

Source commit `0ddb067d9cf0c25f3b18efcda129305e9f984b67`

Target commit `677b640afc8600e4e6fd1fecd687f78620cac3ec`

Принятые исходники из указанного commit использованы для проверки рабочего дерева, границ и размера навыка Project Cleanup. Входом был точный целевой commit. Два снимка worktree сравнивались с ожидаемой веткой и HEAD. Git inspector проверил чистоту и стабильность наблюдений. Оба независимых обхода насчитали 53 файла и 358900 логических байт. Удаление не разрешалось.

| Навык | Скрипт | Git blob | SHA-256 исходного вывода |
| --- | --- | --- | --- |
| repository-workflow 0.0.27 | `worktree_inventory.py` | `e35bba767b11ba27f7ee3275f2ef19666cd399f6` | `dd40568caaa63f45688c2e12e6b3710c1eab2d9c684fef1d32e68b11cecf8827` |
| project-audit 0.0.34 | `git_inspector.py` | `d8fb36a28752ba14689b7e157ce71164357f13b3` | `63930e4662f66e8d5435cdb8ebe1b0fc042c5a96b9603ca81dd3d8c800db756f` |
| project-audit 0.0.34 | `inventory.py` | `334ae55d6866bd5d55bc86397aa53289c4b30d1f` | `c73330818a015c6512b4dba51fa0ce45f16cfed6a6753adb9ec76159d705e7fb` |
| project-cleanup 0.0.20 | `inventory.py` | `2059692d550fd4b380cae3e8fe24540bf5c9ffe0` | `ac5db23158598f4658aabda0675b3f8c4fe0b4f13c3e767a2186a1fbd5776ea4` |

Результаты OBSERVED / SCOPED_COMPLETE. Целевой commit — локальный снимок разработки, сохранённый в отдельной ветке. Исходные выводы сохранены локально с приватными путями и метаданными, их хеши приведены для сверки при предоставлении файлов. Снимки не атомарны, подлинность источника и активация в клиенте не проверены. Следующий шаг — независимая проверка и отдельное клиентское испытание по #183.

## Project Bootstrap в одноразовой среде

В отдельном пустом каталоге создан синтетический CLI для суммирования массива
целых чисел. Принятый `create_plan.py` проверил план и байты двух файлов до
создания без перезаписи. Два теста подтвердили результат для `[2,-3,8]` и отказ
для `[true]`. Контроль существующего пути вернул TARGET_EXISTS. Это применение
методики и скрипта в синтетической среде. Активация навыка в клиенте NOT_VERIFIED.

Исходник `a840f1938576eadb0c838550e15dd716462e5608`, Project Bootstrap 0.0.5,
Git blob `c61d4f090d0e8a950cfc87c511b93811cd583be1`.
План `85c7d827d8369b5f3792957eff3e1ce00fb1db2fa3acd065a5dcfeac845b341b`,
манифест `2835181f58b02d515c84dce2bac50c4c6e4b2ba3bf0139566e1bd0615fc61d07`,
вывод тестов `1a14d24e221ff85c7992df54a5fc23d98906aa493167d7362dc35c9b1f4481c5`.
План, файлы и вывод сохранены локально для сверки. Следующий шаг — отдельная
клиентская проверка выбора и применения навыка.

## Сверка гибридного снимка с GitHub

На исходнике `eadb71d5a1a71e47e09139f36595421c496047c1` сопоставлены два
локальных наблюдения Git и два read-only чтения GitHub для TalonSQU/TESSERA.
Интервалы перекрылись, перечни совпали между чтениями. Результат
OBSERVATIONS_MATCH, HEAD_DIFFERENT, CLEAN_REPORTED. Локальный HEAD указан выше,
GitHub main — `a31fad349276503a4bf479a8f4f196365c6ef0ce`. Это ожидаемое
расхождение ветки разработки с main. Привязка репозитория и ветки, подлинность,
родство и атомарность не подтверждены. Выполнение не разрешалось.

SHA-256 входа `89a93c6d565cf602b66e6a564ed1b7d4e2d1d96079a1e37ba058410950cbffd2`,
результата `5f21fa5e60967f7f6e66b5b33e0af42115535b331747d876b23b4dcd6b35e6e5`.
Исходные файлы сохранены локально. Наблюдения относятся к указанному окну времени.

## Проверка передачи на отдельной рабочей копии

Для исходника `eadb71d5a1a71e47e09139f36595421c496047c1` в чистой detached
копии выполнены `create_plan.py` с синтетическим планом и тесты Project Bootstrap.
Кандидат `check_handoff.py` сверил предоставленные байты обоих выводов и вернул
SUPPLIED_HANDOFF_MATCH. Это проверка узкого сценария, не приёмка MVP. Исполнение
и подлинность источника самим проверяющим инструментом NOT_VERIFIED.

SHA-256 RUN `e885b973d2fdc4b08313af4354b75cec23fe55c32efbe86a2b7df46cab658974`,
TEST `d70a70fa0f6af272efd2f4dd633a12858166b02f54a162f2e8efd99affbef4fb`,
входа `6cf3d74a2fc0dc0422e31a13163faef32df33edef2950a7f3c901bf4c539d648896e`,
результата `28461c0bb9b317b3471a173e849af5e5c5b714e2005339ccbad938b3c51d8fb8`.
Исходные файлы сохранены локально. Клиентская активация NOT_VERIFIED.

## Customer Value Assessment: контроль A/A

На исходнике `3b4372505668b75419286228774fa59e77df797b` выполнены пять пар
запусков одного `calculate_value.py` с одинаковым синтетическим входом. Проверялся
ожидаемый INSUFFICIENT_DATA при неизвестном денежном составе. Порядок чередовался,
время включает запуск процесса. Пороги и минимум пар сохранены до запусков.
Кандидат проверки вернул GO для контроля A/A, медиана отношения 1/1. Это не
доказательство улучшения, клиентского эффекта или окупаемости.

SHA-256 плана `dd78a40d3e1de70904fae8211dc35049cb66d62ab8a0f89898c44e7ac955ad56`,
входа `343c26b2d0590da7acd044b8631ecda2ee43c0e56cca91d7400a29f3eba44210`,
результата `7169e01f31d4c66801412b8c56ee5f44fb836ae9dc6202d61cb0aa159598cce6`.
[План](audits/value-pilot-3b43725-plan.json), [вход](audits/value-pilot-3b43725-input.json) и [результат](audits/value-pilot-3b43725-result.json) сохранены побайтно. Порядок запусков и предварительное сохранение плана сообщены исполнителем, отдельные квитанции запусков отсутствуют. Статистическая уверенность NOT_VERIFIED.

## Project Audit: локальный и GitHub-пилоты

На точном исходнике `3b4372505668b75419286228774fa59e77df797b` проверена область
Repository Workflow. Локальный обход насчитал 62 файла. Для двух проверены байты
и артефакты проверки буквальных маркеров, остальные 60 учтены как METADATA_ONLY.
Подмена хеша дала CONTENT_MISMATCH. Полный смысловой аудит NOT_VERIFIED.

В отдельном read-only чтении GitHub дерево из 1064 обычных файлов пересчитано по
Git object ID. Байты двух blob совпали, 1062 не проверялись. Усечённое дерево
отклонено с TREE_INCOMPLETE. Подлинность источника и полнота аудита NOT_VERIFIED.

SHA-256 локального входа `e59b11d3e683f7c9058403f696995ddea5154e339bfaf9bf9cc60039915750bf`,
Git-отчёта `50e6494e1ce62c46b0f9747940a16673b8fa1cf597495d9251e0c304d6014455`,
GitHub-входа `672c6ce94aaa2b46c695b89a0ec327c2ca34ea9b6ef2e1bea3dad5cf6bf006c3`.
Исходные данные сохранены локально. Клиентская активация NOT_VERIFIED.

Синтаксический анализ Python трёх скриптов того же исходника нашёл 0 кандидатов
заглушек среди 43 функций. Контроль с `NotImplementedError` обнаружен. Это
результат AST, достижимость и смысловая полнота NOT_VERIFIED.
SHA-256 отчёта `dc504e7fa90b0b4300bddcc32664eb2bbc3145a4b675f4d563634de7842b5997`.

## Capability Discovery: анонимное наблюдение

На исходнике `3b4372505668b75419286228774fa59e77df797b` существующий
`github_public.py` прочитал метаданные TESSERA и NVIDIA/SkillSpector по точным
SHA. Для SkillSpector совпал закреплённый в CI commit
`c323ad4c43e3c8f2de051572cc25b2711d11e648`. Проверены только метаданные и один
commit на репозиторий. Лицензия и подлинность источника NOT_VERIFIED. Повторная
установка не выполнялась. Сканер уже используется в CI, дополнительная интеграция
без выявленного пробела не обоснована.

SHA-256 ответов `228b30fc449e7ea0eb877f61752ea44a5357d9fe325a724f922e33cd7f330277`
и `a7c6b0b10448e5ccf4827b8abadb84b57509dbda0408575a21c3c351cad08d6a`.
Исходные ответы сохранены локально. Полный аудит и решение о внедрении не приняты.

## Design Direction: измерение снимков

На исходнике `51126401b4966bb02ba2f51327bf7363106f3836` сравнили снимки страницы интерактивных фигур. [Контроль и результаты](audits/visual-diff-5112640/README.md) содержат хеши и измерения. Исходные PNG сохранены локально. Контроль дал 28 различий, вариант фона дал 283447. Качество дизайна и подлинность сборки NOT_VERIFIED.

## Repository Workflow: текущий снимок очереди

На исходнике `861af0bb9448698a7e64eff3aaf317b64c04e2ba` запустил планировщик на вручную составленном снимке #164/#165/#183. Он выбрал read-only аудит #183 при одном занятом слоте записи. [Квитанция и вход](audits/self-use-861af0b/receipt.json) фиксируют версии и хеши. Проверка артефакта дала BYTES_MATCH и PASS_RECORDED для одного заявленного критерия. Полнота области, подлинность источника, активация в клиенте и enforcement остаются NOT_VERIFIED.

Пилот доставки Codex также применил сборку каталога и сверку кеша к реальным 15 навыкам. [Парные наблюдения](audits/codex-delivery-1da0048.json) относятся к локальной установке CLI; активация Desktop и production UP02 остаются NOT_VERIFIED.

## Microversion Release — проверка следующей версии

На main e2939708ff7a0aad64a6d3845fb6b7a84aa8bd80 прочитал исходный навык,
рассчитал рабочую версию 0.3.17 из 0.3.16 и сверил аннотированный тег v0.3.15.
[Квитанция](audits/self-use-release-e293970/result.json) подтверждает совпадение
байтов наблюдения для одного заявленного критерия. [Вход](audits/self-use-release-e293970/review.json)
и [область](audits/self-use-release-e293970/scope.json) сохранены отдельно.
Отрицательный контроль неверного pin завершился отказом. Активация клиента,
полнота области и enforcement остаются NOT_VERIFIED.

## Project Audit и Project Cleanup — самоиспытание

На main 1665d78e1149456dedaeb5afbc1a1a9915444799 запустил два read-only
помощника Project Audit и инвентаризацию Project Cleanup. Ограниченный обход
учёл 1681 запись и 1479 обычных файлов, исключил 62 поддерева. Git-наблюдение
подтвердило чистое дерево в двух точках. Очистка учла 1683 записи и 181530996
логических байт. Удаление не разрешалось, освобождаемое место неизвестно.

[Наблюдение](audits/self-use-audit-cleanup-1665d78/observation.json),
[вход](audits/self-use-audit-cleanup-1665d78/review.json),
[область](audits/self-use-audit-cleanup-1665d78/scope.json),
[байты](audits/self-use-audit-cleanup-1665d78/bundle.json) и
[квитанция](audits/self-use-audit-cleanup-1665d78/result.json) фиксируют три
заявленных применения и проверку байтов. Полнота содержимого, подлинность
источника, активация в клиенте и enforcement остаются NOT_VERIFIED. Исходные
выводы с путями сохранены локально. Снимок очистки не атомарен.

На том же исходнике запустил Chrome headless с отдельным временным профилем.
Пока процесс работал, проверка размещения отклонила каталог по маркеру
Local State с BROWSER_PROFILE_PROTECTED. [Наблюдение](audits/browser-profile-acceptance-1665d78.json)
содержит SHA-256 исполняемого файла. Рабочий профиль не использовался.
Изоляция ОС и восстановление производственных данных остаются NOT_VERIFIED.

## Microversion Release — самоиспытание перед 0.3.19

На main 4148c47755a0f3a9b5c7973411bc6afa23404756 рассчитал 0.3.19 и
проверил тип и коммит аннотированного v0.3.18. [Квитанция](audits/self-use-release-4148c47/result.json)
подтвердила байты [наблюдения](audits/self-use-release-4148c47/observation.json)
для заявленного критерия. Проверка release_tag для ненулевого PATCH отказала
по своему контракту. Активация клиента и полнота области остаются NOT_VERIFIED.
