# JSON layout

[**Русский — original**](LAYOUT.md) | [English — translation](LAYOUT.en.md)

`rect_mm` is `[x,y,width,height]` from the top-left in mm. Image and background paths are relative to the JSON file. Two photos below are **an example, not a measured seven-slot layout**.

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

Run: `python skills/photo-collage-print/scripts/collage.py --spec layout.json --output collage.png --report report.json`. `matte` sets letterbox color; `allow_reuse:true` permits repeat sources; `overwrite:true` permits replacement of output and report but never inputs. Array order controls compositing. No automatic slot extraction, perspective, masks or torn-edge overlays.