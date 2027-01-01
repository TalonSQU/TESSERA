# Visual review and polish

## Measuring screenshot differences

`python -B scripts/visual_diff.py --before before.png --after after.png --threshold 0`
compares two equally sized PNGs. The bounded RGB/RGBA8 profile excludes ancillary
PNG chunks and permits up to 4 MiB and 4,194,304 pixels per file. Pillow is
optional and is never installed automatically. Exit 2 means Pillow is missing,
exit 1 means invalid input, and exit 0 means a measurement was produced.

A pixel changes when the largest absolute difference in any RGBA channel exceeds
the threshold from 0 to 255. `bounds` is a rectangle with exclusive right and
bottom edges, or `null`. The result includes input hashes. Verify screenshot
versions, states and provenance through the existing visual review contract.
The measurement does not establish quality, correctness or design acceptance.

[Русский — оригинал](VISUAL_REVIEW.md)

Use this procedure for a bounded change to an existing screen.

1. Establish the task and its success conditions. Record the approved identity, essential flows, target states, viewport and theme matrix, and the permitted files. Capture a baseline when possible.
2. Build a finding list. For each item record the location, affected task, evidence and severity. Check hierarchy, spacing, text, contrast, controls, focus, responsive behavior and motion as relevant. Keep successful decisions.
3. Select the smallest set of changes that addresses the highest-impact findings. Compare alternatives against the brief. If the screen already meets the goal, recommend no change or a few specific refinements.
4. Implement within scope using existing tokens and components. Group changes by finding and verify the affected flow after each group. Preserve content, behavior and rollback.
5. Repeat the original state matrix. Inspect the images and test keyboard access and task completion. Associate each finding with its outcome and evidence. Record unavailable checks as NOT_VERIFIED.
6. Report changes, remaining risks and evidence limits. File integrity alone cannot establish visual quality, accessibility or usability. Obtain appropriate authorization for writes, external transfers and paid operations.

## Capture a local screen

With Python Playwright and a trusted Chromium available, capture an already
running local application from the skill directory.

```text
python -B scripts/ui_capture.py --url http://127.0.0.1:3000/ --output <new-absolute-directory> --state home-light --width 1280 --height 800 --theme light
```

Use `--browser-executable <absolute-path>` for an installed browser. The command
creates a new directory containing a PNG and hash metadata. Capture before and
after in separate directories, then place the `artifact` records in the evidence
document's `before` and `after` fields with paths relative to that document.
Configure the application's own theme controls when needed.
The `activity` fields count blocked and failed requests. Inspect the image
for missing content when either count is nonzero.

Only HTTP loopback without credentials or URL parameters is accepted. Other
addresses, redirects, WebSockets and write methods are blocked in the browser
context. Use a trusted test application without real data. Local captures can
contain personal data and a server may have side effects on GET. Inspect the
application first. Missing browser dependencies are never installed automatically.
For remote or native screens, use an authorized viewing tool and supply captures
manually.

The synthetic TESSERA screen self-test is in `tests/test_visual_browser.py`.
It requires Python Playwright and `TESSERA_UI_BROWSER` set to the absolute path
of a trusted Chromium. Without the variable it is skipped. The test checks two
captures, POST blocking, hashes and coverage. It does not establish the quality
of the real TESSERA interface.
A separate test checks matching and mismatching theme markers on a local page.

## Theme marker during capture

Pass `--theme-marker-id <html-id>` if the application exposes its current
theme in a visible element. Before capture, the tool waits for the element
and reads its trimmed text. Only `light` and `dark` are accepted. For a
specific requested theme, a mismatch or timeout returns NOT_VERIFIED without
a screenshot. A match records `theme_status: DECLARED_MATCH`. For `system`,
either declared theme is accepted with `DECLARED_OBSERVED`. Without a marker,
the theme status is `NOT_VERIFIED`. The `--theme` option emulates the browser's
preference and alone cannot confirm the application's theme. The marker is
page-declared information and provides no independent evidence of styling.

## Check supplied captures

With Python available, run from the skill directory:

```text
python -B scripts/visual_review.py --scope expected.json --evidence evidence.json
```

Define states independently before checking. Scope example
`{"version":1,"states":[{"id":"home-light","viewport":{"width":1280,"height":800},"theme":"light"}]}`.
Evidence has `version: 1`, a `captures` array with `state_id`, `viewport`, `theme`, `before` and
`after` (each with `path` and `sha256`), and a `findings` array with `state_id`,
`severity` (info/minor/major/critical), `location` and `summary`.
Each capture's viewport and theme must match the expected state.
Capture paths are relative to the evidence directory. Links and paths outside
it are rejected. Use lowercase SHA-256. Exit 0 confirms supplied file integrity
and coverage, 1 means INVALID and 2 means NOT_VERIFIED. The tool does not
capture screens or assess their content or authenticity.

Add `--strict-png` to validate the bounded Asset Pack PNG profile. It accepts RGB8/RGBA8 without interlacing or ancillary chunks, up to 4 MiB and 4,194,304 pixels per file. Other valid PNGs may be rejected. Row and CRC checks do not establish provenance, the declared viewport or visual quality.

[PNG specification](https://www.w3.org/TR/png-3/) · W3C.

## Build identity

For a version-specific comparison, add a `builds` object to scope with
`before` and `after` values. Use a full lowercase commit SHA-1 (40 characters)
or artifact SHA-256 (64). Add the matching `build_id` to each evidence
`before` / `after` object. Use `--require-build` to require identities.
Declared identities are checked even without the flag. `DECLARED_MATCH`
confirms agreement of declared values only. Verify screenshot provenance and
the running application version separately using launch logs or independent
evidence. The capture tool does not discover the application version.

## Waiting for readiness

HTML may load before data and handlers are ready. Pass
`--ready-id screen-ready --ready-timeout-ms 5000` to wait for a visible HTML
element ID before capture. IDs start with an ASCII letter and contain only
letters, digits, hyphens or underscores, up to 64 characters. Timeout is
100–15000 ms. A missing visible marker returns NOT_VERIFIED without a capture.
Marker visibility does not prove a scenario succeeded. Verify the action separately.
[Navigation and readiness](https://playwright.dev/python/docs/navigations) ·
[Locator waiting](https://playwright.dev/python/docs/api/class-locator#locator-wait-for).

## Build marker during capture

Supply both `--build-id <40-or-64-lowercase-hex>` and
`--build-marker-id <html-id>` to `ui_capture.py`. The visible element's
trimmed text must match before the screenshot is taken. A mismatch or timeout
produces no screenshot. The artifact includes `build_id` for
`visual_review.py --require-build`. This is a match to a page-declared marker.
It does not authenticate the running code or make the screenshot atomic.

## Linux browser pilot

CI runs the loopback fixture in the runner-provided Chrome with sandboxing enabled and hash-pinned Python wheels. It checks matching, mismatched and missing build markers. This covers the fixture only, not a real product or visual quality. Browser version follows the runner image.
