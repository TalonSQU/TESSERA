# Photo Collage Print

[**Русский — оригинал**](README.md) | [English — перевод](README.en.md)

Переносимый Agent Skill для точной сборки фотоколлажей из оригинальных фото без генерации лиц: размер в миллиметрах, DPI, режим `contain`, SHA-256 и офлайн-рендер Pillow.

`python scripts/source_inventory.py --expected-count 7 --target-mm 50 70 <photo1> <photo2> ...` проверяет исходники без записи в них. Отчёт JSON выводится в stdout. Размер задаётся для каждого кадра, а ошибки и низкий DPI требуют проверки.

[Версионированные шаблоны](references/TEMPLATES.md) содержат проверяемые слоты, слои и маски. Их рендер требует отдельной реализации.

`python scripts/extract_slots.py templates/marked-slots.svg` извлекает размеченные окна для ручной проверки. Поддерживаются SVG и JSON-шаблоны. Для PNG с явной пурпурной разметкой используй `python scripts/extract_png_slots.py <source.png> --size-mm 300 400`. Для именованных PSD-слоёв используй `python scripts/extract_psd_slots.py <source.psd> --size-mm 300 400`.

Для назначения фото прямоугольным окнам используй `python scripts/plan_layout.py --template templates/four-grid.json <photo1> <photo2> <photo3> <photo4>`. План требует проверки.

Техническая проверка результата выполняется командой `python scripts/verify_collage.py --spec <layout> --report <report> --image <image> --expected-count 7`.

[Пакетный экспорт и восстановление](references/EXPORT.md).

[Управление цветом](references/COLOR.md).

[Рабочий снимок исходников](references/SOURCES.md).

[Инструкция](SKILL.md) · [Формат JSON](references/LAYOUT.md) · [История](CHANGELOG.md). Тесты: `python -m unittest discover -s skills/photo-collage-print/tests -v`. Pillow — необязательная зависимость навыка, обязательная для инвентаризации, планирования, рендера, проверки и извлечения PNG-разметки. Художественные рамки, перспектива, печатная цветопроба и визуальная приёмка этим скриптом не обеспечиваются. Реальные фотографии пользователей не публикуются.
