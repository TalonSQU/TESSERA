# Полуавтоматический выпуск TESSERA

[**Русский — оригинал**](RELEASE_AUTOMATION.md) | [English — перевод](RELEASE_AUTOMATION.en.md)

Владелец публикует Release. Подготовка автоматизирована по [стандарту](RELEASE_AUTOMATION_STANDARD.md); новый PAT, GitHub App и секреты не требуются. Публикация v0.3.2 зафиксирована ниже.

## Подготовка

Обычный запрос требует подтверждённого тега `X.Y.99` по [стандарту](RELEASE_AUTOMATION_STANDARD.md). Для досрочного ручного запроса владельца используй схему 3 с mode=manual-existing-tag, prepare=true и точными version, commit, tag_object, ci_run_id. Зафиксируй запрос в защищённом PR. Схема 3 разрешает подготовку, публикацию выполняет только владелец командой с `--publish --confirm-tag <точный-тег>`. Проверки CI, подписи и неизменяемости сохраняются. Обычная микроверсия intent не меняет.

Только по явному поручению изменить `.github/release-intent.json` в защищённом PR. Новый запрос использует схему 2: mode current, version, prepare=true, schema_version=2; для existing-tag дополнительно commit, tag_object, ci_run_id. Схема 1 отклоняется. Схема 3 предназначена для manual-existing-tag. Нет поля разрешения публикации в новом intent. Обычные микроверсии не меняют intent. Gate проверяет exact main CI, тег и source SHA. Sign с actions:write запускает exact tag signer. Prepare использует contents:read/actions:read/attestations:read, проверяет байты независимой LF-сборки из Git archive, точный ID, размер и SHA-256 внешнего Actions Artifact ZIP и внутреннего каталога, аттестацию, RU/EN notes. Ни draft, ни Release, ни deployment не создаются. При успехе вывести RELEASE_PREPARED: JSON receipt (schema_version, repository, version, tag, controller, control_ci, commit, tag_object, ci, preparation_run, signing_run, artifact_id, outer_bytes/outer_sha256, bytes/sha256, notes_sha256). Сохранить только объект JSON из точного CI в отдельный файл вне checkout. Он не секрет, но должен быть независимо сверён AI по GitHub. Уже опубликованный immutable Release только проверяется; mutable/draft/prerelease или недоступный API блокируются.

## Действие владельца

AI готовит exact receipt, проверяет CI и артефакт, даёт одну команду для конкретного утверждённого выпуска. Владелец использует обычный доверенный PowerShell и существующий gh auth, Python 3.13+, проверенные абсолютные gh и Git executables вне проекта и синхронизированную чистую main. Не передавать токены, не выключать TLS и не менять настройки сети; если нужен proxy, использовать уже принятый процессный маршрут. Для проверенного выпуска v0.3.2 см. запись ниже. Для будущих выпусков нужны новые доказательства.

Оператор `tools/release_automation.py owner` по умолчанию read-only; параметры --repo, --cli, --git-executable, --receipt. Неизвестный inherited Git-контекст блокирует запуск без чтения значений или изменения среды. При явном согласии владельца дополнительно --publish --confirm-tag <точный тег>. Шаблон из корня синхронизированного проекта, не команда на выпуск:

```powershell
python -I -B .\tools\release_automation.py owner --repo (Get-Location).Path --cli (Get-Command gh -CommandType Application).Source --git-executable (Get-Command git -CommandType Application).Source --receipt (Join-Path $env:TEMP 'approved-release-receipt.json') --publish --confirm-tag '<approved-tag>'
```

