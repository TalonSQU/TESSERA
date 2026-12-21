# Design Direction visual quality roadmap

[Русский — оригинал](DESIGN_DIRECTION_ROADMAP.md)

## Purpose and handoff

Help the agent improve real interfaces while preserving product purpose, identity, accessibility and working flows. Results must be verifiable in the target stack. The skill supports new concepts and bounded changes to existing screens. When installed and discovered by the client, its description can guide selection. Verify actual activation in a new session.

As of 21 December 2026 the foundation is integrated in `main` at `84f152403f7aacfde45a4c9d7e375a8bc3117f4f`, catalog version 0.1.92, Design Direction 0.0.7. PRs #254, #258 and #255 were merged. CI run 50741882857 succeeded. This establishes CI evidence for that commit. It does not establish automatic activation in a new Codex session. Recheck current refs, CI and versions before continuing.

The owner's local working branch contained unfinished changes. Preserve them and inspect worktrees before taking action.

## User needs and boundaries

- For a new screen, identify the audience, primary task, brand and stack constraints. Compare distinct directions, select against the brief and implement with existing components.
- For an existing screen, identify specific obstacles to completing tasks. Record location, impact, severity, evidence and outcome. Leave a successful screen unchanged or propose targeted refinements.
- Evaluate hierarchy, readability, spacing, control states, responsive behavior, accessibility and product identity. Judge decoration in context.
- Measurable value remains unproven. A screenshot cannot establish conversion gains, time savings or superiority. Mark unavailable checks NOT_VERIFIED.
- External transfer, paid generation and publication require appropriate authorization. Exclude personal data and secrets from evidence.

## Prepared capabilities

Historical preparation snapshot. Check current sources and the coverage map below for present status.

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

### DD01 — foundation integration

State MERGED. PRs #254, #258 and #255 were merged. The CI run above verified the stated `main` commit. Recheck current HEAD and mandatory gates before new changes.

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


## Visual development coverage

The comparative audit on 21 December 2026 covered instructions, references, direction catalogs, selection algorithms, static and browser checks, capture, asset generation, installation and test fixtures. The source snapshot was `04977e15f3dfd6ee4b74c887dac3eb52665d6c92`. The review examined 69 text files and scripts, including the theme index, sample themes and 21 page structures. Remaining images and every theme variant were not assessed byte by byte. External scripts were not executed.

The map below records applicability. PARTIAL means TESSERA has a related capability with the stated gaps. PLANNED identifies a development task with acceptance criteria. OPTIONAL requires a separate risk and cost decision. A task establishes a plan, while code and tests establish implementation.

