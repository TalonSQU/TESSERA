# Контракт движения

[**Русский — оригинал**](MOTION_CONTRACT.md) | [English — перевод](MOTION_CONTRACT.en.md)

Опциональная функция `scripts/motion_contract.py:review(items)` проверяет заявленный список (1–1000 элементов). Поля: id (до 256 символов), trigger (interaction, indirect, automatic, auto_update), duration_ms (целое >=0), логические essential, parallel_content, gpu_required, pause_stop_hide, reduced_motion, fallback, frequency_control; essential_reason — обоснование исключения. indirect означает косвенное взаимодействие, например hover/focus/scroll. Длительность — полное движение, включая повторы. Неизвестное состояние не заменяй false.

Результат findings содержит пары id/код. Пустой список не означает PASS: runtime и coverage всегда NOT_VERIFIED. Обоснование essential не проверяется семантически. Это консервативная подсказка, не сертификация WCAG. Отдельно фиксируй точную сборку, независимый перечень эффектов, reduced-motion, управление, клавиатуру, прерывание, GPU fallback, кадры и ресурсы в Evidence Core. Не заявляй соответствие по декларации.

Источники: [WCAG 2.2.2](https://www.w3.org/WAI/WCAG22/Understanding/pause-stop-hide.html), [WCAG 2.3.3 (AAA)](https://www.w3.org/WAI/WCAG22/Understanding/animation-from-interactions.html). Не добавляет зависимостей, не читает файлы и не запускает GUI.
