# Реестр исследований и инженерных решений

[**Русский — оригинал**](RESEARCH_REGISTER.md) | [English — перевод](RESEARCH_REGISTER.en.md)

### 31.12.2026 — статусы и защита ветки (#162)

**Факты.** [Commit statuses API](https://docs.github.com/en/rest/commits/statuses) описывает отдельный combined status с состояниями success, pending, failure, error. [Branch protection API](https://docs.github.com/en/rest/branches/branch-protection) и [правила rulesets](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets) описывают требования к проверкам и возможный источник приложения. Чтение protection для main через подключение вернуло 403 Resource not accessible by integration. Для head PR #411 combined status содержал 0 статусов. Это не подтверждает отсутствие обязательных правил.

**Решение.** Разбирать предоставленные статусы отдельно от check runs, сохраняя неопределённость политики и источника. Полную проверку правил, источников и актуального SHA оставить отдельной задачей с доступом к настройкам. Живое применение нового классификатора и эквивалентность решению GitHub о merge не подтверждены.

## 27.12.2026 — локальный выбор инструментов

[Карта инструментов](TOOLCHAIN.md) связывает предложенные средства с задачами и существующими помощниками. По документации Playwright, Lighthouse CI и axe-core выбрано чтение готовых отчётов. Для базовых журналов добавлен собственный анализатор. [Документация Playwright](https://playwright.dev/docs/getting-started-mcp), [Lighthouse CI](https://github.com/GoogleChrome/lighthouse-ci), [axe-core](https://github.com/dequelabs/axe-core), [SQLite](https://www.sqlite.org/whentouse.html), [k6](https://grafana.com/docs/k6/latest/). Версии движков и их запуск в целевых проектах требуют отдельного пилота. Внешний код не копировался.

## 26.12.2026 — установка и обновление TESSERA в Codex

[Исследование и аудит](CODEX_INSTALL_RESEARCH.md) сопоставляют UP02, нативный Codex Plugin, проверенный ZIP и фактическую активацию. Рекомендация — завершить безопасное обновление и добавить тонкий интерфейс; реализация [#280](https://github.com/TalonSQU/TESSERA/issues/280) имеет P1 и зависит от P0 [#159](https://github.com/TalonSQU/TESSERA/issues/159). Подписанный ZIP проверен для конкретного v0.2.0; production-обновление и миграция Plugin остаются NOT_VERIFIED.

Для #280 добавлена [проверка кеша](CODEX_INSTALL_RESEARCH.md#проверка-кеша-плагина) без записи. Она не подтверждает безопасное обновление и миграцию.

## 20.12.2026 — интерактивные SVG-фигуры

[Дорожная карта и передача работы](INTERACTIVE_FIGURES_ROADMAP.md) содержат
состояние реализации, ограничения, проверки и критерии продолжения.

Целевой сценарий — разработчик добавляет редактируемую лёгкую иллюстрацию
в интерфейс, документацию или пустое состояние. Спрос на конкретное решение
остаётся гипотезой. Публичный интерес к подобным инструментам служит сигналом
категории и требует проверки на реальных задачах.

| Подход | Решение |
| --- | --- |
| Готовые интерактивные фигуры | Полезны для быстрого внедрения. Начали с трёх композиций и общего API. |
| Полный набор компонентов интерфейса | Повышает объём поддержки. Отложен до подтверждения потребности. |
| Генерация по описанию | Может ускорить создание сцен. Требует оценки качества и контроля входных данных. |
| Полноценный 3D-рендеринг | Увеличивает зависимости и требования к устройствам. Для текущих сцен достаточно проекции SVG. |
| Общая анимация | Применима к переходам. Движение фигур рассчитывается из геометрии сцены. |

[WCAG 2.3.3](https://www.w3.org/WAI/WCAG21/Understanding/animation-from-interactions)
поддерживает возможность отключить несущественную анимацию.
[Heer и Robertson](https://idl.uw.edu/papers/animated-transitions) исследовали
переходы в визуализации данных. Перенос результатов на декоративные фигуры
не подтверждён. Перед расширением нужен пилот на 12 сопоставимых задачах
с измерением времени, успешности, доступности, размера и производительности.

Сводка исследований ноября 2026 для TESSERA. Ссылки на первоисточники — материалы для проверки; сторонние решения не приняты как обязательные зависимости. Эксперименты публикаций не воспроизводились. Неперепроверенные ссылки не публикуются; названия оставлены как направления дополнительного исследования. Статусы практических проверок — только в дорожных картах и реестре долга.

## 21.12.2026 — визуальная проверка

- Решение для проверки — расширить Design Direction процедурой локальной проверки и необязательной проверкой целостности снимков. Сохранять систему дизайна и пользовательские сценарии.
- Проблема для проверки — косметические изменения без доказательств улучшения. Спрос, экономия и рост качества пока не подтверждены. Сравнить одинаковые задачи с независимой оценкой и замером времени.
- Использовать стандарты доступности и ручную проверку клавиатуры вместе с контролируемыми снимками. Совпадение хеша подтверждает только целостность байтов. Явно отмечать отсутствующие доказательства.
- Объём, ограничения, критерии приёмки и следующие шаги описаны в [дорожной карте направления](DESIGN_DIRECTION_ROADMAP.md). Внешний продукт не является зависимостью исполнения.

## Repository Workflow
- 16.12.2026, актуализация первоисточников: [DORA trunk-based](https://dora.dev/capabilities/trunk-based-development/) и [CI](https://dora.dev/capabilities/continuous-integration/) — короткие ветки, малые партии, приоритет исправления CI; ускорение TESSERA не измерено. [GitHub concurrency](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-workflow-concurrency) по умолчанию заменяет pending; queue:max допускает до 100 ожидающих, порядок ожидания не равен порядку dispatch. [Merge queue](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/configuring-pull-request-merges/managing-a-merge-queue) проверяет совместный merge group, нужен отдельный merge_group trigger. [REST best practices](https://docs.github.com/en/rest/using-the-rest-api/best-practices-for-using-the-rest-api) — события, ограниченный polling/conditional requests, последовательные мутации; не выдумывать ETag support коннектора. [Issue dependencies](https://docs.github.com/en/issues/tracking-your-work-with-issues/using-issues/creating-issue-dependencies) — нативные зависимости, переиспользовать источник. Решение: один интеграционный слот, удерживаемый WIP, переносимый выбор следующего действия и явный research fallback, без новой очереди/менеджера или daemon. Доступность и эффект не измерены. #162 #176 #183.
- GitHub Flow + короткие ветки и trunk-based integration; stacked PR только для реальной зависимости, постоянная develop не нужна. Монорепозиторий с независимыми версиями. Worktrees разделяют файлы, но не все refs и ресурсы: [Git worktree](https://git-scm.com/docs/git-worktree).
- Нативные [Issue dependencies](https://docs.github.com/en/issues/tracking-your-work-with-issues/using-issues/creating-issue-dependencies), [merge queue](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/configuring-pull-request-merges/managing-a-merge-queue?apiVersion=2022-11-28) (для организаций), [required checks](https://docs.github.com/en/pull-requests/how-tos/merge-and-close-pull-requests/troubleshooting-required-status-checks?apiVersion=2022-11-28), [gh pr merge](https://cli.github.com/manual/gh_pr_merge), [concurrency](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-workflow-concurrency), [dependency caching](https://docs.github.com/en/actions/concepts/workflows-and-actions/dependency-caching), [reusable workflows](https://docs.github.com/en/actions/concepts/workflows-and-actions/reusing-workflow-configurations). Новые возможности queue, parallel steps, lockfiles Actions и event listening исследовать на текущем аккаунте, не считать доступность доказанной.
- Аналоги: [Superpowers](https://github.com/obra/superpowers) — worktree, TDD, разделение задач; [Spec Kit](https://github.com/github/spec-kit) — спецификации и зависимости; [Beads](https://github.com/gastownhall/beads) — ready work; [Worktrunk](https://github.com/max-sixty/worktrunk) — worktrees; Git Workflow Skill, Agent Collab, Task Orchestrator, Vibe Kanban — кандидаты. Не требовать установки.
- [Changesets](https://github.com/changesets/changesets) и [Release Please](https://github.com/googleapis/release-please) — отделение намерения от выпуска; [Nx affected](https://nx.dev/docs/features/ci-features/affected) — анализ области влияния. TESSERA сохраняет собственную микроверсионность и минимальные средства.
- [Effective Strategies for Asynchronous Software Engineering Agents / CAID](https://arxiv.org/abs/2603.21489), [AsynCodeBench](https://arxiv.org/abs/2609.32662), [ParallACT](https://arxiv.org/abs/2611.00314): разделение областей, зависимости, координация и семантические конфликты. NP-Bench — кандидат на повторную проверку источника. Не переносить показатели научных экспериментов на TESSERA без benchmark.
- Локальные Git-пробы (25.11.2026, 5/5 по предыдущему выполнению): ранний общий VERSION конфликтует; позднее назначение и последовательные squash/tag работают; текстово чистый merge может сломать поведение; worktrees разделяют файлы, но теги общие; atomic push конфликтующих тегов в bare remote отклоняет весь набор. Реальный GitHub atomic push/Rulesets не проверен.

## Project Audit
- Аналоги project-audit-skill, Codebase Audit, Repo Audit, All Audits, OpenAudit: методология, инвентаризация, независимый challenge, модульность и отчёт. Нет обязательного копирования сторонних навыков.
- Инвентаризация/поиск: scc, ripgrep, Tree-sitter, ast-grep, Repomix, Ctags, SCIP/LSP; архитектура: CodeScene/Code Maat, SonarQube, ArchUnit, dependency-cruiser, Import Linter, Madge, Joern, CodeQL; языковые профили Ruff/mypy/Pyright, Clippy, ESLint/Biome, Staticcheck, clang-tidy, PMD, Roslyn, ShellCheck. Использовать штатные инструменты, остальные — опционально.
- Безопасность: Gitleaks, Bandit, Semgrep, Govulncheck, OSV, Syft/Grype, Trivy, OpenSSF Scorecard; ISO/IEC 25010 (модель качества), NASA bidirectional traceability, NIST SSDF; не заявлять сертификацию. Динамические проверки и защита от indirect prompt injection. Инструмент не равен доказанной применимости CVE.
- [RIG](https://arxiv.org/abs/2601.10112), [How Should Agents See Code?](https://arxiv.org/abs/2611.07286), [Agent Retrieval Bench](https://arxiv.org/abs/2607.24882): карта компонентов и тестов, разные представления кода, адаптивный поиск контекста и отсутствие подходящего контекста. RepoReason/RepoProbe, TraceLLM/TraceDev, Graph2Env — дальнейшая проверка методик. Семь логических графов: структура, семантика, зависимости, требования, проверки, история, доказательства; без обязательной графовой БД.
- [VerifierBench](https://arxiv.org/abs/2610.28679), SWE-ABS, CR-Bench-v2, ReviewBench: качество проверяющих, negative controls, отдельные precision/recall и проверка новых замечаний. Property/metamorphic/differential/fault injection/fuzz/mutation/contract/model checking/symbolic execution/slicing — опциональные профили, Hypothesis, fast-check, cargo-fuzz, Schemathesis, Pact, Z3, TLA+/TLC.
- Looping Is Not Reliability, Graph2Env, SpecBench: привязка результата к снимку, окружению, конфигурации, выявление слабостей процесса. DELTA только при достаточной карте зависимостей; SHA одного коммита недостаточно для грязного дерева. Исторический CI не подтверждает новый снимок.
- [SkillsBench](https://www.skillsbench.ai/) — сравнение с навыком/без навыка; NVIDIA Tier 1 static-only; Runtime Skill Audit и MalSkillBench — направления изучения фактических действий. Реальные поведенческие evals обязательны, без Tier 2/3 и обязательных платных API. Метрики: recall, precision, ложные COMPLETE, evidence accuracy, coverage, stale evidence, source integrity, resume, токены и время. Не сводить всё к одному баллу.

## Принятое направление
Минимальный переносимый навык → детерминированный помощник → расширенные средства при доказанной пользе. Для Project Audit FAST/FULL/DEEP, затем DELTA; 30 направлений, 20 eval-сценариев, traceability, evidence core, охват и challenge. Для Repository Workflow локальный и GitHub профили, DAG и ready work, поздняя версия, native CI, техдолг, безопасный bootstrap, 20 eval-сценариев. Подробности и актуальные ограничения: [параллельный процесс](PARALLEL_WORKFLOW.md), [реестр долга](TECHNICAL_DEBT.md), [Repository Workflow](../skills/repository-workflow/references/ROADMAP.md).

## Исследования 26.11.2026 — TD17/T13, TD04, Project Audit, Repository Workflow

- **TD17:** [исходник Codex Windows sandbox](https://github.com/openai/codex/blob/main/codex-rs/windows-sandbox-rs/src/sandbox_utils.rs) внедряет safe.directory через GIT_CONFIG_COUNT/KEY/VALUE. [Upstream issue #63115](https://github.com/openai/codex/issues/63115) описывает 10 пар config в Windows Desktop и пропавшие пустые значения. Это пользовательский отчёт, не доказательство причины конкретного профиля TESSERA. Не удалять переменные автоматически, не принимать произвольные config overrides; сначала диагностировать имена, затем изучить нативный безопасный интерфейс хоста. Ключи/значения и состояние безопасности не публиковать. Реальная приёмка открыта.
- **T13:** [Codex hooks](https://learn.chatgpt.com/docs/hooks) и экспериментальный [dsh-hooks-codex](https://github.com/deepseek-ai/deepseek-harness/blob/master/packages/experimental/hooks-codex/README.md) дают возможность исследовать один переносимый протокол Stop/PreToolUse/PostToolUse; не считать экспериментальную совместимость эквивалентной блокировке релиза. Проверять разрешения, ошибки, повторный вызов и отсутствие хука; независимый Git/CI gate обязателен. Не включать плагины автоматически.
- **TD04:** [git cat-file --batch](https://git-scm.com/docs/git-cat-file) уменьшает число процессов чтения. Одноразовый Linux fixture, Git 2.47.3, 256 уникальных blob, 74050 байт, три повтора: медиана отдельных cat-file 0.50815 с, batch 0.01379 с (~36.8x только чтение). Проверены точные байты, порядок, тип, длина и SHA-1 256/256. Это прототип без Gitleaks, не CI benchmark. Следующий кандидат: ограниченные chunks, проверка framing/OID/размера/EOF и дедлайна; обязательная повторная инвентаризация и host/container parity. [GitHub cache security](https://docs.github.com/en/actions/concepts/workflows-and-actions/dependency-caching): cache недоверен, не переносить PASS из PR; не кешировать вердикты до проверки trust model.
- **Project Audit:** [SARIF 2.1.0](https://docs.oasis-open.org/sarif/sarif/v2.1.0/sarif-v2.1.0.html) предлагает fingerprints/baselineState. Разделять идентичность находки и свежесть evidence; сопоставление не заменяет перепроверку. DELTA должен инвалидировать изменённые зависимости, конфигурацию, версию анализатора и неполный scope; не объявлять исчезновение находки исправлением без проверки. [Codex Security workflow-routing evals](https://github.com/openai/codex-security/blob/main/evals/workflow-routing/README.md) — пример проверки фактической загрузки навыка в новой сессии; сравнивать со стендом без навыка, фиксировать ложные активации и действия, не только ответ модели.
- **Repository Workflow:** [git worktree](https://git-scm.com/docs/git-worktree) поддерживает machine-readable list --porcelain, lock и prune dry-run. Включить в будущий read-only inventory, не удалять ветку только по ancestry после squash; сравнить принятые blobs/patch, открытые PR и локальное использование. [Git refs API](https://docs.github.com/en/rest/git/refs?apiVersion=2022-11-28) описывает удаление refs; текущий коннектор не предоставляет DELETE, действие владельца после проверки worktrees. Не удалять историю Actions ради счётчика.

Результаты: первичные источники изучены, прототип batch и отдельные проверки диагностики выполнены; новые внешние зависимости, настройки хоста и security gates не изменены. Полный CI и продуктовая приёмка обязательны.

## 26.11.2026 — консервативная инвалидация DELTA и рабочие деревья

- [Bazel Skyframe](https://be.bazel.build/designs/skyframe.html): граф зарегистрированных зависимостей и обратное транзитивное замыкание изменений. Переносим принцип, а не зависимость от Bazel; при неполном графе или изменённом контексте полный повторный аудит. Change pruning пока не применять: результат проверки не доказательство, если изменён неучтённый вход. Кандидат delta_plan.py не исполняет аудит и не переносит PASS; 14/14 изолированных тестов, цепочка 1500 узлов. Реальная приёмка открыта.
- [in-toto validation model](https://github.com/in-toto/attestation/blob/main/docs/validation.md): проверка доверенного подписанта, типа statement/predicate и хеша субъекта — разные стадии. Для уровня V Project Audit это ориентир независимой верификации; не утверждать подлинность только по SHA или имени source.
- [Git worktree](https://git-scm.com/docs/git-worktree): porcelain -z, bare/detached/locked/prunable. Удаление ветки после squash требует проверки уникальных изменений, локальной занятости и статуса PR; prunable не разрешает удаление рабочего дерева. Сначала отдельный read-only parser с NUL-framing, без публикации путей/причин lock; два наблюдения и отказ при неизвестном формате, затем проверка GitHub. Не автоматизировать удаление на этом этапе.

## 26.11.2026 — качество DELTA и оценка навыков

- [Riker, USENIX ATC 2022](https://www.usenix.org/conference/atc22/presentation/curtsinger): корректность инкрементальной работы зависит от полноты зависимостей. Для DELTA — контроль неявных входов, негативные проверки; совпавший digest не разрешает перенос PASS.
- [SkillsBench](https://arxiv.org/abs/2602.12670) и [SWE-Skills-Bench](https://arxiv.org/abs/2603.15401): парные прогоны с/без навыка, детерминированные критерии. Для P01–P08, E01–E20, RW01–RW20 измерять успешность, ошибки активации, нарушения полномочий, время и бюджет. Результаты исследований не воспроизводились; новых зависимостей нет.
- [git range-diff](https://git-scm.com/docs/git-range-diff): инструмент человеческого обзора patch series, не стабильный машинный интерфейс и не доказательство эквивалентности squash. Для очистки — точный SHA, сравнение содержимого и worktree inventory.

## 26.11.2026 — выпуск 0.1.0 и независимые доказательства

- [Immutable Releases](https://docs.github.com/en/code-security/concepts/supply-chain-security/immutable-releases): при согласовании владельца подготовить draft со всеми проверенными assets и только затем публиковать неизменяемый Release. [Verify release integrity](https://docs.github.com/en/code-security/how-tos/secure-your-supply-chain/secure-your-dependencies/verify-release-integrity): gh release verify-asset относится к загруженным assets, не к динамическим архивам исходников. Не смешивать Git tag, workflow attestation и Release attestation.
- [Harness skills subsystem](https://github.com/deepseek-ai/deepseek-harness/blob/master/docs/subsystems/skills.md) и [capability seams](https://github.com/deepseek-ai/deepseek-harness/blob/master/docs/capability-seams.md): provider/loader и shell/permission отдельно; экспериментальная интеграция должна сохранить полномочия, проверять явную и модельную загрузку. [OpenAI skill evals](https://developers.openai.com/blog/eval-skills): отдельная проверка явного вызова и автоматической активации, контролируемые fixture и минимальные разрешения. Реальные клиентские испытания открыты.
- Обнаружен fail-open при выборе обязательных CI jobs по наличию в ответе API; сверены исторические workflow v0.0.21/.67/.68/.71/.72/.73/.74/.75/.76. Профиль выбирается заранее из точного root VERSION, отсутствие jobs блокирует; isolated model 8/8 PASS, полный CI кандидата требуется. См. [Release CI](RELEASE_CI.md).

## 26.11.2026 — fail-open у lifecycle hook и внешний контроль

- [Codex Hooks](https://learn.chatgpt.com/docs/hooks): Stop запрашивает продолжение; проектные хуки требуют review/trust, неизвестные и отключённые могут не исполняться. [Harness bridge](https://github.com/deepseek-ai/deepseek-harness/blob/master/packages/experimental/hooks-codex/README.md): Stop всегда получает false, continue:false не исполняется, config/exec errors не блокируют весь агент. Одноразовый owner marker ограничивает steering, внешний gate обязателен. Реальный клиент ещё не принят.
- [Codex non-interactive](https://learn.chatgpt.com/docs/non-interactive-mode): process exit и JSON пригодны для внешней проверки, но текст не доказательство. Guarded Run проверяет фактическое состояние Git и тесты отдельно. 26/26 локальных тестов, 16+10; без реального агента.
- [GitHub REST immutable releases](https://docs.github.com/en/rest/repos/repos?apiVersion=2022-11-28): актуальный API 2026-03-10: GET настройки возвращает 200 и enabled:true при включении, PUT включения — 204, 404 не доказывает включение. Подготовить draft, сверить bytes до неизменяемой публикации. [gh release verify](https://cli.github.com/manual/gh_release_verify), [verify-asset](https://cli.github.com/manual/gh_release_verify-asset) независимы от workflow attestation.

## 26.11.2026 — локализация неполного статического анализа #92

CI 45838260398, job 139972778377: catalog_checks FAIL (интегрированный NVIDIA Tier 1, FULL_TIER1_SCANNER_VERSION:skillspector); Windows, source secrets и history PASS. Прямой изолированный SkillSpector 2.13.7 реально сообщил Microversion Release partial: 24/26 полных файлов, 2 static_parse_limit, 92.3% покрытия, риск 100 (оценка сканера, не подтверждение уязвимости). Версия scanner не доказана причиной: интегрированный adapter блокирует partial coverage. [Upstream #694](https://github.com/NVIDIA/SkillSpector/issues/694) подтверждает существование известных parser-limit случаев на корректном коде, но не причину именно этих двух файлов. [Upstream report projection](https://github.com/NVIDIA/SkillSpector/blob/main/src/skillspector/nodes/report.py) использует ledger path/start_line/end_line. Добавлен bounded inventory-bound вывод этих координат без snippets/messages/произвольных путей; два regression tests, CI ещё требуется. Не менять coverage gate, pin, suppressions или пороги. Следующий шаг — точная локализация двух файлов и исправление причин; не считать диагностику исправлением находок.

## 26.11.2026 — точная локализация parser-limit в PR #92

CI 45840433998, job 139980339728: ENFORCEMENT.md и ENFORCEMENT.en.md — единственные два partial-файла, 24/26 полных, 92,3%, интегрированный Tier 1 BLOCKED. Windows, history и source secrets PASS. [Upstream #1023](https://github.com/NVIDIA/SkillSpector/issues/1023) описывает inline code с placeholder; это аналог, не доказательство нашей причины. [Закреплённый ledger 2.13.7](https://github.com/NVIDIA/SkillSpector/blob/v2.13.7/src/skillspector/inspection_ledger.py) и report.py подтверждают вложенные parser_diagnostic: cause/check/scope/precision и координаты. Добавлена безопасная проекция фиксированных enum и координат; не выводятся сообщения/сниппеты. Документация заменяет неоднозначные shell placeholders на таблицу отдельных аргументов и неисполняемый hook config marker; реальные команды только после проверки владельцем. Это улучшение безопасности инструкции и проверяемая гипотеза устранения parser limit, ещё не PASS. Не меняются coverage gate, scanner pin, исключения и пороги. Высокие findings требуют отдельного разбора.

Повторная проверка CI 45850984103, job 140016953503: вложенная диагностика работает; единственные partial span — ENFORCEMENT.en.md строка 49 и ENFORCEMENT.md строка 51, оба boundary_unresolved / command_word_boundary / command_string / source_span. Указанные строки — числовое поле timeout в JSON-примере, не выполнение команды. Предыдущая замена shell placeholders не устранила partial (24/26, 92,3%, 36 findings, scanner risk 100). Теперь неисполняемый JSON-шаблон заменён полным текстовым описанием структуры hooks.Stop[].hooks[] с именами, типами и значениями полей; настройка хука и фактическая приёмка по-прежнему обязательны. Не удалять исполняемый код из области сканирования, не менять scanner или gate. Новая проверка обязательна; причина поведения парсера остаётся гипотезой до успешного CI.

## 26.11.2026 — результаты полной статической проверки и закреплённый Harness

CI 45852127083 job 140020920726: замена неисполняемого JSON-примера на однозначную схему дала SkillSpector 100% (26/26), 35 findings Microversion, score 100. Integrated 11 HIGH: AR3=2, E2=7, YR4=2; direct Audit 55 (aggregate gate only), Workflow 30. [Описание правил](https://github.com/NVIDIA/SkillSpector/blob/v2.13.7/README.md): AR3 safety-policy nullification, E2 env-variable harvesting, YR4 hack-tool/exploit signature; сами категории не доказывают намерение/эксплуатацию. Review locations: INTEGRATION.en.md:57, completion_gate.py:34/60/207, release_tag.py:50, test_completion_gate.py:31/47, test_guarded_run.py:48, test_release_tag.py:149/168. Нужна проверка каждого occurrence и реального data-flow, не только primary location. Часть E2 — проверки имён Git и синтетический fixture context; новый кандидат ограничивает чтение значений явным allowlist в двух новых fixtures, старые mutating fixtures fail closed до Git. Это не закрывает G09. Не менять pin, severity или suppressions. Точный target Guarded Run блокирует ложную приёмку структурно валидной .100 вместо заданного 0.1.0.

[Harness dsh-v0.2.2-rc.5 headless](https://github.com/deepseek-ai/deepseek-harness/blob/dsh-v0.2.2-rc.5/packages/bundle/headless/README.md): наблюдать exit 0 и terminal final.reason.kind=completed, отдельно результат Git и тестов; tool_result completed не означает exit shell 0. Штатный headless не использует GUI saved credentials; отдельный согласованный профиль/маршрут обязателен, секреты не публиковать. [Bridge rc.5](https://github.com/deepseek-ai/deepseek-harness/blob/dsh-v0.2.2-rc.5/packages/experimental/hooks-codex/README.md): fail-open при ошибке config/command, hook evidence и внешний gate отдельно. [Safety](https://github.com/deepseek-ai/deepseek-harness/blob/dsh-v0.2.2-rc.5/SAFETY.md): developer preview, доверенная одноразовая среда, не расширять sandbox. [Upstream #13798](https://github.com/deepseek-ai/deepseek-harness/discussions/13798) сообщает о несовпадающих peer versions; фиксировать версии host и bridge, не смешивать RC с alpha. Owner Node 24.18.0 соответствует npm manifest rc.5; фактический запуск NOT_VERIFIED.

## 26.11.2026 — различать сбор имён и значений окружения

[Upstream #441](https://github.com/NVIDIA/SkillSpector/issues/441) описывает ложные срабатывания bulk environment copy, [#329](https://github.com/NVIDIA/SkillSpector/issues/329) — исходный риск неоднозначного распознавания. Не считать их доказательством false positive конкретного pinned scan. В PR #93 CI 45860767387 Microversion 9 HIGH, Audit 1 HIGH. E2 в completion_gate.py:60, release_tag.py:50, test_release_tag.py:28/171/190, test_git_inspector.py:24. Первичные места: name-only fail-closed проверки и две реальные bulk copy в CLI fixtures. Проверить передачу окружения дочерним процессам, заменить полные копии тестов явным набором системных ключей, оставив намеренные synthetic override tests. Не удалять диагностические проверки, не подменять код эвристиками scanner. AR3/YR4 в INTEGRATION.en.md:57 и completion_gate.py:34/207 требуют отдельного occurrence/data-flow разбора. GitHub [verify release integrity](https://docs.github.com/en/code-security/how-tos/secure-your-supply-chain/secure-your-dependencies/verify-release-integrity) и [artifact attestations](https://docs.github.com/en/actions/concepts/security/artifact-attestations) подтверждают различие immutable release verification и workflow provenance; owner setting включена, нужна повторная проверка перед draft/publication. G09 OPEN.

## Project Cleanup — 27.11.2026

[Git clean](https://git-scm.com/docs/git-clean), [Git maintenance](https://git-scm.com/docs/git-maintenance), [Git GC](https://git-scm.com/docs/git-gc) и [git-sizer](https://github.com/github/git-sizer): рабочие файлы, packed/loose Git objects и достижимая история — независимые метрики; aggressive cleanup затрагивает восстановление. Не использовать GC/prune как универсальную уборку, git-sizer опционален. [GitHub retention](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/enabling-features-for-your-repository/managing-github-actions-settings-for-a-repository), [artifact deletion](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/remove-workflow-artifacts), [cache reference](https://docs.github.com/en/actions/reference/workflows-and-actions/dependency-caching): расход диска и время rebuild/CI — отдельные цели, сохранять release evidence. [Python 3.14 os.DirEntry.stat](https://docs.python.org/3.14/library/os.html#os.DirEntry.stat): Windows st_dev/st_ino/st_nlink zero; использовать fresh no-follow stat для обычных объектов, учитывать TOCTOU и reparse. Synthetic 10000 files × 128 bytes, median of 104/114/103 ms = 104 ms in Linux. Native Windows latency и реальные удалённые retention операции NOT_VERIFIED.

SkillSpector 2.13.7 pinned source c323ad4c43e3c8f2de051572cc25b2711d11e648 содержит лексические PE3_CODE_PATTERNS, включая .env; [upstream #1144](https://github.com/NVIDIA/SkillSpector/issues/1144) описывает находки по литералам без доступа и открыт, не доказывает наш случай. Сохранить явные защитные имена и результат сканера, без обфускации. [git ls-files](https://git-scm.com/docs/git-ls-files), [sparse-checkout](https://git-scm.com/docs/git-sparse-checkout), [git status](https://git-scm.com/docs/git-status): PC02 требует HEAD paths и index (включая конфликты/skip-worktree), отдельно ignored/untracked, точный NUL framing; отсутствие пути в рабочем дереве или ignored не дают права удаления. План должен связываться с точным снимком, отклонять коллизии и никогда не выдавать разрешение удаления.


## 12.12.2026 — самоиспытание и новые проектные направления

- [#180](https://github.com/TalonSQU/TESSERA/issues/180): documentary review VITRA, C4/arc42, LikeC4 как кандидат, Structurizr и минимальный SVG/HTML для сравнения, Ilograph UX, OTel/Perfetto по необходимости. Не принят новый renderer, не измерено преимущество. [#163](https://github.com/TalonSQU/TESSERA/issues/163) PB07–PB11 — дополнение к архитектуре/документации/дизайну/MVP/метрикам. [#181](https://github.com/TalonSQU/TESSERA/issues/181) — общий research contract и PRISMA-S как референс отчётности, не формальное соответствие. [#182](https://github.com/TalonSQU/TESSERA/issues/182) — нейминг и ограниченный collision research, юридическое подтверждение не заявлено. #164 — оригинальный дизайн, #162 — композиция. Сохранены первичные развернутые записи; ссылки на Issues не заменяют полный перенос проверенных источников/исследований в версионируемую документацию. Долг: инвентаризировать и перенести исследовательские материалы с точными датами и provenance, без сырых приватных данных.
- [#183](https://github.com/TalonSQU/TESSERA/issues/183): наблюдаемый baseline main v0.1.22 5b7e08a8261dc10bd61c99a3729ad13da2867653 / [CI 48947308434](https://github.com/TalonSQU/TESSERA/actions/runs/48947308434) 8/8, tag caf8a8793cdea330c460a13627b40d24b967545c. Реальное исполнение планировщика на производном снимке очереди, временная среда Linux/Python 3.13.5, exact reviewed blobs tools/plan_work.py 1d2daccb7f17f4e8773032610f9b44d0df6fc8dc и skills/repository-workflow/scripts/plan_tasks.py 31c1d5e8b6f3e9aaaf51abedaa819e49bd1cfc39. Первый вход SHA256 eeb88092ce5c0fd1db2f66ab92fe6eb52a1df2865b9178bfbd505f2358c573b2, выход 384afb888fee5d2cd423f0295f9d3285c7da73c8129b55f7ad2b0548bc7e8966: metadata-0.1.23 + self-use-audit, 1 write slot. После read-only аудита второй вход 369f1c4fcd26374849b56ef1c0de6c3984255ed811b5b1c2022cc6b6a4b399b6, выход e110115e971451c6c9530e6a1b47b8bdc3c8c9163b6b3921fc128f7c69281c18: metadata-0.1.23 + self-use-policy-draft, 2 write slots, отдельные пути; интеграция последовательно. ADVISORY_SNAPSHOT_NOT_A_LOCK. Не proof AI activation или автоматического enforcement. CI inventory 421 файлов/4012128 bytes, semantic review NOT_PERFORMED; actual release preflight и quality-card пилот, ограничения в #183. Решение: self-use policy и evidence через существующие компоненты, без второго runtime. Полная приёмка PARTIAL.


### 12.12.2026 — перенесённые результаты исследований VITRA и MVP

Источник: #180, раздел 1, запись от 12.12.2026; ниже сохранены исходные findings/ограничения и решение, а не новый обход сети. Точные версии инструментов и сравнительный benchmark ещё не подтверждены. Полные исходные контракты и история остаются в Issues. Не считать перенос выполнением V01–V09.

#### VITRA: исследование и решение (documentary review, не benchmark)
- C4 model (контекст → контейнеры → компоненты → код; dynamic/deployment views) описывает взаимодействия выбранного сценария, не является доказательством его исполнения. https://c4model.com/diagrams/dynamic
- arc42 — структура архитектурной документации, границы, building blocks, runtime, риски/решения; хранить рядом с кодом, не создавать второй несогласованный документ. https://arc42.org/documentation/
- **LikeC4** (MIT по репозиторию) — приоритетный первый кандидат: единая DSL model, dynamic diagram/sequence, статическая сборка, CI validation, embedding, готовый DSL Agent Skill и MCP server. https://github.com/likec4/likec4 ; https://likec4.dev/dsl/views/dynamic/ ; https://likec4.dev/guides/publish/ ; https://likec4.dev/guides/validate-your-model/ ; https://likec4.dev/tooling/ai-tools/ . Не повторять его DSL/renderer/MCP. Изучить точные pins, транзитивные лицензии, возможности/ограничения API, локальный offline output; не устанавливать до отдельной приёмки. Не считать DSL автоматически извлечённой из реализации.
- Structurizr — сравнимый C4/DSL/JSON кандидат, dynamic views, static HTML и экспорт; проверить условия конкретных компонентов/релизов и зависимости. https://docs.structurizr.com/export/static-site
- Ilograph — UX-референс: zoomable sequence perspectives, walkthroughs и локальный self-contained HTML; проверить ограничения тарифа/лицензии, не требовать платной подписки. https://www.ilograph.com/docs/editing/perspectives/sequence-perspectives/ ; https://www.ilograph.com/desktop/ ; https://www.ilograph.com/pricing.html
- Mermaid — лёгкий README/docs/sequence fallback; strict security, не снижать до loose ради интерактивности. D2 — альтернативная статическая визуализация с ограниченными ссылками/tooltips. https://mermaid.js.org/config/schema-docs/config ; https://d2lang.com/tour/interactive/
- xyflow (MIT React Flow/Svelte Flow) — резервный интерактивный renderer при доказанном UX gap; оценить доступность, размер JS, layout стабильность, масштаб, сохранение portability. Не вводить React/Svelte или два renderer заранее. https://xyflow.com/open-source ; https://reactflow.dev/learn/advanced-use/accessibility
- OpenTelemetry — стандартная совместимость signals/spans/correlation, не обязательный Collector/Jaeger/Grafana. Начать с существующего logger или минимального bounded JSONL adapter; OTLP adapter при необходимости. Perfetto — экспорт подробного timeline/profiling, не заменяет продуктовую историю. https://opentelemetry.io/docs/concepts/signals/ ; https://opentelemetry.io/docs/specs/semconv/general/trace/ ; https://opentelemetry.io/docs/security/handling-sensitive-data/ ; https://perfetto.dev/docs/getting-started/other-formats ; пример сценариев и ошибок https://opentelemetry.io/docs/demo/
- Erode — референс архитектурного drift review, AI выводы не gate без детерминированного подтверждения, никаких внешних отправок приватного кода. https://likec4.dev/tooling/community/erode/
- Научный аргумент: Dashuber/Philippsen 2022, controlled experiment DynaCity, DOI 10.1016/j.infsof.2022.106989: в конкретном эксперименте авторы сообщили 11.7% более корректное выполнение задач понимания и экономию 5.83% выделенного времени; это не гарантия эффективности VITRA, не доказательство для инвесторов. Проверить собственной сравнительной пользовательской приёмкой. https://cris.fau.de/publications/277227816/
- Structured programming: Dijkstra, EWD249 https://www.cs.utexas.edu/~EWD/transcriptions/EWD02xx/EWD249/EWD249.html ; последовательность/ветвление/циклы, refinement, contracts/invariants, небольшие проверяемые блоки; не путать с обязательным применением алгоритма кратчайшего пути.
- Security/SRE/DevOps: NIST SSDF final https://csrc.nist.gov/pubs/sp/800/218/final ; OWASP logging https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html ; SRE four golden signals https://sre.google/sre-book/monitoring-distributed-systems/ ; DORA пять метрик https://dora.dev/guides/dora-metrics/ ; WCAG 2.2 https://www.w3.org/TR/wcag/ ; Core Web Vitals https://web.dev/articles/vitals ; Pages deployment https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages ; provenance https://docs.github.com/en/actions/how-tos/secure-your-work/use-artifact-attestations/use-artifact-attestations . 
Вывод: reuse LikeC4 как кандидат model/view, поверх — проектная story, evidence/trace/metrics/version contracts, адаптеры и gate; сравнить с лёгким SVG/HTML baseline и Structurizr на одинаковом fixture до выбора. Не создавать общий UML editor, телеметрическую платформу или новый Harness. Никаких измеренных преимуществ/факта установки пока нет.

#### Дополнение #163, #181, #164, #182

- arc42 runtime scenarios https://docs.arc42.org/section-6/ и quality requirements https://docs.arc42.org/section-10/ — использовать для критических сценариев, ошибок и измеряемых критериев; ADR https://adr.github.io/ — сохранять обоснования, последствия, отвергнутые альтернативы.
- OTel trace model https://opentelemetry.io/docs/specs/otel/trace/data-model/ — связь parent/span; Playwright Trace Viewer https://playwright.dev/docs/trace-viewer — дополнительное web evidence, не нативная/пользовательская приёмка. Остальные источники MVP совпадают с VITRA выше. Не устанавливать новые инструменты без обоснованного выбора.
- Deep Research #181: PRISMA-S 2021 https://www.prisma-statement.org/prisma-search — 16-пунктовый референс отчётности поиска; адаптация для инженерного исследования, не заявлять соответствие полноценному систематическому обзору. Результат должен включать query log, ограничения, источники и конфликтующие данные.
- Design #164: Double Diamond https://www.designcouncil.org.uk/resources/framework-for-innovation — итеративный референс, не обязательная линейная процедура. Отдельно проверять дизайн, исходники ассетов, реализацию и визуальную приёмку.
- Naming #182: проверка конфликтов и языковых ассоциаций — отдельная ответственность; прямой доступ к реестру WIPO в исходном исследовании не подтверждён, юридического заключения нет. Не обещать уникальность, доступность или регистрацию.
- Статус: перенос документальных findings из #180/#163/#181/#164; источники не перепроверялись в этой операции. Не считать это полным архивом всех исторических исследований: по #183 DF01/DF03 и #163 PB07 остаётся учёт полноты, исходных документов, provenance/дат и восстановимости разрешённых архивов.


### 12.12.2026 — Project Cleanup на собственном репозитории (DF04)

Применена методика read-only GitHub-инвентаризации из Project Cleanup, skill pin `project-cleanup/v0.0.5`; использован GitHub API recursive tree по точным SHA (не локальный `inventory.py`). Сумма `size` по всем путям type=blob, включая повторные blobs по разным именам; truncated=false, нет symlink/gitlink в четырёх проверенных снимках. Сравнение логического размера версионируемого дерева, не физического хранения GitHub, `.git` или диска владельца.

| Снимок | Blob-пути | Байты |
| --- | ---: | ---: |
| Принятый 0.1.21 `f2441be` | 419 | 3995660 |
| Принятый 0.1.22 `5b7e08a` | 421 | 4012128 |
| Кандидат 0.1.23 `daa85c1` (не принят) | 423 | 4048617 |
| Черновик self-use `22a6e43` (не принят) | 421 | 4046720 |

0.1.22 против 0.1.21: +16468 байт / 3995660 × 100 = +0,412%; кандидат против 0.1.22: +36489 байт / 4012128 × 100 = +0,909%. Для принятого 0.1.22 распределение: docs 1415189, skills 741773, tools 740712, tests 660927, root files 317445, core 89687, .github 46395 байт. Наибольшие файлы CHANGELOG.md (156055) и docs/ROADMAP.md (116140) — KEEP (история/план, не удалять ради размера). По явному набору имён cache/build/dependency/temp и расширений pyc/pyo/tmp совпадений в tracked snapshot нет; это не доказывает отсутствие ignored/untracked или всех потенциальных кандидатов.

Наблюдаемые branches: main (protected), codex-metadata-recovery-model (PR #184), codex-self-use-policy (черновик #183); все нужны, удаление не планируется. Публичный Release v0.1.1 immutable, ZIP 774703 байта (API asset metadata, не повторная проверка содержимого). Локальные worktrees, ignored/untracked, процессы, свободное место и reclaimable_bytes NOT_VERIFIED. Попытка получить точный публичный архив в изолированную среду недоступна; локальный inventory.py NOT_RUN. Не считать осмотр дерева полноценным cleanup и не заявлять освобождение места. Изменения веток/файлов ради очистки: 0. Сохранены #183, #165; следующий локальный read-only inventory только при необходимости и синхронизации, отдельный native gate. Статус PARTIAL.


### 12.12.2026 — Evidence Core на текущей приёмке (DF03)

В изолированной среде Linux/Python 3.13.5 фактически запущен принятый `skills/project-audit/scripts/evidence_core.py`, 6435 байт, точный Git blob `f57005206950aa4a4cc19e6ef463ba81b490cb44`, одинаковый в 0.1.22 и main `db3dd57`. Перед запуском проверен SHA-1 Git blob. Вход — вручную составленный реестр по наблюдаемым GitHub commit/CI metadata, без утверждения автоматической аутентификации. Временные метки — reported run update, а не измеренное время получения; fingerprint — SHA256 ASCII-дескриптора `commit=<sha>\ntree=<tree>\n`, не проверка байтов checkout. Снимок main-0.1.23 fingerprint `18167c229a7983d8c539d934e7c98b5857f724b2a40f603d9ebe06d216795bae`. Вход SHA256 `dcbda4c2975c43f31e977e6227a2143d539142087e253f2e24340dc48295b1e5`, stdout SHA256 `31f0f57f581d6efa0f633a4670b494b2a6239642d107503eb594b733a4006dc9`, canonical register `81154527a6e9e2cb93605659577b10bb8a303648145372c55fb54756376f23eb`. Exit 0, REGISTER_VALIDATED, 7 критериев: 1 PASS_RECORDED (только совпадение дерева), 2 STALE (другие snapshot PR и policy), 4 NOT_VERIFIED (main CI, tag, локальная очистка, активация в клиенте). Disposable native fixture не заменяет client activation (scope_mismatch). source_authenticity/content_integrity/implementation_status NOT_VERIFIED. Воспроизводимый полный вход в [#183](https://github.com/TalonSQU/TESSERA/issues/183#issuecomment-7649144016).

Три отрицательных контроля на копиях этого входа (синтетические, не фактические отказы проекта): добавленный conflicting CHECK/FAIL → CONFLICTING, иной fingerprint → STALE, несуществующая evidence ID → exit 2 EVIDENCE_REFERENCES_INVALID. Все 3/3 ожидаемых результата получены, исходный реестр неизменен по SHA256. Использован существующий валидатор без изменения кода; это доказательство фактического TOOL_EXECUTED и поведения на данном входе, не независимый аудит истинности, автоматическое enforcement или native skill activation. DF03 PARTIAL: policy applicability и более широкая adversarial приёмка остаются.


### 12.12.2026 — Design Asset Pack (#187)

Запрос владельца: для применимого дизайна любого проекта реальный ZIP со всеми отдельными изображениями элементов/состояний и экранов, не только описание. В #164 UX02 устранена необязательность архива; #162 PD11, #163 PB09/PB11, #180 и #183 используют один утверждённый design revision. Исследование документальное, не benchmark; ссылки проверены по официальным источникам 12.12.2026.

- DTCG Format и Resolver 2025.10, Final Community Group Reports 28.10.2025 (не W3C Standards): обмен tokens JSON и контексты тем. https://www.designtokens.org/tr/2025.10/format/ ; https://www.designtokens.org/tr/2025.10/resolver/ . Кандидат, не обязательная миграция действующей системы.
- Penpot — реальные layer exports PNG/JPEG/WebP/SVG/PDF с scale presets и сохранение импортируемого проекта; существующий редактор не заменять без основания. MCP может экспортировать assets, не является источником полномочий. https://help.penpot.app/user-guide/export-import/exporting-layers/ ; https://help.penpot.app/user-guide/export-import/export-import-files/ ; https://help.penpot.app/user-guide/export-import/penpot-file-format/ ; https://help.penpot.app/mcp/ . Проверить exact pin, лицензию, offline/self-hosted, restore и пригодность на пилоте.
- Storybook — state-specific stories и визуальные web tests; optional для совместимого стека, не обязательные React/Chromatic, не proof native GUI. https://storybook.js.org/docs/get-started/whats-a-story ; https://storybook.js.org/docs/writing-tests/visual-testing/ .
- SVG security — ограничения зависят от контекста embedding; открытие как документа отличается от изображения. Safe SVG subset без active/external content, untrusted masters отдельно. https://developer.mozilla.org/en-US/docs/Web/SVG/Guides/SVG_as_an_image . ZIP: не извлекать недоверенные имена/архивы без проверок, лимитов и safe output scope. https://docs.python.org/3/library/zipfile.html .
- GitHub Actions artifacts: retention и digest, временный artifact не durable backup. https://docs.github.com/en/actions/tutorials/store-and-share-data . Раздельные private/public exports; owner-only release, доступность/restore отдельно.
- Собственный exact snapshot v0.1.24 `9825c6ade524b83bcd9475b777d4e67e07e9e66c`: `tools/build_catalog_package.py` (fixed-time sorted ZIP_STORED), `tools/verify_catalog_package.py` (bounded member/name/hash checks), `core/release_assets.py` (authorized asset checks). Tree audit нашёл catalog-specific archive, нет отдельного design pack. Вывод: переиспользовать проверенные общие примитивы при доказанной совместимости, не ослаблять catalog contract и не создавать второй ZIP engine. Сначала DA01 inventory/schema и DA03 generic reuse review; фактическое создание/экспорт в DA02. Архив требует фактических PNG/SVG/etc., исходников по доступности, токенов, offline gallery, manifest/hash, лицензий и visual QA, а не одного mock. Дизайн/прототип и работающий runtime — отдельные статусы. Полный контракт, альтернативы, ограничения и DA01–DA07 в [#187](https://github.com/TalonSQU/TESSERA/issues/187). Не установлено ПО, нет принятого архива/benchmark, policy and schema planning only. TESSERA первый собственный пилот, отдельная переносимость.

Начальная self-use inventory: полный Git tree принятой 0.1.24 (`truncated=false`) содержит 423 blob-пути. По явному набору расширений svg/png/jpg/jpeg/webp/ico/gif/html/css/scss/penpot/fig/woff/woff2 совпадений 0. Это не доказательство отсутствия дизайна: не проверены inline SVG/Markdown, внешние изображения, Pages, owner local/private masters. Не выдумывать существующий утверждённый архив; DA01 должен собрать реальные поверхности/исходники и статусы согласования. Нулевое число matched files не знаменатель coverage, readiness NOT_VERIFIED.


### 12.12.2026 — Project Continuity & Collaboration (#162 PD12–PD14)

Запрос владельца: продолжение работы в правильной последовательности, сверка пропущенных критериев, перенос применимых исследований в реализацию или roadmap, параллельная работа с людьми/командами/агентами во время ожидания. Проверены официальные документы: [issue dependencies](https://docs.github.com/en/issues/tracking-your-work-with-issues/using-issues/creating-issue-dependencies), [protected branches](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches), [required checks](https://docs.github.com/en/pull-requests/how-tos/merge-and-close-pull-requests/troubleshooting-required-status-checks), [git worktree](https://git-scm.com/docs/git-worktree). Зависимости и PR использовать из существующего реестра, merge queue только при наличии и согласовании, worktree lock защищает от pruning, не является распределённой блокировкой задач. Не менять настройки доступа/CI, не назначать чужие задачи. Исследование документации, не benchmark.

Gap exact main 0.1.25 `ac3d05f2dcc66a76dc6f5b6f856bdad4f2f3a0e9`: `plan_tasks.py` blob `31c1d5e8b6f3e9aaaf51abedaa819e49bd1cfc39`, `plan_work.py` `1d2daccb7f17f4e8773032610f9b44d0df6fc8dc` — действующий DAG/priority/write-scope/resources/budget, нет actor ownership и live read scope. Реализован draft `tools/plan_team_work.py` — тонкая advisory projection, не новый scheduler: вход `{"plan": <existing task snapshot>, "actor": <canonical actor ID>, "assignments": {task_id: actor_id|null}, "live_read_scope": {task_id: [relative paths]}}`, ключи ровно все задачи. Один логический project scope, до 128 задач и 32 пути чтения/записи на задачу, CLI input 2 MiB, исходный DAG проверяется до projection. Чужие/неназначенные READY не выбираются; чужой CI_FAILED остаётся HELD (в derived view WAIT_OWNER, не изменение реестра); read/write пересечения (casefold/NFC/ancestor paths) проецируются на зарезервированные pairwise resources, read/read не конфликтует само по себе. Held-held conflict консервативно останавливает новые рекомендации до reconcile. Reuse plan_work, не менять accepted skill pin. Read scope пуст только при отсутствии live read; доказательство immutable snapshot и полнота scopes — ответственность вызывающего. Нет проверки actor authentication, snapshot freshness, реальной файловой идентичности/внешнего процесса, atomic reservation, полномочий, фактического handoff, execution. CLI `python -I -B tools/plan_team_work.py --tasks <derived-team-snapshot.json>`. 

Изолированное Linux/Python 3.13.5: exact исходные Git blob hashes сверены. 10/10 initial synthetic methods PASS, самостоятельный CLI -I выявил ModuleNotFoundError; исправлен явный import path, добавлена regression entry-point test. Повторно 11/11 methods PASS, 0.009s suite (одна проба, не performance baseline), actual CLI exit 0. Финальные Git blobs исходника `83ab235b459607806c8b6ad41c0bef86ee670bc7`, тестов `e0f75143011271edff502f603a8bf902091272bf`, exact byte parity sandbox/GitHub, draft 94a7275. Собственный реальный производный snapshot: main CI 48963394271 WAIT_CI + orchestrator-draft IN_PROGRESS, два held write slots, одна read-only READY review-team-receipts, все assigned assistant (людей не имитировали в actual snapshot). Input SHA256 `8a2f429647f62fe8e9a0291c1ae1fa059b1263a662bab467a389cfe20707a23d`, stdout `e89a80a069b58137edabeb9451fde64e484752916521b03cfd763c0cac2a3ee2`, выбран только review, held/after 2/2, ADVISORY_SNAPSHOT_NOT_A_LOCK. Воспроизводимый ввод/результат в #162. Synthetic human ownership tests не actual collaborative run. GitHub CI/Windows для прототипа NOT_RUN. PD12 recovery/checkpoint и PD13 research decision/actual adoption, PD14 real multi-actor reservation/handoff остаются. Не устанавливать новый навык или менять production profile.

### 12.12.2026 — UP02: границы изоляции, durable namespace и восстановление (#159, #176, #162 PD13)

Исследование первичных документов и одного рецензируемого исследования; источники открыты 12.12.2026. Сопоставление с exact accepted main 0.1.30 и последовательными кандидатами; не подтверждение production. Решения:

| Область | Источник и факт | Решение / критерий |
|---|---|---|
| Кооперативное исключение | [LockFileEx](https://learn.microsoft.com/en-us/windows/win32/api/FileAPI/nf-fileapi-lockfileex), [Python msvcrt](https://docs.python.org/3.13/library/msvcrt.html): ограниченная область блокировки; mapped view не защищён; освобождение после смерти может запаздывать | ADOPT: native marker вне транзакции, запрет записи конкурентом. После подтверждённого exit допускается только ограниченное ожидание получения lock (5 с, шаг до 0.1 с); никаких повторов mutation. Новый исполнитель вновь наблюдает под lock. Живой конкурент отказывается сразу. Нативная приёмка NOT_RUN. |
| Ownership / Desktop | [DACL / access token](https://learn.microsoft.com/en-us/windows/win32/SecAuthZ/how-dacls-control-access-to-an-object), [RmGetList](https://learn.microsoft.com/en-us/windows/win32/api/restartmanager/nf-restartmanager-rmgetlist): права определяются токеном; Restart Manager наблюдает использование зарегистрированных ресурсов | ROADMAP P05: отдельный owner-attested maintenance window, подтверждение roots и права/изоляции; read-only диагностический Restart Manager только для конкретных файлов, результат не доказательство отсутствия будущих writer. Не вызывать RmShutdown, не менять ACL рабочего профиля. При неясности WAITING_RESTART/BLOCKED. |
| Identity / path race | [FILE_ID_INFO](https://learn.microsoft.com/en-us/windows/win32/api/winbase/ns-winbase-file_id_info), [CreateFileW](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-createfilew): идентификатор тома + 128-bit file ID по handle; флаг открытия reparse point | EXPERIMENT: сравнение native file ID и current path/handle; отдельные junction, ancestor swap, alias и sharing-denial controls в disposable roots. Последний компонент не доказывает безопасность всей цепочки. Не заменить существующую проверку идентичности без native parity. |
| No-overwrite | [Python os.rename](https://docs.python.org/3/library/os.html#os.rename), [renameat2](https://www.man7.org/linux/man-pages/man2/rename.2.html): Windows rename отказывает при существующей цели; Linux RENAME_NOREPLACE зависит от FS, разные mount points могут отказать | RETAIN: exact profile_move c4503621616e143c06a73fbc7594b99748bf15f1; не заменять на os.replace/shutil.move/copy-delete, не делать overwrite fallback. Файловая атомарность одной операции не атомарность пакета. |
| Linux sync | [fsync(2)](https://www.man7.org/linux/man-pages/man2/fsync.2.html): file sync не обязательно сохраняет directory entry | EXPERIMENT: после exclusive create — file fsync и parent dir fsync; после rename — оба parent handles, сверка identity. Заранее подтвердить staged data/roots; ошибки после изменения — неопределённый результат, не повторять. Не объявлять power-loss PASS. |
| Windows sync | [Python os.fsync](https://docs.python.org/3/library/os.html#os.fsync) вызывает _commit; [FlushFileBuffers](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-flushfilebuffers), [MoveFileExW](https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-movefileexw): отдельные документированные flush/move гарантии, volume flush требует администратора | ROADMAP: исследовать documented handle/write-through API в disposable NTFS, без elevation, без TxF и без copy-delete. Не утверждать гарантию parent namespace/power loss из одного file fsync или флага WRITE_THROUGH. |
| Crash consistency | [SQLite atomic commit](https://www.sqlite.org/atomiccommit.html), [Mohan et al., OSDI 2018, CrashMonkey/Ace](https://www.usenix.org/conference/osdi18/presentation/mohan): моделирование неполных/переупорядоченных writes и bounded crash states | ADAPT методы, не импортировать движок: сохранять независимый oracle, отдельные границы операций и повреждённые записи; затем isolated disposable VM/disk crash-replay с восстановлением файловой системы и точным FS/storage profile. SQLite не обеспечивает атомарность внешних rename. Не заявлять, что process kill равен power cut. |

Фактический отдельный Linux pilot: Python 3.13.5, kernel 6.18.64, overlay (/tmp) 4/4 OK (0.010 s), tmpfs (/dev/shm) 4/4 OK (0.002 s). Четыре метода в каждой среде: exclusive create + file/parent fsync; renameat2 NOREPLACE + sync обоих родителей + identity; EEXIST сохраняет destination; symlink-root отказ. SHA256 pilot 841b2a691754842f47f9dc32c5aff938e6d6ba987ec35e8dd097e38428c7911b, result ad58480f1fab2ecfe3c060336409cc041f4567e83216247a15a4984313a7bb70. Стенд самостоятельный stdlib/ctypes, не exact TESSERA module, не benchmark; tmpfs вообще не persistent medium, overlay не representative owner NTFS. Сохранность при отключении питания не исследована. Следующее: после текущего P04 CI отдельный fixture Linux directory-sync/error injection с реальным no-overwrite primitive; затем Windows handle/ownership pilot и отдельный native acceptance. Не добавлять production writer или менять version/pins/ZIP в этом draft.

#176 Resource governor. [GitHub REST rate limits](https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api), [troubleshooting](https://docs.github.com/en/rest/using-the-rest-api/troubleshooting-the-rest-api), [best practices](https://docs.github.com/en/rest/using-the-rest-api/best-practices-for-using-the-rest-api), [GITHUB_TOKEN](https://docs.github.com/en/actions/concepts/security/github_token). Anonymous 60/hour per originating IP; user-context PAT/OAuth/App-user requests normally share 5000/hour across repos; installation token budget per installation (normally at least 5000/hour), workflow GITHUB_TOKEN documented 1000/hour/repo (Enterprise exceptions). Connector auth type UNKNOWN; observed 5000 is not proof of identity or shared account scope. Secondary quotas cannot be directly queried; 403/429 alone ambiguous. Failed request headers take precedence over separate rate_limit snapshots; use only fixed safe headers (status, remaining/reset/resource, retry-after), bounded serial queue and validated immutable object cache keyed by repository identity + object OID + representation. Never cache mutable refs as immutable; exact fresh gates preserved. A 403 without rate evidence stays unknown/access refusal, no credential escalation or blind replay. Add synthetic budget-scope cases and cooldown planner under #176 before live adoption; retain current diagnostics and limits. #189/#192 repeated failures with nonzero core remain unresolved; successful rerun not causal evidence. No new tokens, no bypass, no extra polling. #162 PD13: link source -> decision (ADOPT/RETAIN/EXPERIMENT/ROADMAP) -> existing issue -> acceptance evidence; avoid duplicate skill/engine.

### 12.12.2026 — UP02/PD12: завершённый результат вместо накопления черновиков

[Google small CLs](https://google.github.io/eng-practices/review/developer/small-cls.html): самостоятельное изменение с относящимися к нему тестами; [GitHub required checks](https://docs.github.com/en/pull-requests/how-tos/merge-and-close-pull-requests/troubleshooting-required-status-checks): проверки нужны на актуальном SHA. ADOPT: объединить зависимые reverse observation/fixture/recovery changes по одному критерию, сохранять один integration slot, не ослаблять проверку exact PR/main/tag. Более крупные независимые эксперименты не смешивать. Не заявлять измеренное ускорение до сравнения CI.
[gh skill update](https://cli.github.com/manual/gh_skill_update), [gh skill install](https://cli.github.com/manual/gh_skill_install), [preview notice](https://cli.github.com/manual/gh_skill): pinned skills пропускаются, force перезаписывает локальные изменения, но не очищает дополнительные файлы; update может затрагивать разные scopes. RETAIN: проверка точного дерева/lock, отдельная миграция и no blanket force/unpin. Не использовать как замену UP02. [Codex Build skills](https://learn.chatgpt.com/docs/build-skills?product=breeze): автоматическое обнаружение, fallback restart, дубликаты имён не объединяются; [OpenAI evals](https://developers.openai.com/blog/eval-skills?site_locale=en): отдельно outcome и process. ADOPT: P07 проверять discovery/explicit invocation и реальное поведение; не считать файловую транзакцию активацией. Источники открыты 12.12.2026, фактическое поведение клиентской версии владельца NOT_VERIFIED.
[Microsoft RmRegisterResources](https://learn.microsoft.com/en-us/windows/win32/api/restartmanager/nf-restartmanager-rmregisterresources), [RmGetList](https://learn.microsoft.com/en-us/windows/win32/api/restartmanager/nf-restartmanager-rmgetlist): регистрируются конкретные файлы, есть registry writes, каталог приводит к ERROR_ACCESS_DENIED. DEFER: только ограниченная profile-nonmutating диагностика конкретных файлов при необходимости, не глобальный read-only хоста и не доказательство отсутствия writers. Не вызывать shutdown/restart автоматически. Решения и конечные критерии P04–P07 в PROFILE_UPDATE_PRODUCTION.

### 12.12.2026 — P04-F: проверка прямого/обратного перехода

[SQLite rollback journal](https://www.sqlite.org/atomiccommit.html) и [SQLite on Linux](https://sqlite.org/lpc2019/doc/trunk/briefing.md): исходное состояние фиксируется до изменения; синхронизация журнала и его каталога предшествует изменению данных. [SQLite isolation](https://www.sqlite.org/isolation.html): блокировки и журнал решают разные задачи. [CrashMonkey/Ace](https://www.microsoft.com/en-us/research/publication/crashmonkey-and-ace-systematically-testing-file-system-crash-consistency/): bounded operation sequence и независимый recovery oracle. ADAPT: отдельный фиксированный oracle прямого сценария, подготовка lock intent/stage перед изменением skill, проверка каждого шага и всех выбранных деревьев, сохранение неизменяемого forward evidence и точных object IDs при обратном ходе. Не внедрять SQLite или новый журнал: текущие canonical metadata journal и no-overwrite primitives подходят к fixture, обычный batch_apply manifest отклоняет historical plan. Forward fixture не доказывает полноценный forward recovery engine, durable namespace или устойчивость при потере питания. Исследование primary sources 12.12.2026; решение и критерии P04-F в PROFILE_UPDATE_PRODUCTION.

### 12.12.2026 — P04-U: приоритет реального historical upgrade

Проверен live latest immutable Release v0.1.1 и четыре annotated skill refs, exact VERSION и skill tree (матрица в PROFILE_UPDATE_PRODUCTION). Сопоставление с OWNER_REPORT 11.12: четыре повышения версии, 3/4 конфликтных lock rows. Исходный профиль не наблюдался сегодня. В existing profile_migration.plan тип UPGRADE_REVIEW уже выделен, обычный profile_batch_apply.manifest требует BATCH_PREFLIGHT_OBSERVED, profile_lock.plan проверяет canonical current/prior pins, same-version validator требует одинаковый raw/tree. ADOPT: закончить текущий P04-F, затем отдельный P04-U с раздельными old/new scopes и повторным использованием принятых ordinary примитивов; не подменять historical plan ordinary receipt. Блокер конфликтов сохраняется до доказанного владения lock и явного решения. RETAIN: [gh skill update](https://cli.github.com/manual/gh_skill_update) имеет широкий поиск scopes, skips pinned, force overwrites локальные файлы и оставляет дополнительные; не использовать blanket update. [gh skill install](https://cli.github.com/manual/gh_skill_install) поддерживает explicit dir, но это не доказательство изоляции lock. [Codex Build skills](https://learn.chatgpt.com/docs/build-skills?kbid=111697): разные scopes и duplicate names, автоматическое обнаружение/restart fallback; [skill evals](https://developers.openai.com/blog/eval-skills?site_locale=en): separate explicit/implicit/negative controls. [Windows AccessCheck](https://learn.microsoft.com/en-us/windows/win32/SecAuthZ/how-dacls-control-access-to-an-object): effective permissions зависят от access token и DACL, не доказательство ownership всех lock rows или отсутствия будущих writers. Не изменять ACL, не добавлять автоматическую остановку. [RmRegisterResources](https://learn.microsoft.com/en-us/windows/win32/api/restartmanager/nf-restartmanager-rmregisterresources) имеет registry side effects; [RmGetList](https://learn.microsoft.com/en-us/windows/win32/api/restartmanager/nf-restartmanager-rmgetlist) требует конкретные ресурсы; оставить только необязательную диагностику после согласования. Никакого нового модуля ради этих выводов; сначала приёмка P04-F и обновление реальных входных фактов. Источники открыты 12.12.2026.

### 12.12.2026 — уточнение по исходнику gh 2.106.1 и реальным деревьям P04-U

Исправление предыдущего пересказа справки: [gh skill update](https://cli.github.com/manual/gh_skill_update) обещает оставить дополнительные файлы; [upstream issue #14647](https://github.com/cli/cli/issues/14647) оспаривает это. Независимо получен точный `pkg/cmd/skills/update/update.go` из тега v2.106.1, blob ae231011d8851332faa43deaa7a9386153cddbb8: `swapDirectoryContents` переносит ВСЕ существующие entries в temporary backup, затем staged entries в destination, затем пытается удалить backup; `restoreBackup` игнорирует ошибки отдельных операций и удаления backup. Вывод из исходника, не новый native тест: успешная замена не гарантирует сохранение extra files; даже при ошибке не следует считать rollback подтверждённым. Предыдущие записи об extra files отражали справку, не фактическую гарантию. RETAIN: no blanket gh update/force/unpin, независимые snapshots и retained backup.

[GHSA-q2rq-2r2v-2jm5](https://github.com/cli/cli/security/advisories/GHSA-q2rq-2r2v-2jm5), 25.11.2026: affected >=2.90.0 <=2.105.0, patched 2.106.0; older entries without repository ID still warn rather than prove identity. Current CI pin 2.106.1 exceeds fix threshold for this advisory; no claim of general security. TESSERA's account rename makes stable repo ID and no network fallback to legacy alias material; don't use old gh 2.105.0 for actual profile update, no automatic repair. [Git ls-tree](https://git-scm.com/docs/git-ls-tree) and [TUF specification](https://theupdateframework.github.io/specification/latest/): bind paths and target digests to exact versions, prevent mix-and-match and downgrade; adapt principles, no TUF compliance claim or new dependencies.

Независимый read-only compare восьми exact historical/target Git trees из матрицы UP02 (nontruncated recursive trees, только blob entries, changed = same path different blob OID or mode):

| Skill | Old files | New files | Added | Removed | Changed |
|---|---:|---:|---:|---:|---:|
| microversion-release | 26 | 26 | 0 | 0 | 18 |
| project-audit | 35 | 35 | 0 | 0 | 10 |
| project-cleanup | 20 | 24 | 4 | 0 | 13 |
| repository-workflow | 26 | 30 | 4 | 0 | 8 |
| Всего | 107 | 115 | 8 | 0 | 49 |

Отличаются public trees, не локальные bytes. Новые пути Cleanup: references/CLEANUP_EXECUTION.md, references/CLEANUP_EXECUTION.en.md, scripts/cleanup_executor.py, tests/test_cleanup_executor.py. Workflow: references/GITHUB_AGENT.md, references/GITHUB_AGENT.en.md, scripts/github_preflight.py, tests/test_github_preflight.py. ADOPT P04-U: раздельные old/new file scopes, verified from each raw tree, digest-bound; union только scope замены. Без этого 2/4 старых деревьев не проходят same-shape observer. Не ослаблять проверку unexpected content.

### 2026-12-20 — Установка и обнаружение навыков

Проверены спецификация [Agent Skills](https://agentskills.io/home), документация [Codex](https://learn.chatgpt.com/docs/build-skills), [установка](https://cli.github.com/manual/gh_skill_install) и [обновление](https://cli.github.com/manual/gh_skill_update). Клиент использует метаданные для обнаружения и выбора инструкций. Обнаружение не гарантирует выбор. Закрепление источника и версии помогает воспроизводимости, но не подтверждает сохранность локальных правок при обновлении.

Решение — использовать существующие каталог, проверку закреплений и безопасную установку. Добавить доступный вход, поиск по задаче, явный выбор области и версии, предварительный план и проверку конфликтов. Обновление существующих навыков требует отдельной приёмки сохранности и отката. Риск — дубли имён и устаревшие инструкции. Обязательные внешние сервисы и автоматическая перезапись профиля не нужны.

Гипотеза ценности — сокращение времени до первого корректного применения. Пилот на временных профилях: 4 положительных, 4 отрицательных и 4 неоднозначных запроса. Измерить время, выбор, ложные активации и сохранность изменений. Ориентир — 4/4 положительных, 0/4 ложных активаций на отрицательных и отсутствие перезаписи. Неоднозначные случаи оценить вручную. Спрос и экономическая выгода не измерены, клиентский пилот NOT_VERIFIED. План продолжения — [передача работы](CODEX_INSTALL_HANDOFF.md).


### 2026-12-29 — #126: структура корня и рост проекта

UPDATE к PC01–PC05. Вопрос — какие элементы корня нужны инструментам и как избежать повторного появления лишних файлов. Проверены [Python pyproject](https://packaging.python.org/en/latest/specifications/pyproject-toml/), [Cargo manifest](https://doc.rust-lang.org/cargo/reference/manifest.html), [Go go.mod](https://go.dev/doc/modules/gomod-ref), [GitHub Actions](https://docs.github.com/en/actions/get-started/quickstart), [gitignore](https://git-scm.com/docs/gitignore). Пути обнаружения зависят от инструмента и версии. Git ignore не меняет tracked файлы и не подтверждает воспроизводимость.

Сопоставлены корневые списки [CPython v3.13.5](https://github.com/python/cpython/tree/6cb20a219a860eaf687b2d968b41c480c7461909), [Cargo 0.88.0](https://github.com/rust-lang/cargo/tree/99624be96e9d213b0e9b1e36451271f24e4a41d8), [Go 1.24.0](https://github.com/golang/go/tree/3901409b5d0fb7c85a3e6730a59943cc93b2835c). В CPython корневые configure.ac и Makefile.pre.in, у Cargo Cargo.toml и Cargo.lock, у Go исходники в src и go.env в корне. Наблюдение списка не доказывает ненужность других файлов или пригодность структуры для иных проектов.

ADAPT: использовать проектную политику каждого элемента с источником и потребителями; для отчётов проверить уникальность, ссылки и производителя, для запускателей аргументы и режимы. [cargo clean](https://doc.rust-lang.org/cargo/commands/cargo-clean.html) имеет dry-run, но без ограничений удаляет target. [pip cache](https://pip.pypa.io/en/stable/topics/caching/) и [npm cache](https://docs.npmjs.com/cli/v11/commands/npm-cache/) имеют собственные области действия. Сначала проверить версию, область и общих потребителей; команды очистки не запускались. Не вводить универсальные лимиты размера и автоматическое удаление. Первый срез сверяет только предоставленные записи; полнота, реальные зависимости, повторная сборка и измерение роста требуют отдельных доказательств.


Дополнение к #126 от 29.12.2026. [Go workspaces](https://go.dev/ref/mod#workspaces) могут объединять несколько модулей, поэтому проверяй go.work и вложенные go.mod. [Windows call](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/call), [start](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/start) и [VS Code tasks](https://code.visualstudio.com/docs/debugtest/tasks) задают разные способы вызова и рабочие каталоги. Для похожих запускателей сравни аргументы, cwd, режимы, ярлыки и внешних потребителей. Эквивалентность требует проверки запуска. Решение ADAPT, автоматическое объединение не разрешено.

### 29.12.2026 — #140 Skills over MCP

[Спецификация](https://modelcontextprotocol.io/extensions/skills/overview) требует привязки URI к исходному серверу, проверки размера и SHA-256, frontmatter и полного манифеста до активации. Чтение ресурса не активирует навык. ADAPT: локальная сверка предоставленных байтов; аутентификация, согласие и реальный клиент остаются отдельными проверками.

### 29.12.2026 — #126 зависимости Hyper-V

[Get-VMHardDiskDrive](https://learn.microsoft.com/en-us/powershell/module/hyper-v/get-vmharddiskdrive) поддерживает подключения VM и checkpoint, [Get-VMSnapshot](https://learn.microsoft.com/en-us/powershell/module/hyper-v/get-vmsnapshot) сообщает о контрольных точках, [Get-VHD](https://learn.microsoft.com/en-us/powershell/module/hyper-v/get-vhd) показывает метаданные диска на доступном хосте. [Руководство Microsoft](https://learn.microsoft.com/en-us/troubleshoot/windows-server/virtualization/hyper-v-snapshots-checkpoints-differencing-disks) описывает цепочки differencing и ограничения доступа к shared storage. ADAPT: проверять переданный граф и транзитивно сохранять родителей. Полнота внешних потребителей и незарегистрированных конфигураций требует независимого наблюдения. Слияние и удаление дисков не разрешены.

### 29.12.2026 — #126 разреженное восстановление

[Microsoft Sparse File Operations](https://learn.microsoft.com/en-us/windows/win32/fileio/sparse-file-operations) описывает явную поддержку sparse и ограничения записи нулей. [FSCTL_SET_SPARSE](https://learn.microsoft.com/en-us/windows/desktop/api/winioctl/ni-winioctl-fsctl_set_sparse) отмечает файл разреженным. ADAPT: переносимая репетиция может позиционироваться по нулевым блокам и сверять байты. На Windows это не подтверждает sparse allocation. Native allocation, квоты и восстановление приложения требуют отдельных измерений.

### 29.12.2026 — #126 отказ доступа и политика

[PowerShell Execution Policies](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_execution_policies/) описывает приоритет групповой политики. [Closing and Deleting Files](https://learn.microsoft.com/en-us/windows/win32/fileio/closing-and-deleting-files) отмечает ограничения открытых дескрипторов. ADAPT: при отказе фиксировать доступную категорию ошибки и прекращать операцию. Отсутствие видимого процесса не доказывает отсутствие дескриптора. Не менять политику, не закрывать чужие дескрипторы и не повторять операцию обходным способом. Причина конкретного отказа требует отдельного наблюдения.

### 29.12.2026 — #140 уточнение контракта MCP Skills

[Официальный обзор](https://modelcontextprotocol.org/extensions/skills/overview) отмечает SEP-2640 как Final и отдельно указывает, что поддержка SDK и хостов развивается. [Текст спецификации](https://skills.extensions.modelcontextprotocol.io/specification/beta/skills) описывает ревизию MCP 2026-07-28 или новее. Сервер объявляет resources и io.modelcontextprotocol/skills, реализует skills/list и skills/get; resources/directory/read доступен только при directoryRead=true. Идентичность включает сервер и URI. Полный список resources содержит размер и SHA-256 исходных байтов каждого файла, включая SKILL.md, с пределами 512 записей и 16 MiB. Значение dynamic не даёт проверки содержимого.

При чтении сверяй размер и digest с удерживаемой записью, а frontmatter с прочитанным SKILL.md. При расхождении не используй файл, обнови запись и отзови согласие, привязанное к прежнему составу. Digest сервера подтверждает согласованность ответа, доверие к серверу требует отдельной проверки. Для TESSERA применим локальный контрактный тест подмены и коллизии URI; поддержка конкретного клиента остаётся NOT_VERIFIED до нативного испытания. Постоянный MCP-сервер не требуется.

### 29.12.2026 — #140 композиция ограничений

[OASIS XACML 3.0, приложение C](https://docs.oasis-open.org/xacml/3.0/xacml-3.0-core-spec-en.html) описывает разные способы объединения решений. В C.2 запрет имеет приоритет, а неопределённые результаты учитываются отдельно. Это полезный ориентир для проверки конфликтов и ошибок входа.

Для TESSERA выбран ограниченный offline-контракт пересечения allow с возможностями хоста и исключения deny. Он не реализует язык XACML и не подтверждает техническое применение политики клиентом. Проверка реальных прав остаётся задачей хоста. При расширении контракта нужны отдельные отрицательные тесты неизвестных и неопределённых решений.

### 29.12.2026 — #140 проверка второго клиента

[Claude Code Skills](https://code.claude.com/docs/en/skills) описывает проверку frontmatter через `claude plugin validate` для каталога навыков. Автоматический выбор зависит от описания и контекста. Результат валидации не подтверждает выбор или выполнение.

На Windows Claude Code 2.1.260 проверил 15/15 входных файлов каталога на c651c672 и отклонил 15/15 испорченных копий. Codex CLI 0.166.0 обнаружил те же 15 файлов в отдельном репозитории. Сводный digest и ограничения приведены в [Agent Skills Standard](AGENT_SKILLS_STANDARD.md). Следующий шаг — отдельно проверить фактическое применение выбранного навыка в разрешённом клиентском пилоте.

## 30.12.2026 — диагностика HTTP 403 в проверках установки

В [CI 52630471481](https://github.com/TalonSQU/TESSERA/actions/runs/52630471481) два вызова gh сообщили 403. На второй попытке неуспешные задания прошли. Причина отказа не установлена. Наблюдавшийся запас основной квоты не исключает вторичный лимит или отказ доступа. [Документация GitHub](https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api) описывает ожидание по заголовкам и ограниченный backoff при подтверждённом лимите. Текст gh позволяет отметить только явно сообщённую причину. Не выдавать классификацию за заголовки ответа и не разрешать повтор автоматически.

PR CI 52638934485 сообщил `PRIMARY_LIMIT_REPORTED` в Linux. В CI 52640840052 Windows сообщил остаток core 0 из 5000 и reset 1798588981. Это подтверждает исчерпание для данного запроса, причина предыдущих отказов неизвестна. Порядок workflow сохранён. Повторять после сброса и проверять полный набор проверок.

## Связи исследования с Project Bootstrap

`python -B tools/plan_bootstrap_research.py` читает ограниченный JSON из stdin.
Передай `research` в формате карты цитирования, явный `max_age_days`,
`requirements` с id, claim_ids и acceptance, а также `decisions` с id,
requirement_ids, outcome и reason. Значение schema_version равно 1.
Допустимые решения — ADOPT, INTEGRATE, ADAPT, BUILD, DEFER, REJECT.

Сверка отмечает отсутствующие решения, утверждения и случаи без актуальной
полной непротиворечивой поддержки для ручного анализа. Отпечаток связывает
весь вход. Записанная поддержка не доказывает смысловую связь, подлинность
источника или полноту поиска. Решения не исполняются.
Неполные, недоступные и устаревшие источники поддержки или контраргументов
также требуют ручного анализа. Поле unresolved_sources перечисляет их по ID утверждения.

## 30.12.2026 — #156 границы независимой разработки

**Факты и пределы источников.** [CMU SEI](https://sei.cmu.edu/library/cleanroom-software-engineering-reference/) описывает Cleanroom Software Engineering как процесс спецификации, проверки корректности и статистического тестирования. Это отдельное понятие от организационной изоляции при независимой реализации. [ВОИС](https://www.wipo.int/en/web/copyright/activities/software) различает выражение программы и идеи, а также отмечает различия патентных режимов. [ВОИС о коммерческой тайне](https://www.wipo.int/en/web/trade-secrets) описывает независимое получение сведений и зависимость защиты от применимого права и обстоятельств.
[Директива ЕС 2009/24/EC](https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=CELEX%3A32009L0024) отдельно регулирует охрану программ и условия действий для совместимости. [Руководство Роспатента](https://rospatent.gov.ru/ru/documents/ruc_evm_bd/download) относится к регистрации программ в РФ и приводит нормы об охране и исключениях. Актуальную редакцию закона нужно проверять на дату решения. [US Copyright Office](https://www.copyright.gov/ai/) рассматривает вклад человека в охраноспособность AI-результатов в США. [ВОИС о товарных знаках](https://www.wipo.int/en/web/trademarks) описывает отдельную охрану обозначений.

**Вывод для процесса.** До разработки фиксировать разрешённый источник, условия доступа и лицензии, функциональные требования без переноса чужого выражения, ограничения передачи и собственные решения. Отдельно проверять патенты, обозначения, договоры, конфиденциальность и обязательную атрибуцию. Публичный доступ и независимая реализация сами по себе не подтверждают право использования.

**Граница.** Это обзор источников для CR01, без юридического заключения и проверки конкретной юрисдикции или компонента. CR02 требует согласованного контракта с #140. До этого CR03–CR09 не запускаются. При неясных правах остановить передачу и запросить профильную проверку. Техническую изоляцию и авторство подтверждать отдельно.

### 30.12.2026 — пределы наблюдения квоты GitHub (#165, #176)

[Документация GitHub](https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api) прямо указывает, что обработка в разных регионах может давать разные значения оставшейся квоты даже в одном окне. Это возможное объяснение расхождения, не установленная причина конкретного отказа. В [CI 52812744719](https://github.com/TalonSQU/TESSERA/actions/runs/52812744719) отказ REF сообщил 0/5000 и reset 18:36:30 UTC, отдельная проверка позднее сообщила 4562/5000. У второго отказа lookup тега сохранился только HTTP_403. Заголовки первого ответа имеют приоритет для ожидания; классификацию второго не выводить из соседнего запроса. Статус повторной проверки фиксировать отдельно.

### 30.12.2026 — проверка кандидата интеграции (#162)

[GitHub: required status checks](https://docs.github.com/en/pull-requests/how-tos/merge-and-close-pull-requests/troubleshooting-required-status-checks) различает проверки последнего head и test merge commit, а также ожидаемый источник проверки. Проверки старых коммитов не удовлетворяют требованию. Для пилота фиксируем точный кандидат, приложение проверки и актуальные правила. Политика пилота требует success и может быть строже настроек GitHub. Нативные правила, очереди и сложные требования к ревью требуют отдельного наблюдения. Синтетическая сверка не подтверждает полномочия.


### 31.12.2026 — маржинальный вклад (#139)

[U.S. Small Business Administration](https://www.sba.gov/counseling/plan-your-business/break-even-point-calculator/)
использует разницу цены и переменных затрат при расчёте порога окупаемости.
В пилоте #139 ограничиваем дополнительный объём меньшим из доступной
производительности и подтверждённого либо явно предположенного спроса.
Это допущение модели для одного периода, без доказательства продаж. Отрицательная
маржа и неизвестные значения сохраняются. Не переносить результат в денежный
поток автоматически.

### 31.12.2026 — предварительный план исследования (#181)

[PRISMA-P](https://www.prisma-statement.org/s/PRISMA-P-checklist.pdf) описывает
предварительную фиксацию критериев отбора и источников для систематических
обзоров. Для технического пилота #181 используем ограниченную адаптацию
подвопросов, предположений, критериев и условия остановки. Она не подтверждает
полноту поиска или соответствие PRISMA-P.

### 31.12.2026 — визуальные коллизии названий (#182)

[Unicode UTS #39, revision 34](https://www.unicode.org/reports/tr39/tr39-34.html)
определяет skeleton через LTR bidiSkeleton. Для внутреннего преобразования
предусмотрены NFD, удаление Default_Ignorable_Code_Point, отображение по данным
и повторная NFD. Общий случай также учитывает двунаправленное отображение.
Результаты зависят от версии Unicode и при смене версии требуют пересчёта.
Равенство skeleton может давать избыточные совпадения.

**Решение.** Не считать NFKC/casefold проверкой UTS #39. Для будущего пилота
потребуются закреплённые данные Unicode, версия алгоритма и тесты разных
направлений текста. Проверка не доказывает юридическую доступность имени.
В текущем screen_names остаётся только ограниченная сверка предоставленных
имён. Внешние реестры и реальные языковые пилоты NOT_VERIFIED.

### 31.12.2026 — пример исследования Unicode (#181, #182)

[UAX #15](https://www.unicode.org/reports/tr15/) различает каноническую NFD
и совместимую NFKC. Вместе с ранее изученным разделом UTS #39 это обосновывает
различие нормализации и визуального сходства. Оба документа одного издателя,
поэтому независимое подтверждение не установлено. [Ретроспективный пример](../skills/deep-research/references/UNICODE_EXAMPLE.md)
отмечает оба источника PARTIAL и не заявляет предварительную регистрацию или
полноту поиска.

### 31.12.2026 — эталонная проверка Agent Skills (#166)

**Факты.** В [agentskills/agentskills](https://github.com/agentskills/agentskills)
проверены README, спецификация, корневой LICENSE и README skills-ref на точном
коммите `83021e2be457a9b6679148719c1f6074f0ad975e`. Корневая лицензия Apache-2.0.
README описывает skills-ref как демонстрационную библиотеку без назначения для
production. Текущий CI уже проверяет навыки закреплённым исходником и
хешированными зависимостями. Исходники кандидата в этом исследовании не запускались.

**Решение.** Сохранить существующую эталонную проверку в CI. Не вводить библиотеку
в рабочий runtime без измеренного пробела и проверки зависимостей. Проверка
лицензий всех зависимостей, производительности и нативной активации не завершена.
Чтение через подключённый GitHub не подтверждает анонимный маршрут. Отдельный
живой анонимный пилот #400 наблюдал метаданные и один коммит TESSERA в
[PR CI](https://github.com/TalonSQU/TESSERA/actions/runs/52884200232).
Повторить сравнение при смене закреплённой версии или появлении измеренного пробела.

### 31.12.2026 — обнаружение и установка навыков (#166, #159)

**Источники.** Историческое сравнение Astryx от 20.12 восстановлено из
сохранённой работы. [Astryx](https://github.com/meta/astryx) и его
[архитектура](https://github.com/meta/astryx/wiki/System-Architecture) описывают
дизайн-систему React. [Закрытый issue #3373](https://github.com/meta/astryx/issues/3373)
сообщал о неочевидной настройке компилятора после копирования компонентов.
Это сообщение пользователя о конкретной версии, текущий дефект не подтверждён. Текущая архитектура описывает готовый CSS для обычного использования.
[Codex Build skills](https://learn.chatgpt.com/docs/build-skills) описывает
выбор инструкций по метаданным. [gh skill install](https://cli.github.com/manual/gh_skill_install)
и [update](https://cli.github.com/manual/gh_skill_update) документируют источник,
закрепление версии и пропуск закреплённых навыков при обновлении.

**Решение.** ADAPT для входа в каталог, поиска, явного выбора области и версии,
предварительной диагностики конфликтов. Использовать существующие CATALOG и
проверки установки. REJECT для обязательного npm, копирования компонентов React
и перезаписи AGENTS.md или рабочего профиля. Обнаружение навыка не доказывает
его фактическое применение.

**Проверка гипотезы.** На отдельных временных профилях сравнить текущий и
предлагаемый вход на одинаковых 12 задачах, по четыре положительных,
отрицательных и неоднозначных. Измерить время до корректного применения,
ложные активации и сохранность изменений. Цель для пилота — 4/4 положительных,
0/4 ложных активаций на отрицательных и отсутствие перезаписи. Неоднозначные
случаи оценить отдельно. Реальный клиентский пилот и экономическая выгода
NOT_VERIFIED; повторить при изменении механизма установки или выбора.

На 31.12.2026 19:34 UTC анонимный GET через Capability Discovery
наблюдал [meta/astryx](https://github.com/meta/astryx) main
`6cdd510c624005381b1c4584d6ee00a161d587b0`, tree
`8eda39e079d344e7f26298b8db9c630daaef6c78`. Покрытие ограничено
метаданными и одним коммитом. Лицензия, подлинность источника и практическая
польза NOT_VERIFIED; разрешение на внедрение не выдано.

Для этой сверки через подключённый GitHub прочитаны
[README](https://github.com/meta/astryx/blob/6cdd510c624005381b1c4584d6ee00a161d587b0/README.md)
и [LICENSE](https://github.com/meta/astryx/blob/6cdd510c624005381b1c4584d6ee00a161d587b0/LICENSE)
на том же коммите. Корневая лицензия MIT. README описывает проектный и
глобальный CLI. Лицензии зависимостей, исполнение CLI и польза для TESSERA
отдельно не проверены.
