# Photo Collage Print

[**Русский — original**](../SKILL.md) | [English — translation](SKILL.en.md)

## Principle
Build print collages **without generatively modifying photographs or faces**. Compose the original images deterministically with Pillow or an existing image editor. Separate generative backgrounds require authorization; never upload private photos to external services without consent. Never overwrite source files.

## Workflow
1. Reconstruct known brief and available inputs: dimensions, orientation, DPI, unique photo count, background, captions, and restrictions. Do not repeat known questions.
2. Validate every original, recording SHA-256, pixel size, EXIF orientation, aspect ratio, and order. Match original count against slots. Hashes do not prove identity or authenticity.
3. For an existing blank-frame design, measure **interior** areas without covering borders or captions. Do not claim automatic slot detection without execution. Masks, perspective, torn-paper edges, and complex layering require a verified layered editor; the included renderer supports only axis-aligned rectangles.
4. Default to `contain` (preserves complete image, possibly with letterboxing). `cover` crops and requires approval and visual checks for edge faces. Resampling changes the pixel grid, not image content.
5. Create a [JSON layout](LAYOUT.en.md); with Pillow available run `python skills/photo-collage-print/scripts/collage.py --spec layout.json --output collage.png --report collage-report.json`. Install Pillow only with permission. Processing is offline.
6. Validate `round(mm/25.4*dpi)` for each edge: **300×400 mm at 300 DPI = 3543×4724 pixels**. Embed DPI, report hashes, image counts, and composition config.
7. Conduct independent visual QA for unchanged visible faces, correct ordering, captions and decoration. Printer QA (bleed, ICC, physical proof) is not provided. Return RENDERED/VISUAL_QA/PRINT_QA each as PASS, NOT_VERIFIED, or BLOCKED.

## Limits and self-test
No facial recognition, mask extraction, frame graphics, photo enhancement, perspective or certified print quality. Consult `design-direction` for visuals and `repository-workflow` for TESSERA operations. Skill presence does not imply activation.

Synthetic tests: `python -m unittest discover -s skills/photo-collage-print/tests -v`. Do not commit customer photos.