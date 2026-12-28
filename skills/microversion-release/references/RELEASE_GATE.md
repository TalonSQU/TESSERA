# План подготовки публичного выпуска

[Русский — оригинал](RELEASE_GATE.md) | [English](RELEASE_GATE.en.md)

Для обычного выпуска дождись аннотированного тега `X.Y.99`. Для следующего `X.(Y+1).0` требуется предыдущий `X.Y.99`; для следующего `(X+1).0.0` требуется `X.99.99`. Версии с PATCH 1–98 не открывают обычный выпуск. Микротеги создаются по правилам проекта независимо от публичной публикации.

Передай JSON в stdin `python -B scripts/release_gate.py`. Вход содержит schema_version=1, expected, intent, report и milestone. В expected укажи repository, version, commit, tag_object, ci_run_id из независимого доверенного источника. Report — JSON от Release Core с проверенными локальным и удалённым тегами и завершённым CI точного SHA. Milestone содержит tag, commit, tag_object, local_status=PASS, remote_status=PASS и ancestor_of_target=true. Подтверди аннотацию, VERSION, совпадение remote и родство через Git; не выводи их из одного заявления.

Intent обычного запроса использует schema_version=2, mode=current либо existing-tag, version и prepare=true. Для existing-tag нужны commit, tag_object и ci_run_id. Явный ручной запрос владельца использует schema_version=3, mode=manual-existing-tag и те же точные поля existing-tag. В этом режиме milestone может быть пустым объектом. Запрос должен быть зафиксирован в защищённом PR. Он разрешает только подготовку, публикация требует отдельной команды владельца для точного тега.

Код 0 означает PREPARE_PLAN_RECORDED, код 2 — BLOCKED. Проверяется согласованность предоставленных записей. Подлинность источников и полномочия не подтверждаются, команды не исполняются. Повтори проверки Git/CI и защиты артефакта штатным Release Core перед передачей владельцу. Скрипт не выдаёт разрешение на публикацию.
