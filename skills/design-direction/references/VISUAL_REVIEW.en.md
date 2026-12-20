# Visual review and polish

[Русский — оригинал](VISUAL_REVIEW.md)

Use for an existing screen that needs specific improvements. This procedure
adapts the sequential critique ideas from [unslop](https://github.com/heydamir/unslop)
by Damir Sokolovsky, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
The adaptation preserves product context and checks evidence.

1. Identify the authorized screen, audience, primary task, stack, approved
   identity and required functions. Record the exact snapshot and states. If a
   browser or native interface is available, capture the original screens at
   comparable sizes and themes. Mark unobserved visual conclusions as tentative.
2. Find specific problems with their location and effect on the task. Review
   hierarchy, spacing, contrast, typography, labels, states, focus,
   responsiveness and motion. Preserve successful decisions. Evaluate gradients
   and decoration in context, including accessibility.
3. Identify the product character, one or two meaningful accents and a
   recognizable detail. Compare permitted directions with the current screen.
   If there are no major problems, suggest up to three small refinements or
   leave the screen unchanged.
4. Within the authorized scope, fix spacing, color, icons and copy, typography,
   layout, details, visuals and motion in order. Use existing tokens and
   components. Do not invent data, features or asset rights. Preserve flows,
   section order and rollback.
5. Repeat checks at the same states and sizes. Compare original and new
   captures, and check keyboard access, contrast, themes and flow regressions.
   Link each finding to its fix and observed evidence. Missing browser access,
   captures or checks means NOT_VERIFIED for the corresponding conclusion.
6. Report scope, changes, remaining risks and limitations. Static analysis and
   a valid token contract cannot establish visual quality. Writes, paid asset
   generation and publication require appropriate authorization.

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
