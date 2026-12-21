# Design Direction visual quality roadmap

[Русский — оригинал](DESIGN_DIRECTION_ROADMAP.md)

## Purpose and handoff

Help the agent improve real interfaces while preserving product purpose, identity, accessibility and working flows. Results must be verifiable in the target stack. The skill supports new concepts and bounded changes to existing screens. When installed and discovered by the client, its description can guide selection. Verify actual activation in a new session.

As of 21 December 2026 the candidate is PR #258, branch `feature/visual-review-evidence`, based on `feature/ui-catalog-ranked-search` (PR #254). The candidate before this documentation update was `65ad6ce49f89a9fb4faa55f661ec48a0d6f869b8`. The SHA changes with subsequent commits. Recheck current heads, base, CI, versions and open PRs before resuming. This snapshot does not establish current GitHub state.

The owner's original local branch contained unfinished changes. Preserve them. The candidate was prepared separately. Merge, release, tags and profile installation follow the project's authorization and procedures. Overall candidate CI failed. Remote installation of an older tag and historical shard reconciliation produced the same error codes on the base. Windows, secret checks and both historical shards passed. The aggregate gate remains red.

## User needs and boundaries

- For a new screen, identify the audience, primary task, brand and stack constraints. Compare distinct directions, select against the brief and implement with existing components.
- For an existing screen, identify specific obstacles to completing tasks. Record location, impact, severity, evidence and outcome. Leave a successful screen unchanged or propose targeted refinements.
- Evaluate hierarchy, readability, spacing, control states, responsive behavior, accessibility and product identity. Judge decoration in context.
- Measurable value remains unproven. A screenshot cannot establish conversion gains, time savings or superiority. Mark unavailable checks NOT_VERIFIED.
- External transfer, paid generation and publication require appropriate authorization. Exclude personal data and secrets from evidence.

## Prepared capabilities

| Area | State | Evidence and limits |
| --- | --- | --- |
| Procedure | PARTIAL | [VISUAL_REVIEW](../skills/design-direction/references/VISUAL_REVIEW.en.md) is linked from the skill. The agent makes semantic decisions. |
| Local capture | PARTIAL | `skills/design-direction/scripts/ui_capture.py` captures an already running literal-loopback HTTP page. Python Playwright and trusted Chromium must be available separately. No automatic installation. |
| Evidence checks | PARTIAL | `visual_review.py` checks the state matrix, paths and SHA-256 of supplied files. PASS cannot establish content, provenance, aesthetic quality or accessibility. |
| Tests | PARTIAL | 89 skill tests, two skipped by default. A separate browser test ran on a synthetic screen and checked POST blocking. This is not a user-product trial. |
| Activation | NOT_VERIFIED | An accepted exact version must be installed and selected in a new client session. A SKILL.md file cannot prove selection. |
| User impact | NOT_VERIFIED | Blind comparisons, task completion, cost and time have not been measured. |
| Remote and native screens | NOT_VERIFIED | Authorized captures can be supplied manually. Automated collection is absent. |
| Asset generation and video | NOT_STARTED | Deferred until demand, rights, cost and security are assessed. |

## Current tool contract

### Capture

From the skill directory run `python -B scripts/ui_capture.py --url http://127.0.0.1:3000/ --output <new-absolute-directory> --state home-light --width 1280 --height 800 --theme light`. Optionally pass `--browser-executable <absolute-path>`. The destination must be new and its parent must exist. Output contains capture.png and capture.json with a hash, state and request counters.

Only HTTP on 127.0.0.1 or ::1 without credentials, query or fragment is accepted. External addresses, redirects, WebSockets and methods other than GET/HEAD are blocked. Browser request restrictions do not constitute a complete network sandbox. GET may change server state. Use a trusted test application without real data. Inspect the image for incomplete loading when requests were blocked or failed. Theme sets browser preference and the application may ignore it. DOM readiness does not guarantee application readiness. Inspect the actual state.

Missing dependencies or launch failure remain NOT_VERIFIED. Do not download a browser or change the environment without authorization. A write failure may leave partial output. Inspect it before retrying and select a new name. Never delete automatically.