Контроллер проверяет ID авторизованного владельца через gh api user, точный чистый main и origin, intent, CI и тег. Не извлекает токен из gh и не использует токены CI/агента. Проверяет immutable settings через existing gh GET до draft и непосредственно перед publish; при отказе BLOCKED. Сверяет receipt с независимым rebuild и скачанным артефактом, создаёт draft через --verify-tag, независимо скачивает и проверяет его, сверяет notes и ID, публикует только проверенный draft ID. Повторный запуск для опубликованного immutable Release — только read-only verification; существующий draft блокируется, автоматического повтора записи/удаления нет. После выпуска — точные asset bytes, gh release verify/verify-asset, workflow attestation, metadata immutable=true; AI подтверждает публичный API. RELEASE_VERIFIED — только при успехе. Исторический ручной контракт: [Immutable Release](IMMUTABLE_RELEASE.md).

## Подтверждённая история

Первый публичный [immutable Release v0.1.1](https://github.com/TalonSQU/TESSERA/releases/tag/v0.1.1): release 475481924, asset 856208377, 774703 байта, SHA-256 `a9cd3f67e01ea0535d59d027d8a0f140182094d7a06ac72f70a19a210cffa3f5`. Коммит 99128263d2b3d1202be6be5b4a93c49d02ea23ca, CI 48300819216 PASS, signing 48303261794 PASS. Контроллер 48300819209: gate/sign PASS, publish FAIL IMMUTABILITY_SETTINGS_UNVERIFIED. Владелец успешно завершил выпуск существующей авторизацией gh, без нового PAT. Deployment 8409535123 — операторский success 24376596897, первоначальная ошибка Actions сохранена. [Доказательства #148](https://github.com/TalonSQU/TESSERA/issues/148). Тег v0.1.0 остаётся историческим непубликованным кандидатом; его не изменять. Новый стандарт не меняет исторические workflow или теги.

## Версионная проверка CI (#165)

Контроллер читает VERSION точного target commit через существующий доверенный Git. Профиль current (0.0.76–0.1.19) сохраняет прежний полный набор шести jobs и проверяет их identity через Release Core; sharded (с 0.1.20) использует общий review_current_ci и run/jobs/run. Другие исторические профили по-прежнему не поддержаны контроллером публикации; общий отчёт Release Core сохраняет исторические профили. Отсутствие shard или изменение наблюдения блокирует подготовку, а не приводит к понижению профиля. Никаких изменений intent, публикации, тегов, rulesets или полномочий. См. [RELEASE_CI](RELEASE_CI.md).

### Самопроверка правила рубежа

На каталоге TESSERA версии 0.2.29 из `11a98f6ce9b332a50ea6d965d9c62409b9266d90` функция required_milestone вернула None. Обычная подготовка публичного выпуска блокируется. Исторический `v0.1.99` указывает на `1c93b29234dafb6a69a16b52d2f85e7aea411fea` и является предком этой ревизии. Это проверка правила на версии проекта. Ручной выпуск и публикация не выполнялись.
Дополнительно 28.12.2026 read-only проверка контроллера с GitHub API через сетевой помощник подтвердила аннотацию, локальный тег, VERSION и родство для этого SHA. Публикация не запускалась.

Перед подготовкой нового текущего выпуска CI проверяет `python -B tools/check_release_notes.py`. Требуются обе версии notes в Git tree, совпадение номера в заголовке и рабочие относительные ссылки. Документы, добавленные после создания тега, не исправляют его содержимое.

## Проверенный выпуск 0.3.2

GitHub API 01.01.2027 подтвердил, что [v0.3.2](https://github.com/TalonSQU/TESSERA/releases/tag/v0.3.2) immutable, без draft и prerelease. ID выпуска 506467587, ID asset 983715102, 2334716 байт, SHA-256 `a867011a105b2830faac14011ffc305725653ca93e9e172a278505901b21f8b2`. Объект аннотированного тега `932c3da967cc4b96bb81e56e8c27fa9575a935f3` указывает на `e7c04b3cbdb7e81ed345b019500f81da247f9077`. Владелец сообщил RELEASE_VERIFIED с CI 53133503657 и signing 53138245096. Метаданные API сами по себе не подтверждают байты скачанного архива.
