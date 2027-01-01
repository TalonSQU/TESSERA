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

Run: `python skills/photo-collage-print/scripts/collage.py --spec layout.json --output collage.png --report report.json`. `matte` sets letterbox color; `allow_reuse:true` permits repeat sources; `overwrite:true` permits replacement of output and report but never inputs. Array order controls compositing. The renderer does not support perspective, masks or torn-edge overlays.
## Layout planning

From the skill directory run `python scripts/plan_layout.py --template templates/four-grid.json <photo1> <photo2> <photo3> <photo4>`. The command reads photos through Pillow and outputs JSON with `layout`, `assignments` and warnings. Save the `layout` object as JSON for `collage.py`. Photo paths must resolve relative to the saved file.

The planner assigns each unique photo to one rectangular slot. It first minimizes assignments below the requested DPI, then area loss from aspect differences and source size. Contain does not upscale small photos. `full_slot_dpi` describes filling the slot, while `effective_dpi` reflects the actual scale. The default is `contain`. Cropping requires both `--fit cover --allow-crop` and visual review. Rotation, masks, overlaps and decorative layers are rejected. The planner does not analyze faces or image semantics. Check the hashes in `assignments` before rendering. Results always require review.

The self-test uses `four-grid.json` and temporary synthetic photos. It checks planning, rendering and unchanged inputs. Script Git blob `588dc59b97567977bbd31a2c608c59aa61c676a1`, test blob `00d5684d5fbaf3c8e92e97ac3b08515c887eded8`, template blob `976a29bcfc2a785fcad46735e776b70416186a47`. Local Windows Python 3.14 with Pillow passed 49 skill tests. Real visual and print acceptance remain separate.


## Explicit composition data

Pass `--composition <metadata.json>` to use manually supplied attributes.
The object contains `schema_version: 1`, `sources` keyed by exact source SHA-256,
and `slots` keyed by template slot ID. Each source has `tags` and
`protected_px` rectangles `[left, top, right, bottom]` in oriented image
coordinates after EXIF. Each slot has `preferred_tags`. Empty lists mean no
preferences or protected regions.

```json
{"schema_version":1,
 "sources":{"<sha256>":{"tags":["detail"],"protected_px":[[10,20,80,90]]}},
 "slots":{"<slot-id>":{"preferred_tags":["detail"]}}}
```

This is a schematic example. List every source and slot with its actual hash
and ID. The planner minimizes protected-region crop conflicts first, then
declared tag mismatches, then low DPI and area loss. For `cover`, it checks
the centered crop using the slot's pixel dimensions. A conflicting selected
slot falls back to `contain` and emits `PROTECTED_CROP_FALLBACK`.
`--fit cover --allow-crop` is still required for cropping. The user supplies
the tags. No face detection or aesthetic scoring is performed. Inspect the
result visually.

The geometry check does not guarantee that small details remain visible
after scaling.

## Render verification

From the skill directory run `python scripts/verify_collage.py --spec <layout> --report <report> --image <image> --expected-count 7`. It checks source count and order, current SHA-256, dimensions, DPI, bounds and overlaps, output hash and report consistency. Low source resolution and output aliases require review. The output is read through one handle with size and modification-time checks. PNG/JPEG/TIFF output is limited to 50 million pixels and 512 MiB. This check does not prove pixel content or text correctness. Visual and print QA remain NOT_VERIFIED.

The self-test creates seven synthetic photos for a 300×400 mm layout and checks the result. Negative tests alter hashes, sources, DPI and overlaps. Script Git blob `f0eea7af32b13e6230cbb544be9a7fa313e25953`, test blob `35b7fc6af7164112b316fe7aa58a1baeedb0efec`. Windows Python 3.14 with Pillow passed 57 skill tests.

The independent `test_pixel_oracle.py` compares every pixel of a 3543×4724 PNG against predefined positions for seven synthetic photos and detects a one-pixel alteration. It checks source SHA-256 hashes. Test Git blob `95a6d8caa23b1e3ea9aed0d34110f718edf23d88`. Coverage is limited to uncropped rectangular placement, with no face or print assessment.
Local Windows Python 3.14 with Pillow: `python -B -m unittest discover -s skills/photo-collage-print/tests -p test_pixel_oracle.py -v` passed 1 test. Comparison uses strips.
