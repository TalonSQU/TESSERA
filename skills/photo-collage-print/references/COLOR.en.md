# Color management

[**Русский — оригинал**](COLOR.md) | [English — translation](COLOR.en.md)

For managed RGB export, add this to the layout JSON:

```json
{
  "color_management": {
    "target_icc": "target.icc",
    "assume_srgb": false
  }
}
```

Provide an authorized RGB ICC profile relative to the layout directory. Conversion uses relative colorimetric intent. Embedded profiles on each RGB photo and background are validated. Untagged files require explicit `assume_srgb: true`. Malformed profiles, CMYK and RGBA are rejected. `background_color` and `matte` are interpreted as sRGB and converted to the target profile.

PNG, JPEG and TIFF receive the target profile. The report records its SHA-256, and verification compares embedded bytes with the profile. Batch export checks the profile path and hash. Without `color_management`, the previous unmanaged mode remains in use.

CMYK preparation, color proofing, the specific press profile and printer requirements need separate verification. An RGB ICC profile does not establish print readiness. Avoid assuming sRGB for unknown sources without approval.

Local Windows Python 3.14 with Pillow passed 76 skill tests. A synthetic linear RGB profile checks pixel changes against an independent sRGB formula. Tests also cover malformed profiles and three formats. Implementation Git blob `07e526cdcc750df000228c4f6ceb472186551cb7`, test blob `e5c4b058395a5e669da870c8adbc07721fcba548`.
