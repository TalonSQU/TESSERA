# T09.04 — независимая проверка завершённого GitHub Actions

[**Русский — оригинал**](RELEASE_CI.md) | [English — перевод](RELEASE_CI.en.md)

## Назначение

Новый компонент `core/release_ci.py` проверяет **фактические данные GitHub Actions API** и не принимает слова агента о прохождении тестов за доказательства. Он предназначен для **уже завершённого** запуска workflow. Второй компонент `core/release_state.py` формирует ограниченное состояние на основе проверенных фактов, не объявляя готовым или опубликованным приложение.

Интеграция в [Release Report](RELEASE_REPORT.md) включается **только по явному флагу** `--verify-ci`. Без него отчёт остаётся локальным. При проверке требуется указывать доверенный GitHub-репозиторий, идентификатор завершённого workflow run и локальный проект с полным SHA проверяемого коммита.

## Пример команды

После полного завершения GitHub Actions:

```bash
python core/release_report.py --repo . --version 0.0.10 \
  --verify-ci --github-repo owner/repository --run-id 123456789

# Дополнительно проверить удалённый тег в том же отчёте
python core/release_report.py --repo . --version 0.0.10 \
  --verify-remote --verify-ci --github-repo owner/repository --run-id 123456789
```

Команды выше — **синтаксические примеры**, а не сведения о конкретном workflow run. Укажи фактические реквизиты доверенного репозитория и завершённого запуска. Запуск требует действительного локального аннотированного тега `v0.0.10`. Путь пользователя в публичных документах не записывается.

## Что сравнивается с GitHub

Через официальные REST endpoint `GET /repos/{owner}/{repo}/actions/runs/{run_id}` и `GET /repos/{owner}/{repo}/actions/runs/{run_id}/jobs?per_page=100` проверяются:

1. Действительный ID workflow run, точное имя репозитория и полный SHA целевого коммита.
2. `event=push`, `head_branch=main` и ожидаемый файл workflow `.github/workflows/validate.yml`.
3. `status=completed` и `conclusion=success` у всего запуска.
4. Реальный `run_attempt` у workflow и у всех обязательных jobs.
5. Успешное завершение всех jobs заранее определённого профиля, а не только обнаруженных в ответе API.
6. Полноту списка jobs: `total_count` должен совпадать с числом полученных элементов. Если jobs больше одного запрошенного API-окна (100), проверка блокируется, а не молча игнорирует часть проверок.

Отсутствующая или пропущенная job, другой SHA, другой workflow, незавершённый запуск, несовпадающий номер попытки, сетевая ошибка и недоступный API дают `ci_status=BLOCKED`, а не PASS.

## Что означает результат

В отчёт добавлены `ci_status`, `ci_run_id`, `ci_repository`, `ci_observed_commit_sha` и `ci_run_attempt`. Чистая функция `core/release_state.py` возвращает состояния `CI_VERIFIED` или `CI_AND_REMOTE_TAG_VERIFIED` только при положительных проверках.

**Важное ограничение:** поле `release_readiness` остаётся `NOT_VERIFIED` во всех состояниях T09.04. Успех workflow подтверждает выполнение зарегистрированных GitHub jobs; он не доказывает достаточность тестов, подлинность созданных бинарников, доставку приложения пользователю, GitHub Release или отсутствие уязвимостей.

## Почему проверка не встроена в текущий job публикации тега

Нельзя надёжно проверить состояние `completed/success` того же самого workflow **пока он ещё исполняется**. Это образовало бы круговую зависимость.

Поэтому `tag_microversion` продолжает подтверждать локальный и удалённый аннотированный тег после его отправки, а T09.04 отдельно проверяет **завершённый** run по запросу оператора или независимого внешнего контроллера. Автоматизация такой последующей проверки и хранение неизменяемых свидетельств будут отдельным этапом — нельзя изображать их выполненными.

## Безопасность и ограничения

- Запрос к GitHub выполняется только при `--verify-ci`; используется HTTPS и фиксированный `api.github.com`. Внешние произвольные URL не принимаются.
- В инструменте нет Git-записи, `git push`, токенов, пользовательских команд, автоматического запуска тестов или публикации.
- Применяются ограничение 15 секунд на запрос и 2 МиБ на JSON-ответ. Текст сетевых исключений, токены и заголовки ответа не публикуются в итоговом отчёте.
- Публичные GitHub Actions данные доступны без обязательного токена в пределах лимитов публичного API. Для приватных репозиториев эта версия не предусматривает авторизованный режим; это отдельное ограничение.
- Доверенное значение `--github-repo` вводится явно; приложение не доказывает независимо, что выбранный пользователем репозиторий соответствует локальному `origin`.
- Достоверность основана на GitHub REST API и HTTPS, но не на криптографической аттестации артефактов.
- Сетевые сценарии тестируются через контролируемые подмены HTTP, без вызовов внешнего API; интеграцию на реально завершённом workflow необходимо подтвердить отдельно.

## Продолжение T09.05

Модуль [Release Publication](RELEASE_PUBLICATION.md) использует завершённый CI как один из независимых фактов. Он не добавляет проверку GitHub Release в ещё работающий workflow и не создаёт круговую зависимость. Проверка источника публикации остаётся отдельной и явно запускаемой после CI.

## Проверки и статус

```bash
python -m unittest discover -s tests -v
python -m unittest discover -s skills/microversion-release/tests -v
```

