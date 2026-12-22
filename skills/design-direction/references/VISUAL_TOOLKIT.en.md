# Visual Toolkit — local visual tools

[Русский — оригинал](VISUAL_TOOLKIT.md)

Use for screen audits, redesign and polish. This procedure is part of Design Direction. Tools are optional, local and do not modify application source. HTML findings are review hints and cannot assess rendered quality.

## Process

1. Establish purpose, audience, primary task and approved constraints. Record the baseline and permitted changes.
2. Find specific obstacles. Record location, impact, severity and evidence. Review gradients, glow, decorative symbols, inconsistent spacing, crowded labels, contrast and looping motion in context. Meaningful colors and useful animation can be justified.
3. Choose the scope. Fix isolated issues directly. For systemic issues compare directions using product character, hierarchy, typography, composition and motion. Leave a successful screen unchanged or propose a few refinements.
4. Agree on the direction before a substantial redesign unless the user has authorized independent decisions. Preserve content, primary flows and working functions.
5. Group fixes by finding. Review spacing, color roles, labels and icons, typography, composition, details, visuals and motion. Order work by the dependencies of each finding.
6. Repeat baseline states, test keyboard access, contrast, zoom and flows. Inspect captures. Link findings to fixes and record unverified checks.

## Direction and visual assets

Record product purpose, character, domain associations, meaningful accent and a recognizable detail. Preserve approved colors and fonts. Neutral surfaces can emphasize content. The number of accents depends on the task and accessibility.

Use a consistent spacing and radius scale from existing tokens for cards and panels. Match density to usage. Choose charts for the data, provide labels and avoid color-only meaning. Check headline, primary action and visual readability on narrow landing screens.

An image should explain the product. Use authorized real material, an accurate preview or verifiable graphics. Never invent testimonials, logos, metrics or proof. For generation, prepare a brief with subject, lighting, composition, space for text, proportions and exclusions. Verify rights and obtain approval for external transfers or payment. The local helper does not generate images.

```text
python -B scripts/visual_toolkit.py brief --product Inventory --audience Operators --goal "Find stock" --subject "Stock table" --rights unknown --surface dashboard
```

JSON contains the brief and declared rights. Owned or licensed is the contributor's declaration. Verify rights separately.

## Source HTML hints

```text
python -B scripts/visual_toolkit.py audit screen.html
```

The helper checks a local UTF-8 HTML file up to 2 MiB. Output contains lines and rules for manual review. External styles, dynamic DOM, actual layout and accessibility are outside the check. No findings cannot establish quality.

## Languages and accessibility

For right-to-left scripts check document and local direction, logical order, mirroring of directional icons, and mixed strings with numbers, addresses and code. Test input, selection, focus, tables and dates with actual language data. Avoid manually reversing text.

For Chinese, Japanese and Korean check glyph coverage, suitable fonts, wrapping, line height and clipping. Test real strings at narrow widths and zoom. Avoid inserting spaces between characters for alignment. Across languages check accessible names, contrast, visible focus and reduced motion.

## Capture

The existing ui_capture supports `--full-page` and optional `--scroll-lazy`. Scrolling is limited to 24 steps and 16000 pixels of height. Local request restrictions remain in effect. Use new directories and inspect full_page metadata in JSON. When reached_end=false, completeness is unverified. Inspect lazy-loaded material even when true. External sites are never fetched automatically. Use authorized manual captures for them.

```text
python -B scripts/ui_capture.py --url http://127.0.0.1:3000/ --output <new-absolute-directory> --state home-light --width 1280 --height 800 --theme light --full-page --scroll-lazy
```

## Graphic effects

Prepare a JSON brightness matrix of integers 0–255, up to 128×128. The helper prints SVG to stdout. Dots, duotone and glyphs create points, two-color cells or symbols. Colors use six-digit hex. Verify rights to the matrix source. The tool does not convert arbitrary raster files.

```text
python -B scripts/visual_toolkit.py texture matrix.json --mode dots --ink "#111111" --paper "#ffffff"
```

Use effects when connected to the product. Check readability, performance and an alternative representation.

## Demonstration video

Prepare 2–12 authorized PNG files of identical even dimensions up to 4096 pixels. A version 1 manifest lists relative paths and SHA-256 values. Example structure

```json
{"version":1,"frames":[{"path":"before.png","sha256":"<64 lowercase hex>"},{"path":"after.png","sha256":"<64 lowercase hex>"}]}
```

```text
python -B scripts/visual_toolkit.py story frames.json --output <new-file.mp4> --encoder <absolute-trusted-encoder-path> --seconds 2
```

Hashes and headers are checked before local MP4 encoding with cut transitions. Seconds is 1, 2 or 3 per frame. Smooth transitions and narration are absent. The encoder runs only from the explicitly provided path and existing files are never overwritten. Inspect partial output after failure. Review the video and verify rights separately.