### Verification

Define expected states independently before changes. Each has id, viewport.width, viewport.height and theme (light/dark/system). In version 1 evidence, provide captures with state_id, viewport, theme, before and after. Each file has a relative path and SHA-256. Findings contain state_id, severity (info/minor/major/critical), location and summary. Paths must stay inside the evidence directory without links or redirects.

Run `python -B scripts/visual_review.py --scope expected.json --evidence evidence.json`. Exit 0 confirms coverage and integrity of supplied files. Exit 1 means INVALID and exit 2 means NOT_VERIFIED. Inspect images and exercise flows separately. Identical bytes in distinct files are allowed and may indicate no change. The tool cannot establish authenticity or assess content.

### Manual acceptance

Compare equal dimensions, themes, data and states. Check the primary task, keyboard operation, visible focus, labels, errors and empty states. Check contrast and scaling with appropriate tools. Record who checked what and remaining gaps. Screenshots cannot replace interaction testing. Do not claim a whole scenario passed when checks were unavailable.

## Verification protocol for the next contributor

### Preparation and evidence

1. Choose an authorized test project and one scenario with an observable result. Record source revision, permitted files, launch method, test data, viewport sizes, themes and states. Specify transition steps and expected results for each state.
2. Capture the baseline and confirm actual readiness. The same URL can differ because of data, fonts, time, animation, cache and preferences. Use fixed test data and the same environment. Record exceptions.
3. Describe findings by location and impact. Critical blocks the main task or creates substantial risk, major significantly impedes a task, minor is a local difficulty, and info is an observation. This is a manual classification without automatic severity inference.
4. Choose minimal changes and preserve approved components and text meaning. Record the decision, changed files, verification and residual risk for each finding. Note intentionally retained decisions.
5. Capture the same states, inspect images and exercise flows. Check focus, navigation order, input errors, empty states, zoom and contrast against applicable criteria. Repeat observations or record gaps when states differ.
6. Retain only authorized anonymized evidence. Record environment, revision, collection method and limitations. Report automated checks and manual review separately.

### Formats and reproduction

The expected.json example defines the matrix before changes. Add a separate entry for each size, theme and state.

```json
{"version":1,"states":[{"id":"home-light","viewport":{"width":1280,"height":800},"theme":"light"}]}
```

The evidence.json example is a template. Replace SHA-256 placeholders with actual 64-character lowercase hexadecimal values and place files relative to evidence.json. Example paths are not created automatically.

```json
{
  "version": 1,
  "captures": [{
    "state_id": "home-light",
    "viewport": {"width": 1280, "height": 800},
    "theme": "light",
    "before": {"path": "before/capture.png", "sha256": "<sha256-before>"},
    "after": {"path": "after/capture.png", "sha256": "<sha256-after>"}
  }],
  "findings": [{
    "state_id": "home-light",
    "severity": "minor",
    "location": "Header",
    "summary": "Primary action label wraps at the target width"
  }]
}
```

Run checks from the skill directory. Transfer artifact records from capture.json and adjust relative paths. Define the matrix and state descriptions independently of captures. The command does not start the application or assess visual quality.

```text
python -B scripts/visual_review.py --scope expected.json --evidence evidence.json
python -B -m unittest discover -s tests -v
```

### Interpreting results

| Observation | Action |
| --- | --- |
| CAPTURED with blocked_requests or failed_requests | Inspect the image and missing resources. Do not assume complete loading. |
| NOT_VERIFIED during capture | Check trusted browser, Python and authorized local address. Use an authorized manual capture when unavailable. |
| INVALID | Correct schema, paths, hash or state mismatch. Recheck the file before replacing a hash. |
| NOT_VERIFIED during verification | Supply missing authorized evidence or record the gap and reason. |
| PASS | Only supplied file coverage and integrity are confirmed. Verify state authenticity, quality and flows separately. |
| Error after directory creation | Inspect partial files, retain needed data and choose a new name. There is no automatic deletion. |

### Comparative pilot criteria

