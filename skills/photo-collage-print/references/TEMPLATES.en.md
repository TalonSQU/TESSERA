# Photo collage templates

[**Русский — оригинал**](TEMPLATES.md) | [English — translation](TEMPLATES.en.md)

The `templates/` directory contains two versioned examples. Validate the structure from the skill directory:

~~~powershell
python scripts/validate_template.py templates/two-portraits.json
~~~

## Extracting marked slots

`python scripts/extract_slots.py templates/marked-slots.svg` extracts explicitly marked SVG rectangles. Contract 1 JSON templates are also supported. SVG requires millimeter dimensions, a matching `viewBox`, and `data-photo-slot`. Transformations, rounded corners and complex geometry require manual review, and overlapping rotated bounds are reported separately, without evaluating mask shapes. Styles, active elements and DTD declarations are rejected.

`confidence` reflects explicit marking. Image quality and visual slot recognition remain unassessed. Results always require `REVIEW_REQUIRED`. After review, transfer corrected coordinates into a template and validate it.

For PNGs with exact opaque magenta markers, run `python scripts/extract_png_slots.py <source.png> --size-mm 300 400`. Physical size must be explicit. 8-bit RGB/RGBA is supported up to 1 million pixels, 16 MiB and 20 connected regions. Irregular regions require correction. Touching rectangles can merge into one region. The script does not recognize photos or frames.

For PSD, run `python scripts/extract_psd_slots.py <source.psd> --size-mm 300 400`. PSD version 1, 8-bit RGB, up to 64 MiB is supported. Name a layer `photo-slot:<id>`. Bounds come from layer content metadata under the [Adobe specification](https://www.adobe.com/devnet-apps/photoshop/fileformatashtml/). Transparent margins, masks, groups and effects may change the visible area. Complex layers require manual correction. RAW/RLE channel lengths and PackBits rows are checked without reconstructing pixels. ZIP layers require review, and ZIP composites and PSB are unsupported. Results always require review.

The self-test creates a temporary PSD from the axis-aligned rectangles in `two-portraits.json`, excluding rotation and masks. Script Git blob `1186366fbc3d7a822229d51ab8da3b1df204c8ae`, test blob `8f24c98cbc7f37a691fff600174eb1fcd65c88bc`. On Windows Python 3.14 the test returned two candidates with REVIEW_REQUIRED. `python -B -m unittest discover -s skills/photo-collage-print/tests -q` passed 42 tests. Input `two-portraits.json` has blob `85534575a386cd311a75f7dd6846775ab029d024`. Truncation, duplicates, RGB channels and hidden layers are tested. Hosted CI and real Photoshop compatibility are checked separately, with the latter NOT_VERIFIED.

The TESSERA self-test on `marked-slots.svg` returned two candidates and `REVIEW_REQUIRED`. Script Git blob `e0c17480389c44a825d62cb91e23364f08d81c24`, input `57ba04efa1cde66c1ad7c066d2afce0929ebd235`. The PNG script Git blob is `ca77abf17bf3e833dbccfc86722b22bf09cbfea3` and the synthetic test blob is `1f15a5e065fb57e58d02d0779aaeec35bfa33554`. The self-test creates a PNG from the axis-aligned rectangles in `two-portraits.json` (blob `85534575a386cd311a75f7dd6846775ab029d024`), excluding rotation and masks. Other tests cover scale, transparency, shape, bit depth and limits. Linux CI installs hash-pinned Pillow; its outcome is checked separately. The local Windows Python 3.14 run with Pillow of `python -B -m unittest discover -s skills/photo-collage-print/tests -q` passed 33 tests. PNG tests are skipped without Pillow. Hosted CI and visual acceptance remain separate.

## Contract 1

- `id` identifies the template and `version` uses `X.Y.Z`.
- `trim_mm` gives the trimmed width and height. `bleed_mm` extends each edge and `safe_mm` defines the inner safe-zone inset.
- `layers` contains 2–20 `photo` slots and optional `background`, `overlay`, and `mask` layers. Each layer has a unique `id` and integer `z` for stacking order.
- `rect_mm` gives `[x, y, width, height]` from the top-left trim corner. `rotation_deg` allows −45 to 45 degrees around the center. The rotated bounds must fit within the bleed.
- A photo's `mask` references a mask layer `id`. A mask uses a simple `polygon` with coordinates from 0 to 1 within the photo or a relative PNG `asset`. Background and overlay `asset` values reference relative raster files.

Validation rejects ambiguous JSON, duplicate identifiers and z values, intersecting contours, and bounds outside the bleed. Asset files are not opened by default. With `--verify-mask-assets`, Pillow checks declared PNG masks for transparent and opaque pixels and returns SHA-256. Backgrounds and overlays remain unverified. Layers may intentionally overlap. The current renderer accepts the [LAYOUT](LAYOUT.en.md) format and does not render these templates automatically. Printing and visual QA require separate checks.

## TESSERA self-test

Windows Python 3.14 and Pillow 11.3.0 validated both templates, including rotation. The validator Git blob is `c61ca5b308adeb18ee7a2e5b1b42864242fb84a3`, and input blobs are `85534575a386cd311a75f7dd6846775ab029d024` and `976a29bcfc2a785fcad46735e776b70416186a47`. Both runs passed. The `test_transparent_mask_and_rotation` test creates a temporary PNG mask and checks transparency, a missing file and an opaque version. TESSERA has no approved print layout for a real print test. That requires separate rendering and visual acceptance.