**T09.04 COMPLETE** означает реализованные проверки CI, состояние отчёта и тесты. **Весь T09 остаётся PARTIAL:** ещё не реализованы финальное определение `RELEASED`, внешние доказательства публикации и безопасная координация параллельных релизов.

## Фиксированный профиль обязательных jobs — кандидат

По умолчанию `current` требует 6 jobs: validate, tag, catalog_checks, history_checks, source_secret_checks, windows_skill_checks. Историческая политика TESSERA берётся из корневого VERSION точного проверяемого коммита (не VERSION навыка, не список API): до 0.0.68 — legacy, 0.0.68–71 — parallel, 0.0.72–75 — source, 0.0.76–0.1.19 — current; начиная с 0.1.20 — sharded (восемь jobs, включая history_shard_0 и history_shard_1). Границы сверены с фактическими workflow исторических тегов. При отсутствии доверенного VERSION — BLOCKED; для других репозиториев current. Появление более новой обязательной job в старом профиле блокирует результат. Прямой API verifier по умолчанию всегда current. Нельзя автоматически понижать профиль при пропавших jobs. В отчёте ci_job_profile и ci_required_jobs. Изолированная модель алгоритма 8/8 Linux; полноценный CI кандидата требуется.


## Версионная сверка sharded и машинный интерфейс (#165)

Граница: exact 0.1.19 commit 14f8e4009b188c5e93996ed79da23246e295fdda, workflow 0d1167fd25112efc6454888cc31059559d53ce6d, [CI 48876208392](https://github.com/TalonSQU/TESSERA/actions/runs/48876208392) 6/6; exact 0.1.20 commit ae69a41d6c3f29b1ef3670524b4d111d921d2921, workflow 31129ab20b727a0d86bff299c1aae986de877f42, [CI 48885673280](https://github.com/TalonSQU/TESSERA/actions/runs/48885673280) 8/8. Исторический current не принимается вместо sharded. Публичный проверяющий sharded привязан к TalonSQU/TESSERA ID 1469133234, получает run/jobs/run (три GET), сверяет repo/head_repo, run/attempt/head/event/branch/workflow, уникальные ID и полный набор job. Для других репозиториев прежний default current сохраняется. Будущее изменение workflow требует явной ревизии профиля, не вывода из фактически возвращённых jobs.

Опциональный офлайн интерфейс из доверенного checkout: `python -B core/release_ci.py review-current`. Передай конечный UTF-8 JSON через stdin и закрой поток; внешний вызов должен иметь timeout. Предел 256 KiB, строгие уникальные ключи, только целые числа (до 20 цифр), глубина не более 32, no raw echo. Объект содержит ровно expect, before, jobs, after. expect задаётся независимо: repository, repository_id, run_id, commit_sha, branch, event, pr_id, pr_number, base_sha (для push main три PR-поля null). before/after — проекции run вокруг получения полной latest jobs, jobs — total_count и jobs. PR требует однозначную same-repo связь с exact head/base, семь успешных заданий + skipped tag job; main восемь успешных. Состояния/exit: CI_EVIDENCE_MATCH=0, BLOCKED=2, WAIT_CI=3, CI_FAILED=4, REOBSERVE=5. Не вызывает API и не пишет файлы; не доказывает свежесть, полномочия, атомарность, реальный тег или release readiness. Существующий API transport для verify_github_ci не заменён новым клиентом. До merge — повторная штатная проверка PR, базы, protection и expected_head_sha. Не выполнять запись по результату снимка.

79/79 локальных тестовых методов Linux Python 3.13.5 на точном core и целевом макете controller функций (не полный контроллер); исторические профили сверены отдельно, полная CI/Windows/live integration ожидаются. [GitHub jobs](https://docs.github.com/en/rest/actions/workflow-jobs), [REST best practices](https://docs.github.com/en/rest/using-the-rest-api/best-practices-for-using-the-rest-api), [Python JSON](https://docs.python.org/3/library/json.html).


## Параллельный SkillSpector

В историческом диапазоне 0.1.20–0.2.5 sharded требует восемь jobs. С 0.2.6 профиль sharded_snapshot требует также history_ref_snapshot. Версия 0.2.31 сохраняет девять jobs. Кандидат 0.2.32 выбирает nvidia_parallel с одиннадцатью jobs, включая skillspector_checks и integrated_nvidia_checks. Промежуточный scanner_parallel содержит десять jobs и доступен для явной проверки черновика. Выбор производится по корневому VERSION точного коммита. Отсутствие job, пропуск, смена SHA или попытки блокируют приёмку. Проверка run/jobs/run и обязательный validate сохраняются. Для офлайн проверки можно передать review-current --catalog-version <VERSION> в core/release_ci.py. Версию получи из доверенного коммита независимо. Без аргумента интерфейс сохраняет исторический sharded контракт. Новый layout требует реального CI.

Read-only сверка GitHub run 52271581649 для 90f5a9ba290d9a73524848c8432e98af095d1c53 дала CI_EVIDENCE_MATCH, 9/9 jobs для sharded_snapshot. Проверка не подтверждает новый scanner_parallel layout.

### Отмена устаревших PR

Workflow отменяет предыдущий запуск только для того же номера PR. Push и ручные запуски получают уникальную группу по run_id и не отменяются. Статическая проверка закрепляет группу и условие. Реальное поведение очереди требует GitHub CI. [Документация GitHub](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-workflow-concurrency).