| Capability | State and existing foundation | Next action and acceptance |
|---|---|---|
| Preflight | PARTIAL, Design Direction and Project Audit | DD07: record tokens, fonts, stack, motion, permitted files and conflicting constraints with sources. Recheck snapshot freshness on repeated runs. |
| Brief | PARTIAL, research reference | DD07: collect audience, task, material and tone once. Mark inferred preferences as assumptions. Facts and rights need sources. |
| Scope selection | PLANNED | DD07: distinguish a page, app screen, component, audit and polish. Verify that first-screen marketing rules do not apply to tables and forms. |
| Direction and identity | PARTIAL, design contract | DD08: preserve approved tokens and constraints, document permitted changes and alternatives, stop conflicting changes. |
| Visual directions | PLANNED | DD08: create a small set of independently authored profiles with palette, type, surfaces, motion and scope. Check compatibility and rights. Expand after the pilot. |
| Selection and variety | PLANNED | DD08: rank profiles deterministically against the brief and stack, considering recent decisions in a local log. Return reasons and allow manual choice. Locked systems take precedence. |
| Composition and structure | PARTIAL, scenario research | DD08: describe independent structures by page purpose, navigation, final action and actual material. Check that distinct tasks avoid the same default template. |
| Genre and working screens | PLANNED | DD07: distinguish public pages from working interfaces. Check density, tables, filters, URL state and confirmation of destructive actions. |
| First viewport | PARTIAL, visual review | DD09: evaluate hierarchy, primary action, visibility at target sizes and content. Apply text budgets contextually. |
| Contrast, colour and type | PARTIAL, design_contract.py | DD09: extend checks to an agreed CSS subset and selected states. Review both themes, fonts, wrapping, zoom and manual exceptions. |
| Accessibility | PARTIAL, manual acceptance | DD09: check keyboard operation, visible focus, labels, target size, errors and reduced motion. Limit automated results to observed properties. |
| Component states | PARTIAL, local UI catalog | DD09: cover applicable default, hover, focus, active, disabled, loading, error and success states. Add an interactive preview and negative tests. |
| Forms and feedback | PARTIAL | DD09: associate messages with fields and actual request outcomes. Test re-entry, cancellation, pending, failure and missing handlers. |
| Styles and export | PARTIAL, token contract | DD08: prepare a verified export for the target stack while preserving existing names. Check collisions, dependencies and unintended overwrites. |
| Responsiveness | PARTIAL, viewport capture | DD09: check narrow and wide windows, long text, zoom and overflow. Account for tables and embedded regions. |
| Motion | PARTIAL, motion_contract.py | DD09: check transition properties, reduced motion and content visibility without scripts. Evaluate scroll effects and textures against purpose and budget. |
| Charts and figures | PARTIAL, FIGURES | DD10: check chart form against data, labels, units, source, accessible representation and interaction. Avoid invented metrics. |
| Real material | PARTIAL, Asset Pack and capture | DD10: prefer authorized captures of the working product, recording rights, state and provenance. Label mockups as examples. Plan replacement and privacy review. |
| Static checks | PLANNED | DD09: analyze a bounded CSS/HTML/TSX subset locally and list supported syntax. Separate mandatory defects, contextual warnings and craft questions. Add positive and negative fixtures. |
| Browser checks | PARTIAL, ui_capture.py and visual_review.py | DD10: extend authorized local capture, verify actual readiness and states, record blocked requests. Inspect screenshots and flows separately. |
| Justified exceptions | PLANNED | DD09: record rule, scope, evidence, reason and review date. Mandatory defects cannot be waived. Test fabricated and repeated records. |
| Polish and audit | PARTIAL, VISUAL_REVIEW | DD10: audit reports findings without writes. Polish preserves structure and behavior. Deep redesign requires a separate scope and authorization. Test all three modes. |
| Independent review | PARTIAL, visual_review.py | DD11: review the first viewport and final flow in fresh context, document findings and verify fixes. Label self-review when independence is unavailable. |
| Decision history | PLANNED | DD11: retain direction, rejected alternatives, versions, evidence and outcomes. Bound local log size and exclude secrets and automatic uploads. |
| Visual draft | OPTIONAL | DD12: assess composition review using an authorized draft. External generation needs separate permission for transfer, cost and retention. |
| Brand context | PARTIAL, research and contract | DD08: accept an approved local package with dates and sources. Request confirmation for conflicts or stale data. Network collection is off by default. |
| Reusable components | PARTIAL, UI catalog | DD09: preview applicable states and integration examples, checking stack and rights. Never execute generated code automatically. |
| Speed modes | PLANNED | DD11: bound captures and review rounds by risk. Record skipped checks. Mandatory requirements remain mandatory. |
| Installation and extensions | PARTIAL, standard skill distribution | DD12: verify installed skill compatibility and manual connection. Assess automatic hooks separately with explicit permission, rollback and conflict checks. |
| Reference integrity | PLANNED | DD11: check links, versions and correspondence between rules and tests. Review stale examples and source availability separately. |
| Licensing and provenance | PARTIAL, Asset Pack and catalog | DD12: review rights for each source and asset. Author new profiles and examples independently. Review external photos, fonts and generation before use. |
| User value | PLANNED, DD03 | DD11: compare identical tasks on a holdout set by task completion, defects, time, cost and blinded review. Insufficient evidence leaves the result inconclusive. |

### DD07–DD12

1. **DD07 — context and scope.** Describe inputs and mode selection in the existing procedure. Accept new pages, existing screens, components, read-only audits and conflicting constraints.
2. **DD08 — direction and composition.** After DD07, build a small set of original profiles and deterministic selection. Test repeatability, locked systems, manual selection, missing history and incompatible stacks. Verify export separately.
3. **DD09 — bounded static checks.** Define supported syntax and rules. Start with tokens, transitions, focus and reduced motion. Report contextual preferences as warnings. Test false positives, exceptions and unsupported syntax.
4. **DD10 — real states.** Bind captures to an independent state list, protect data and retain network restrictions. Test failure, incomplete loading and preservation of behavior. Accept authorized manual material for native screens.
5. **DD11 — review and history.** Evaluate a bounded independent review cycle, decision log and DD03 pilot. Record unresolved findings and costs. Reconsider rules without measurable benefit.
6. **DD12 — evidence-based extensions.** Assess visual drafts, external material and optional hooks for cost, rights, privacy and reversibility. Decline extensions without demonstrated value or authorization.

### Transfer boundaries

Implement decisions independently within the existing architecture. Images, fonts, text and code require individual rights and provenance checks. Rigid aesthetic bans, fixed word budgets and mandatory rotation are context dependent. External paid services, network access and profile changes remain off by default. Coverage is bounded by the snapshot and reviewed texts.

## Next session

1. Read AGENTS.md and apply Repository Workflow. Check Git status, worktrees, refs, versions and CI. Preserve owner changes.
2. Read this roadmap, SKILL.md and VISUAL_REVIEW. Check actual implementation and dependencies. DD02 verifies activation in a new session, and DD03 defines the comparative pilot.
3. Start DD07 with scope and context selection. Verify acceptance before DD08. Independent checks can run in parallel.
4. Update states, SHAs, results and the next action. Run project gates and follow microversion rules. Exclude secrets and personal paths.

To resume, ask “Continue Design Direction from docs/DESIGN_DIRECTION_ROADMAP.md at the first available stage.”
