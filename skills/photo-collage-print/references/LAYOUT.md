# JSON-композиция

[**Русский — оригинал**](LAYOUT.md) | [English — перевод](LAYOUT.en.md)

`rect_mm` — `[x,y,ширина,высота]` относительно левого верхнего угла в мм. Пути к фотографиям и фону — относительно каталога JSON. Две фотографии — **пример, не готовая разметка семи окон**.

```json
{
  "size_mm": [300,400],
  "dpi": 300,
  "background": "background.png",
  "frames": [
    {"image":"photo_01.png","rect_mm":[15,85,130,120],"fit":"contain"},
    {"image":"photo_02.png","rect_mm":[155,85,130,120],"fit":"contain"}
  ]
}
```

Команда: `python skills/photo-collage-print/scripts/collage.py --spec layout.json --output collage.png --report report.json`. `matte` задаёт цвет свободных полей, `allow_reuse:true` разрешает повторное использование, `overwrite:true` разрешает перезапись результата и отчёта, но не входных файлов. Порядок массива определяет наложение. Автоматического выделения окон, масок, перспективы или декоративных рамок нет.