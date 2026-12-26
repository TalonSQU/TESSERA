# Photo Collage Print

[**Русский — original**](README.md) | [English — translation](README.en.md)

Portable Agent Skill to compose physical print collages from original photos without regenerating faces: millimeter size, DPI, default `contain`, SHA-256 and offline Pillow renderer.

`python scripts/source_inventory.py --expected-count 7 --target-mm 50 70 <photo1> <photo2> ...` checks sources without modifying them. JSON is written to stdout. The size applies to each image, and errors or low DPI require review.

[Versioned templates](references/TEMPLATES.en.md) contain validated slots, layers and masks. Rendering them requires a separate implementation.

`python scripts/extract_slots.py templates/marked-slots.svg` extracts marked slots for manual review. SVG and JSON templates are supported. For explicitly marked PNGs, use `python scripts/extract_png_slots.py <source.png> --size-mm 300 400`. For named PSD layers, use `python scripts/extract_psd_slots.py <source.psd> --size-mm 300 400`.

For rectangular slots, run `python scripts/plan_layout.py --template templates/four-grid.json <photo1> <photo2> <photo3> <photo4>`. Review the plan.

Check technical consistency with `python scripts/verify_collage.py --spec <layout> --report <report> --image <image> --expected-count 7`.

[Batch export and restoration](references/EXPORT.en.md).

[Color management](references/COLOR.en.md).

[Source workspace snapshot](references/SOURCES.en.md).

[Instructions](SKILL.md) · [JSON layout](references/LAYOUT.en.md) · [Changelog](CHANGELOG.en.md). Tests: `python -m unittest discover -s skills/photo-collage-print/tests -v`. Pillow is optional for the skill and required for inventory, planning, rendering, verification and PNG marker extraction. Artistic frames, perspective, printer color proof and human visual QA are not provided. Never publish customer photos.