Define criteria and scoring before the trial. Include primary task completion, functional regressions, keyboard accessibility, substantiated visual findings, time and cost where available. Compare identical tasks and conditions and record missing measurements. Keep reviewer preference separate from objective results. A small pilot identifies process problems and cannot establish market demand. Resolve primary-flow regressions before expanding capabilities.

## Roadmap

The order reflects dependencies. Reassess the need and available inputs before each stage. Revise priorities when user needs change.

### DD01 — finish candidate integration

State PARTIAL. Check PR #254 and #258, exact SHAs, root and skill versions and tags. Investigate the old remote installation failure and historical witness reconciliation separately from design changes. Record reproduction on the base SHA. Fix shared infrastructure in a separate change with its own checks. After the base is accepted, recalculate the candidate version and check conflicts. Repeat mandatory CI on the exact HEAD. Acceptance requires all gates green or an explicit blocker without a release claim.

### DD02 — verify discovery and portability

State NOT_VERIFIED. After acceptance and authorized installation, test selection through a natural request and explicit invocation in a new session. Include an unrelated request as a negative control. Record client, version, model, exact tag and observed activation. Repeat the manual workflow without a browser. Acceptance requires evidence of selection and execution separately from file presence. Never automatically install an experimental version into the working profile.

### DD03 — run a comparative pilot

State NOT_STARTED. Prepare three anonymized tasks — a landing screen, dense dashboard and form with errors. Fix the source, model, stack, budget and criteria. Compare ordinary execution, the current procedure and its prior version. Vary order and give results to an independent reviewer without variant labels. Record keyboard task completion, regressions, hierarchy findings, time and available cost. Report disagreements and small-sample limitations. Acceptance requires a reproducible protocol and conclusions about improvements, regressions and unknowns. Simplify the process if there is no benefit.

### DD04 — close state verification gaps

State NOT_STARTED. Use pilot results to determine whether readiness, theme and manual state controls are needed. First reuse the target project's testing tools. For new parameters define time bounds, actual-theme checks, failure behavior and compatibility. Add negative tests and a real-browser trial. Acceptance requires comparable before/after states and an honest refusal when equivalence cannot be established.

### DD05 — assess extended integrations

State NOT_STARTED. Assess remote viewing, native windows, asset generation and video separately for demand, data rights, cost and manual alternatives. Remote viewing needs authorized destinations, internal-network protection, redirect controls, no credential transfer and consent for external transmission. Generation needs prompt disclosure, cost estimation, approval per paid operation, rights to results and a local fallback. Video needs permission for assets, time and size bounds, frame checks and no hidden uploads. Acceptance requires demonstrated need and a safe prototype with negative tests. Until then these functions remain deferred.

### DD06 — evaluate and maintain

State NOT_STARTED. After the pilot compare quality, regressions, time and cost against predefined criteria. Check RU/EN documentation, compatibility and security when browser behavior changes. Record a decision to continue, simplify or stop. Avoid features without demonstrated value. Update this roadmap and the existing debt register as evidence changes.

## Next session

1. Open AGENTS.md and apply Repository Workflow. Check Git status, worktrees, current base and remote refs through the project's approved route. Preserve unfinished owner work.
2. Check PR #254 and #258, current SHAs and CI. Do not transfer a prior PASS to a new HEAD. Resolve DD01 without bypassing gates.
3. Read the main SKILL.md, VISUAL_REVIEW and this roadmap. Check catalog version and dependency boundaries. File presence cannot establish installation or release.
4. After integration proceed to DD02 and DD03. Choose a minimal pilot and record evidence. If blocked, continue independent checks or documentation.
5. Update statuses, SHAs, results and the next action here. Keep evidence free of secrets and personal paths. Follow microversion and project verification rules when finishing.

To resume, ask “Continue Design Direction from docs/DESIGN_DIRECTION_ROADMAP.md at the first available stage.” The current session can end after this handoff.

## Candidate 0.0.8

[Visual Toolkit](../skills/design-direction/references/VISUAL_TOOLKIT.en.md) adds local source hints, language guidance, briefs, SVG textures, full-page capture and cut-based video. Remote capture, automatic image generation and smooth video transitions remain unavailable. Browser and encoder trials use synthetic inputs. Recheck CI and client activation before acceptance.
