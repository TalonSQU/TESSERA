# FlowParity — переход в TESSERA

[**Русский — оригинал**](FLOWPARITY_MIGRATION.md) | [English — перевод](FLOWPARITY_MIGRATION.en.md)

## Действующий источник

Канонический навык: [skills/flow-parity](../skills/flow-parity/README.md), версия 0.0.1. Установочный pin — `refs/tags/flow-parity/v0.0.1` в TalonSQU/TESSERA, объект аннотированного тега `00aeb8bb778e2f3742e1d96d12759c790debcec6`, commit `61c2da516e46e7491891212e6026e6bbc093d892`, дерево навыка `0bec17d764225ccda4acdfcbcf629fcf1b8dab0b`. Это отдельная версия с адаптированным CLI, не побайтовая замена прежнего upstream. Не перезаписывать существующую установку из другого источника или её lockfile автоматически. Для штатного обновления использовать [UPDATE](../UPDATE.md) и точный каталог; при конфликте источников остановиться для сверки. Public Release v0.1.1 не содержит FlowParity; использовать подтверждённые pin, а не приписывать навыку новый Release.

Интеграция исходников принята: каталог 0.1.40, позднее 0.1.44 CI [49247822854](https://github.com/TalonSQU/TESSERA/actions/runs/49247822854) 8/8 SUCCESS. Реальное самоиспытание offline CLI отражено в #183, #203; модельное обнаружение/исполнение навыка в рабочем Codex остаётся NOT_VERIFIED. По решению владельца 14.12.2026 отдельная native-среда и отдельный пилот больше не требуются, испытание при обычном использовании TESSERA. Не интерпретировать это как native PASS или разрешение менять рабочий профиль.

## Исторический источник и сохранение

- TalonSQU/FlowParity (исторический отдельный репозиторий, ID 1443159687), MIT; main `4dabbb1b865869e833ef3a4fcb28dd06fb3d94c5`, upstream annotated v0.0.1 object `312e56250344e65ed8382f41b052d028ac645407`; 42 tracked blobs, 3 main commits; 2 refs, 0 issues/PR/forks по наблюдению 14.12.2026. Старые ссылки — исторические идентификаторы, их доступность после удаления не гарантируется. Лицензия и происхождение в [навыке](../skills/flow-parity/references/PROVENANCE.md).
- Историческая prerelease GitHub ID 431675094, tag v0.0.1, имя FlowParity 0.0.1, создана 2026-11-02T16:10:04Z, опубликована 2026-11-02T16:10:10Z, не draft, не immutable, 0 приложенных assets. Описание и metadata сохранены в приватном комплекте preflight (SHA-256 `6a7971f514b0de9c784f210e93e7a65cea773ed26af26ef074d6107eba068fad`); полный Release body наблюдён повторно. Исторический CI run 41485014848 SUCCESS на указанном source commit; ещё два runs 41478341501 SUCCESS и 41477806966 FAILURE. Не обещать сохранность удалённых журналов GitHub.
- Git backup OWNER_REPORTED 14.12.2026: GIT_RESTORE_VERIFIED, 75 reachable objects, 44273 bytes, bundle SHA-256 `3123aff1c469bafe3f50acb4b4ae8d76b535d1a0a7559546e3172f7c467c1ecd`. Refs до/после совпали с отдельным наблюдением GitHub. Сам bundle не предоставлен удалённому проверяющему; не заявлять независимо выполненное восстановление. Не публиковать приватные пути, архив или локальные журналы.
- Wiki включена в настройках, наличие содержимого NOT_VERIFIED. Git mirror основного репозитория не включает wiki. GitHub Pages и Discussions отключены по наблюдению. Действующие внешние потребители и старые установки NOT_VERIFIED; публичный code search не доказывает отсутствие зависимостей.

## Завершение жизненного цикла

Владелец выбрал удаление старого репозитория после интеграции, вместо архивирования. До удаления: принять этот migration notice в проверенном main; сохранить приватный bundle и release metadata, проверить наличие wiki/неучтённых LFS и старых установок/потребителей; если есть — сохранить или перенести по согласованному плану. Не менять исходный upstream после backup без нового зеркала. Сверить ID и refs непосредственно перед удалением. Операция выполняется владельцем через штатный GitHub UI, не через этот навык. Нативное испытание в составе TESSERA остаётся самостоятельным наблюдением, не отдельным обязательным пилотом. Не заявлять, что удаление произошло, пока оно не подтверждено.

[Issue #203](https://github.com/TalonSQU/TESSERA/issues/203) — актуальные доказательства и открытые условия. [GitHub: backup](https://docs.github.com/en/repositories/archiving-a-github-repository/backing-up-a-repository), [delete](https://docs.github.com/en/repositories/creating-and-managing-repositories/deleting-a-repository).

## 14.12.2026 — завершение

Владелец сообщил об удалении TalonSQU/FlowParity; GitHub API с авторизацией возвращает 404. Совокупность наблюдения и отчёта владельца подтверждает retirement; #203 закрыта. Backup OWNER_REPORTED, внешний перечень потребителей не исчерпывающий, actual native use NOT_VERIFIED. Не восстанавливать отдельный репозиторий или старые pin автоматически.
