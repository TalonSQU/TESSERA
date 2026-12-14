# Минимальный дизайн-контракт

[**Русский — оригинал**](CONTRACT.md) | [English — перевод](CONTRACT.en.md)

Формат schema_version: 1. [Включённые в пакет примеры контракта и отдельного ожидания](EXAMPLE.md). Это исторический тестовый снимок каталога 0.1.40, не текущие данные.

- project: id, заявленный точный SHA-1/SHA-256 snapshot, mode LOCAL/GITHUB/HYBRID, surface WEB/DESKTOP/MOBILE/CLI/DOCS/MEDIA/NONE, purpose, audience, stack.
- directions: 2–8 концепций с id, composition, typography, color, form, motion, rationale, tradeoff. Уникальные текстовые кортежи не доказывают содержательную новизну. selected и decision записывают выбор.
- color_applicability, color_reason, required_themes, themes. APPLICABLE требует непустое множество тем с точным покрытием; NOT_APPLICABLE требует причину и пустые темы, независимое обоснование N/A. Имена тем и ID ограничены безопасным ASCII, цвета — #RRGGBB.
- Роли background, text, muted, accent, on-accent, focus. Проверяем text/background, muted/background, on-accent/accent ≥ 4.5:1; focus/background ≥ 3:1. Отношения сравниваются без округления. Другие пары, состояния, фоны, размеры, градиенты и реальные геометрии фокуса проверяются отдельно. Это узкий поднабор, не WCAG conformance.

Отдельное ожидание: schema_version, project_id, snapshot, mode, surface, color_applicability, required_themes. Получи его из независимо установленной цели, а не из проверяемого JSON. Сравнение точное, порядок тем неважен. Без ожидания NOT_SUPPLIED; при совпадении MATCH_RECORDED, SHA-256 ожидания, authority: NOT_VERIFIED. При несовпадении не выдаётся отчёт/CSS. Удаление темы вместе с декларацией, подмена SHA и необоснованное N/A отклоняются при неизменном ожидании. Явное N/A допустимо при согласованной области.

Из каталога навыка, подставив пути к сохранённым файлам в доверенном рабочем каталоге:

~~~console
python -B scripts/design_contract.py --contract contract.json --expect expect.json
python -B scripts/design_contract.py --contract contract.json --expect expect.json --css
~~~

Только для checkout (тесты не входят в runtime-пакет):

~~~console
python -B -m unittest discover -s tests -v
~~~

Код 0 — CONTRACT_VALIDATED либо CSS в stdout; 2 — неверный вход или блокированный CSS, 3 — валидный контракт с неуспешной проверкой цвета. Без --expect даже CSS остаётся exploratory, не основанием для приёмки. Не заменяй существующие токены без отдельного решения. Никаких записей, сети или внешних пакетов в CLI. Canonical SHA-256 контракта не удостоверяет его источник. originality, source_authenticity, runtime_acceptance = NOT_VERIFIED, release_authorized = false. Не реализует DTCG, сложные токены, генерацию визуальных ассетов, нативный renderer или сквозную приёмку.

Вход — обычный файл ≤ 256 КиБ. Конечный symlink/FIFO/каталог/reparse отклоняется; наблюдаемая идентичность и метаданные проверяются до и после чтения. Не sandbox путей и не атомарная блокировка; доверенный корень и отсутствие конкурирующей записи — обязанности вызывающей стороны. Windows/native и hostile-race доказательства отдельно.

## Методика и происхождение

- [Agent Skills](https://agentskills.io/specification): переносимый формат, локальный необязательный скрипт.
- [WCAG 2.2](https://www.w3.org/TR/WCAG22/), [WCAG-EM 2.0](https://www.w3.org/TR/2026/NOTE-wcag-em-2-20260723/): контраст и область/выборка/полные процессы; последняя — информативная Group Note, не дополнительные требования.
- [Playwright](https://playwright.dev/docs/best-practices): реальное пользовательское поведение, изоляция тестов, сопоставимые среды. Не обязательная зависимость.
- [DTCG](https://www.designtokens.org/tr/2025.10/format/): возможный будущий адаптер; внутренний формат не объявлен совместимым.

Код и текст созданы в контексте проекта TESSERA для #164, без импорта стороннего SKILL.md или исходников. AI-assisted implementation, NOT_STRICT_CLEANROOM; не утверждение исключительного авторства. Права и provenance каждого реального проекта проверяются отдельно. Независимая оценка оригинальности, native GUI и production обязательны по применимости. Evidence Core — связь результатов со снимком; FlowParity — сценарии; Design Asset Pack — отдельная будущая работа #187.
