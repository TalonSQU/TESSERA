# Photo collage templates

[**Русский — оригинал**](TEMPLATES.md) | [English — translation](TEMPLATES.en.md)

The `templates/` directory contains two versioned examples. Validate the structure from the skill directory:

~~~powershell
python scripts/validate_template.py templates/two-portraits.json
~~~

## Contract 1

- `id` identifies the template and `version` uses `X.Y.Z`.
- `trim_mm` gives the trimmed width and height. `bleed_mm` extends each edge and `safe_mm` defines the inner safe-zone inset.
- `layers` contains 2–20 `photo` slots and optional `background`, `overlay`, and `mask` layers. Each layer has a unique `id` and integer `z` for stacking order.
- `rect_mm` gives `[x, y, width, height]` from the top-left trim corner. `rotation_deg` allows −45 to 45 degrees around the center. The rotated bounds must fit within the bleed.
- A photo's `mask` references a mask layer `id`. A mask uses a simple `polygon` with coordinates from 0 to 1 within the photo or a relative PNG `asset`. Background and overlay `asset` values reference relative raster files.

Validation rejects ambiguous JSON, duplicate identifiers and z values, intersecting contours, and bounds outside the bleed. Asset files are not opened by default. With `--verify-mask-assets`, Pillow checks declared PNG masks for transparent and opaque pixels and returns SHA-256. Backgrounds and overlays remain unverified. Layers may intentionally overlap. The current renderer accepts the [LAYOUT](LAYOUT.en.md) format and does not render these templates automatically. Printing and visual QA require separate checks.

## TESSERA self-test

Windows Python 3.14 and Pillow 11.3.0 validated both templates, including rotation and a synthetic transparent mask. The validator Git blob is `c61ca5b308adeb18ee7a2e5b1b42864242fb84a3`, input blobs are `a1521e719773bf4c3085c0e5b2437f6dc92bdf15` and `976a29bcfc2a785fcad46735e776b70416186a47`, and the mask SHA-256 is `869319784a5080260971943beb179962e2fac70aa6b7b5e8ca6b2e9eb49758ef`. Both runs with `--verify-mask-assets` passed. TESSERA has no approved print layout for a real print test. That requires separate rendering and visual acceptance.
