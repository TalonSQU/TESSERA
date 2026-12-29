# Photo Collage Print

[**Русский — original**](../SKILL.md) | [English — translation](SKILL.en.md)

## Principle
Build print collages **without generatively modifying photographs or faces**. Compose the original images deterministically with Pillow or an existing image editor. Separate generative backgrounds require authorization; never upload private photos to external services without consent. Never overwrite source files.

## Workflow
1. Reconstruct known brief and available inputs: dimensions, orientation, DPI, unique photo count, background, captions, and restrictions. Do not repeat known questions.
2. Validate every original, recording SHA-256, pixel size, EXIF orientation, aspect ratio, and order. Match original count against slots. Hashes do not prove identity or authenticity.
   With Pillow, run `python scripts/source_inventory.py --expected-count 7 --target-mm 50 70 <photo1> <photo2> ...` for local checks. The target size applies to each source in order. The report contains indices, hashes, dimensions, orientation and an ICC hash, omitting paths and photo contents. Review `LOW_DPI`, duplicates and errors. Without `--target-mm`, print resolution is `NOT_ASSESSED`.
3. For an existing blank-frame design, measure **interior** areas without covering borders or captions. Do not claim automatic slot detection without execution. Masks, perspective, torn-paper edges, and complex layering require a verified layered editor; the included renderer supports only axis-aligned rectangles.
   Reusable [templates](TEMPLATES.en.md) are available. Validate their structure with `python scripts/validate_template.py templates/two-portraits.json`. Rendering these templates still requires a separate implementation.
   For explicitly marked SVG or JSON, extract candidates with `python scripts/extract_slots.py templates/marked-slots.svg`. For PNGs with exact magenta markers, use `python scripts/extract_png_slots.py <source.png> --size-mm 300 400`. For PSD layers named `photo-slot:<id>`, use `python scripts/extract_psd_slots.py <source.psd> --size-mm 300 400`. Review coordinates and ambiguities manually.
4. Default to `contain` (preserves complete image, possibly with letterboxing). `cover` crops and requires approval and visual checks for edge faces. Resampling changes the pixel grid, not image content.
5. For rectangular slots, run `python scripts/plan_layout.py --template <template.json> <photo1> <photo2> ...`. Review assignments, DPI and hashes. Photos are kept whole by default. See the [JSON layout](LAYOUT.en.md). From the skill directory, with Pillow available run `python scripts/collage.py --spec <layout> --output <image> --report <report>`. Install Pillow only with permission. Processing is offline.
6. Validate `round(mm / 25.4 * dpi)` for each edge: **300×400 mm at 300 DPI = 3543×4724 pixels**. Embed DPI, report hashes, image counts, and composition config.
7. Check technical consistency with `python scripts/verify_collage.py --spec <layout> --report <report> --image <image> --expected-count 7`. Conduct independent visual QA for unchanged visible faces, correct ordering, captions and decoration. Printer QA (bleed, ICC, physical proof) is not provided. Return RENDERED, VISUAL_QA, PRINT_QA each as PASS, NOT_VERIFIED, or BLOCKED.
   For batch export and restoration into a new directory use the [verified snapshot](EXPORT.en.md). Keep reports private.
   For supplied full-bleed artwork, the [trim preview](EXPORT.en.md#bleed-geometry-and-trim-preview) checks geometry without certifying print acceptance.
   For print-service delivery, [CMYK TIFF export](EXPORT.en.md#cmyk-tiff-with-a-printer-profile) requires an explicit printer ICC. Check profile suitability and physical proofing separately.

## Limits and self-test
No facial recognition, mask extraction, frame graphics, photo enhancement, perspective or certified print quality. Consult `design-direction` for visuals and `repository-workflow` for TESSERA operations. Skill presence does not imply activation.

The inventory reads up to 100 explicitly supplied JPEG, PNG, TIFF or WebP files, limited to 64 MiB and 100 million pixels each. Multi-frame images require separate preparation. Exit code 1 means `REVIEW`. The ICC hash does not verify color fidelity. Protected storage and printer color proof remain separate steps.

For source snapshots use the [workspace procedure](SOURCES.en.md). Check parent permissions and account for retained metadata.

Synthetic tests from the skill directory: `python -m unittest discover -s tests -v`. Do not commit customer photos.
