# Publication Studio — решение PS01 (кандидат)

**Русский** | [English](PUBLICATION_STUDIO_COMPOSITION.en.md)

Снимок: 40646e4bba8b4af4e5f08dd45b42a5caa8cb9fc3. Issue #228. Документальный проект, не приёмка.

## Решение
Начать с опциональной композиции, без нового pin и без отправки публикаций. VK и Telegram — обязательные профили первого среза. Не вводить SDK, scheduler, БД или внешний API ради проверки черновика.

| Ответственность | Решение |
|---|---|
| Источники и тезисы | Deep Research: переиспользовать |
| Визуальный brief | Design Direction: переиспользовать |
| Доказательства | Project Audit: переиспользовать |
| Транспорт и сверка отправки | Integration Operations: вне первого среза |
| Реальные исходные фото | #229: отдельная зависимость для сохранения объектов |
| Редакционный контракт и правила поверхности | новый узкий helper, не самостоятельный навык |

## Вход и выход
Brief: идентификатор снимка, цель, audience, platform, surface, route, visibility, разрешённые claim IDs, ссылки на исходники, политика правок. Отдельные brief для публичного профиля и закрытого клуба. Последняя явная правка действует только в её scope. Неизвестные правила не заменять догадками.

Профиль правила: platform, surface, route, rule_id, unit, boundary, source, checked_at, evidence_class, expiry. OFFICIAL_REQUIREMENT, OBSERVED_CLIENT, RECOMMENDED_PRESET, UNKNOWN не взаимозаменяемы. Схема VK не доказывает доступность метода; Bot API не описывает ручной UI Telegram.

Выход: copy-ready текст, перечень claim IDs, manifest медиа, отчёт правил и ограничения. Отдельные статусы STRUCTURE_VALID, FILE_VERIFIED, EDITORIAL_REVIEW, PLATFORM_PREVIEW, OWNER_ACCEPTED, PUBLISHED. По умолчанию публикация NOT_RUN.

## Первый срез
1. Датированные правила для Telegram Bot API и VK wall/story с явными UNKNOWN при отсутствии подтверждения.
2. Проверка текста и метаданных фото, без заявления о декодировании по одним метаданным.
3. Реальные feed/story файлы и проверка crop в заявленной модели; native preview отдельно.
4. Синтетический кейс двух аудиторий, негативные тесты stale rule, scope mismatch, private claim, clipping, already published.

Источники для повторной проверки перед реализацией: https://core.telegram.org/bots/api ; https://github.com/VKCOM/vk-api-schema ; https://core.telegram.org/api/stories . Они уже перечислены в #228; здесь не утверждается новая проверка доступности или актуальности. Независимая редакционная и native приёмка остаются открытыми.

## Прототип
Из корня репозитория: `python -m unittest discover -s tests -p 'test_publication_*.py' -v`. Интерфейс review принимает заявленные идентификаторы фактов, необязательные байты PNG и явную геометрию обрезки. Нативный предпросмотр, семантическая проверка и разрешение публикации не подтверждаются.

Проверка `rules.file_verified` относится к метаданным платформы и остаётся `NOT_VERIFIED`. Отдельное `media.png_structure=PASS` подтверждает только ограниченную структуру PNG, не нативную приёмку.
