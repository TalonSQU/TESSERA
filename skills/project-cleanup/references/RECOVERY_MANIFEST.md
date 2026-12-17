# Сверка манифестов резервных копий

[**Русский — оригинал**](RECOVERY_MANIFEST.md) | [English — перевод](RECOVERY_MANIFEST.en.md)

Опциональный помощник `python -B scripts/recovery_manifest.py` принимает один JSON UTF-8 из stdin до 4 MiB. Сравнивает **предоставленные** записи; не читает файлы проекта, резервный архив, Git или сеть и не исполняет команды. Это не новый backup engine и не разрешение на очистку.

## Вход

Объект ровно с полями schema_version=1, expected_sha256, observed_complete=true, expected, observed. Каждый манифест содержит ровно runtime_id (64 hex — независимый идентификатор runtime, не обязательно hash файла), recovery_commit (40/64 hex Git OID), runtime и recovery. Оба списка содержат записи {"path":"relative/file.txt","size":12,"sha256":"<64 lowercase hex>"}; пути относительно соответствующего логического корня, списки не смешивать. Ожидаемые runtime/recovery непустые; наблюдаемый список может быть пустым, чтобы выявить пропуск. Для legacy observed.recovery=null и observed.recovery_commit=null; неизвестный observed.runtime_id может быть null. Все нулевые identity отклоняются. Не представлять недоступный набор как пустой. observed_complete — заявление поставщика о полном охвате именно предъявленной области, не подтверждение полноты. Для legacy это только runtime.

expected_sha256 — SHA-256 независимо сохранённого canonical JSON объекта expected: Python json.dumps с sort_keys=True, ensure_ascii=True, separators=(",", ":"), ASCII без завершающего перевода строки. Порядок списков участвует в pin; сверка состава не зависит от порядка. Получить pin из доверенного независимого baseline до наблюдения; не вычислять его из вновь предъявленной копии. Совпадение pin проверяет только внутреннюю согласованность. При отсутствии независимого baseline или неподтверждённом источнике не использовать результат как evidence для восстановления.

Не более 4096 записей на каждый список, 1024 UTF-8 байт и 64 компонента на путь, размер 0..2^63-1 байт. Переиспользует переносимый path_parts из PC02; запрещает traversal, .git, reserved и неоднозначные пути. Дополнительно отказывает при дубликате/алиасе, конфликте file/descendant, алиасе родительских папок и превышении лимита 65536 префиксов/8 MiB их UTF-8 представлений на список. Поддерживаются только обычные файлы; ссылки, special, topology, ACL/ADS, ownership и пустые каталоги вне контракта, их наличие требует отдельного доказательства. Не обходить лимиты дроблением независимого состава.

## Результат

- Exit 0 SUPPLIED_MANIFESTS_MATCH — точное совпадение обоих списков (путь, размер, hash) и идентификаторов.
- Exit 1 DIFFERENT — missing/extra/changed в любом домене или несовпадающий/неизвестный identity. Алиас между ожидаемым и наблюдаемым путём считается changed.
- Exit 1 LEGACY_RUNTIME_ONLY — совпали runtime-записи, но recovery не представлен; identity отдельно отражён как MATCH, DIFFERENT или UNKNOWN. При различии runtime — DIFFERENT.
- Exit 2 BLOCKED — невалидный/неполный ввод, неподдерживаемый путь или неверный pin.

Возвращает только агрегированные счётчики и фиксированные статусы, без имён, хешей или путей. Всегда deletion_authorized=false, provenance=NOT_VERIFIED, live_completeness=NOT_VERIFIED, recovery_exercise=NOT_VERIFIED. Не вычисляет reclaimed space. Runtime MATCH не равен полной резервной копии. Для реальной приёмки нужны независимый источник, точная ревизия, полное наблюдение состава/типов, восстановление в изолированной среде, проверка ссылок/зависимостей, актуальности и политика хранения. Даже полный MATCH не разрешает удаление.

## Основание и проверка

[BagIt RFC 8493](https://www.rfc-editor.org/rfc/rfc8493.html) разделяет список payload и проверку контрольных сумм; [restic check](https://restic.readthedocs.io/en/v0.16.5/045_working_with_repos.html) различает структурную проверку и чтение данных. Используем общий принцип, не реализуем BagIt/restic и не добавляем зависимостей. PC02 path_parts и проверка состава по подходу существующего skill_tree; Fixture Integrity остаётся независимым контрактом отрицательных тестов. Подготовлены тесты на совпадение, разные recovery при равном runtime, legacy, отсутствующие/лишние/изменённые записи, алиасы, ложный pin, неполное наблюдение и реальные временные файлы. CI и живое восстановление ожидаются. #126 #183.

Адресная Linux fixture: 12/12 тестовых методов PASS, Python 3.13.5, 4.740 с. Точные Git blobs исходника и тестов сверены (f2cc92b53d6ffc30e5b1e7b70fbe66054799ca9b и 8d23a2c961935a34ff6182baeaeab5014ba0f12b); dependency path_parts/PlanError воспроизведена в изолированном модуле из прочитанного PC02. Полный import оригинального PC02, Windows и CI ещё NOT_VERIFIED; настоящий backup не изменялся.

Повторная адресная Linux fixture: 12/12 PASS, Python 3.13.5, 4.111 с. Все четыре полных Git blobs сверены: recovery_manifest.py f2cc92b53d6ffc30e5b1e7b70fbe66054799ca9b, test_recovery_manifest.py 8d23a2c961935a34ff6182baeaeab5014ba0f12b, cleanup_plan.py 4c8349456a95bfabc2d498ef68e71e0ff2f0b5f6, inventory.py 2059692d550fd4b380cae3e8fe24540bf5c9ffe0. Реальный импорт оригинальных PC02/PC01; без stub. Windows, полный каталоговый CI, клиентская активация и живое восстановление NOT_VERIFIED. Настоящие данные не изменялись.
