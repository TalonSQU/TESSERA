# Пофайловый аудит первого выпуска

[**Русский — оригинал**](RELEASE_AUDIT.md) | [English — перевод](RELEASE_AUDIT.en.md)

Это исторический аудит выпуска v0.1.0. Более поздняя пофайловая ведомость документации — в [аудите документации](DOCUMENTATION_AUDIT.md).

## Снимок перед изменением

Проверенный main v0.0.132 (6ca0673fe7929b58ee33fdb2b2502db8169edf66), CI 48112741493 SUCCESS. Промежуточный head PR #144 91293f916946071c730ab38f4e2f23e9f821e2a0 содержал 372 blob-файла, 3 409 885 байт по Git Trees API, truncated=false. Это инвентаризация метаданных, не семантическая проверка каждого файла.

Найдены устаревшие версии в README навыков, неоднозначное заявление о готовности интеграций, расхождение прежней продуктовой границы с решением владельца, два повторных отказа history scan. Документация и инструкции исправлены, код помощников навыков не изменён. Таймаут host увеличен с 480 до 660 с, job с 20 до 25 минут; охват и required checks сохранены.

## Воспроизводимая проверка

`python tools/check_release_inventory.py --repo .` в доверенном checkout читает точный HEAD через Git, каждый blob сверяется по OID и размеру, валидируется UTF-8, Python AST, JSON; для Markdown проверяются базовые относительные inline-ссылки, пропускаются fenced примеры, ссылки на внешние ресурсы и anchors. CI выводит AUDIT_FILE по каждому пути и AUDIT_SUMMARY с точным commit. REVIEW ссылок требует ручного разбора; синтаксис/identity FAIL блокирует CI. Не исполняет содержимое файлов, не пишет в репозиторий. Не заменяет semantic/code review, аудит YAML/Actions, сканеры или тесты. Внешние ссылки не проверяются этим методом.

## Границы и остаточные проверки

- Корневые документы, каталог, версии, лицензии, языковые пары, четыре skill entrypoints, примеры и ограничения — предметная проверка текущего выпуска.
- Код помощников и тесты: неизменённые runtime-скрипты сохраняют результаты exact-pin CI только для проверенных деревьев; новые деревья требуют собственный CI. Все прежние обязательные проверки сохранены.
- G09: 23 HIGH, 0 CRITICAL occurrences на v0.0.132; [SkillSpector](SKILLSPECTOR_REVIEW.md), [Tier 1](NVIDIA_TIER1.md), [advisories](DEPENDENCY_REVIEW.md), [Gitleaks](GITLEAKS_REVIEW.md). Не считать raw policy FAIL пройденной; остаточный риск заявленных операций должен быть обоснован до выпуска.
- Публикация: точные tags/tree, CI, attested ZIP, независимая проверка и immutable release. Нативная автоматизация отложена без подмены PASS.

Статус этого предрелизного аудита PARTIAL: полный пофайловый CI нового head и триаж ссылок ожидаются. Версия 0.1.0 не опубликована.

## Первое автоматизированное испытание

PR CI 48151486584, catalog job 147779495343, checkout merge SHA 7d81440d6fc1655fcf05e569eced938ae7c75e8f: AUDIT_SUMMARY — 378/378 файлов, 3 394 084 байта, Python 178, JSON 7, Markdown 174, other 19; identity PASS, 0 syntax_errors, 0 link_review_files. Проверка не охватывает anchors, внешние URL и смысл текста. Unit suite на Linux и Windows вернул один одинаковый FAIL: Microversion Release SKILL.md 10090 байт при лимите <10000. Инструкция сокращена до 9833 байт, без удаления ограничений; новый CI обязателен. Прежний FAIL не считается исправленным до PASS.

## Разбор остаточного риска в утверждённой области

База: main v0.0.132, catalog job 147641940740 CI 48112741493. Raw policy FAIL сохранён, scanner exit 1 для всех четырёх навыков, 23 HIGH, 0 CRITICAL occurrences. Предметная классификация прежних координат, не результат нового сканирования:

| Правило | Число | Область и остаток |
| --- | ---: | --- |
| AR3 | 3 | Запреты обхода в INTEGRATION.en.md и CLEANUP_PLAN.en.md, текст отказа completion_gate.py:269; не разрешение обхода. |
| E2 | 9 | 2 runtime (completion_gate.py:73, release_tag.py:132) перебирают имена среды для fail-closed; 7 тестовых совпадений, не продуктивное чтение значений. Неизвестный Git-контекст не разрешён. |
| PE3 | 9 | Cleanup: 3 runtime совпадения констант/сравнения защищённых имён и 6 тестовых occurrences; read-only metadata, не гарантия отсутствия утечки имён или гонок. |
| YR4 | 2 | Точная сигнатура agent_skill_prompt_injection_hidden_instructions установлена ранее: запрет обхода и строка fullmatch. Gate/hook остаются экспериментальными. |

Отдельный Bandit HIGH B324 — 5: tools/catalog_index.py:204, tools/check_skillspector_wheel.py:46, tools/skill_tree.py:18, tests/test_catalog_index.py:77 и :176. Все вызовы SHA-1 формируют Git object ID с заголовком blob/tree, а не password/signature digest; необходима совместимость с Git SHA-1. Это не криптографическое доказательство происхождения. Для выдаваемого ZIP независимая SHA-256/Sigstore проверка остаётся обязательной. Ничего не подавлено.

8 Semgrep dependency advisory IDs и 73 Gitleaks binary MODULE_ONLY_FALLBACK IDs остаются открытыми для обновления/достижимости. Сканеры — зависимости CI, не runtime библиотеки. Ограничения из NVIDIA_TIER1/GITLEAKS_REVIEW сохраняются; контролируемый исходный снимок, pinned checksums, минимальные полномочия, Docker read-only/no network для изолированных проверок. Не утверждать NOT_AFFECTED или устранение CVE. Нативные гонки и недоверенный filesystem вне заявленной области: применять только в доверенных проектах, без concurrent writers, профильного updater и автоматической очистки. При обнаружении блокирующего риска в заявленной области — BLOCKED. G09 — PARTIAL до свежего exact CI и сверки всех новых findings; выводы о рисках не заменяют проверку.

## Приёмка 0.0.133

Main `5e416257c1ae477da1ea6e0b701ad577b4b4fd17`, CI 48159272514 attempt 2 SUCCESS. 378/378 файлов, 3 400 581 байт, ноль ошибок синтаксиса и базовых относительных ссылок. Compactness PASS, 1279 test executions на ОС; Linux 1276/3 PASS/SKIP, Windows 1267/12. History 2216/44 789 177 bytes, 0 findings, parity PASS; область прежняя. 23 HIGH SkillSpector (те же координаты), 5 B324 Bandit, raw policy FAIL, suppression=0. Повтор тегирования PASS, пять объектов exact main. Аудит состава ZIP: 76 Markdown навыков без отсутствующих базовых относительных ссылок, 28 отсутствующих targets в README/UPDATE RU/EN исправлены ссылками на точный v0.1.0, без расширения allowlist; добавлен регрессионный тест ZIP. Семантический аудит всех файлов NOT_VERIFIED; точный CI 0.1.0 и публикация ожидаются.
