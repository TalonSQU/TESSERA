# TESSERA interactive figures

[Русский](INTERACTIVE_FIGURES_ROADMAP.md)

## Handoff

Snapshot dated 2026-12-20. This direction is experimental. The source is in
tools/interactive-figures and the agent instructions are in skills/design-direction.
The main PR is [#257](https://github.com/TalonSQU/TESSERA/pull/257).
The last code snapshot checked before documentation was
67ca9695916d4907e09017efd0b8ad32395890be. Recheck the current PR HEAD and checks
after documentation changes. The catalog candidate is 0.1.85 and the Design
Direction skill is 0.0.5. Verify the current main branch and tags before integration.

The next goal is a complete green CI run for the exact HEAD, followed by a base
check and PR completion under the repository rules. Until then the direction is
PARTIAL. Do not publish the package or update working skills with experimental
code. Follow AGENTS.md and docs/AGENT_GATES.md for merging and release work.
The owner performs Release publication.

## Users and value

An interface developer needs an editable illustration for an empty state,
documentation or a demonstration. The current alternatives include a static SVG,
a manually assembled scene or a graphics engine. The proposed benefit is less
manual work while retaining control, accessibility and local editing. Market size,
willingness to pay, frequency of use and time savings are unknown. Public interest
in the category supports a pilot and does not establish demand for this product.

The implementation projects rectangular volumes into SVG. It is portable and
requires no GPU or external service. Full 3D rendering supports more complex
scenes with additional dependencies, complexity and maintenance costs. General
animation effects suit transitions. Pointer response here is calculated from
scene geometry. Description-based generation and a broad component set are
deferred until demand is validated. No third-party code or imagery was copied
into the module. The root and module licenses are MIT.

## Working capabilities

- Three original scenes, terrain, stack and signal, with pointer and arrow-key
  control, intensity, playback, CSS color variables and static export.
- Mount returns update and destroy. A shared frame scheduler serves active
  scenes. Hidden tabs, offscreen elements when IntersectionObserver is available,
  and reduced motion suspend movement.
- Custom scenes accept 1–256 volumes with finite values within ±20 and positive
  dimensions. Frame bounds are prepared on scene changes and reused while drawing.
- Import accepts a limited SVG with a viewBox and simple self-closing rectangles.
  Original colors are discarded. Unfilled rectangles, paths, text, groups,
  transforms, links and active markup are rejected. Source markup never enters
  the DOM.
- The standalone preview includes JSON editing, import, export and integration
  examples. A separate React entry and type declarations are available. The
  package is private and distributed from source. The skills catalog ZIP excludes
  the module.
- Design Direction covers composition selection, scene creation, limited import
  and verification. Without the module it provides portable JSON and static SVG.
  Skill selection depends on the Codex session.

## Reproduce

From the repository root in PowerShell

    node --test tools/interactive-figures/test/*.test.mjs
    python -B tools/run_skill_tests.py --skill design-direction
    python -B tools/validate_skills.py
    python -B tools/check_public_paths.py
    python -B tools/check_translations.py
    python -B tools/check_repository_version.py
    python -m http.server 8765 --bind 127.0.0.1 --directory tools/interactive-figures

Open http://127.0.0.1:8765/demo.html. Check all three scenes, arrow keys,
pointer response, playback, both themes, JSON editing and export. Stop the
server with Ctrl+C. For full acceptance run the required checks in AGENTS.md
and CI for the exact SHA. Preserve Git environment policies.

## Evidence and limits

- All 16 Node tests passed on Windows. They cover geometry, framing, import,
  export, scene changes, suspension, reduced motion and listener cleanup.
- Design Direction ran 75 tests with one FIFO test skipped on Windows.
  Skill, path and translation checks passed.
- A fresh isolated skill installation and repeat run passed. No working
  profile was updated. The React client lifecycle passed in an isolated DOM
  with StrictMode remounting.
- The base and custom scenes were viewed in a browser. Mobile devices,
  screen readers and a real React application remain unverified.
- A local CPU benchmark of 256 volumes measured approximately 0.13 ms per frame
  with prepared geometry and 0.75 ms with repeated preparation. It excludes
  DOM work and makes no device frame-rate guarantee.
- The full local suite previously encountered inherited Git configuration
  restrictions. Keep security settings intact when running checks.
- [CI run 50693788385](https://github.com/TalonSQU/TESSERA/actions/runs/50693788385)
  covers the code SHA above. Catalog checks failed with
  REMOTE_INSTALL_TAG_FAILED_PHASE_REPORTED_REF. The nested cause is unknown.
  Windows checks reported HTTP 403 with a primary-limit indicator for one
  request. A separate quota snapshot showed 4558 of 5000 remaining and does
  not establish the state of every request. History checks were still running
  at the snapshot and source checks passed. Full PASS remains unconfirmed.

## PR completion

1. Check the current PR HEAD, base, required jobs and worktree. A PASS for an
   earlier SHA does not cover a new one. Preserve other work.
2. On failure inspect the safe phase codes. When quota exhaustion is confirmed,
   wait until reset, respect retry-after and bound retries. A REF error without
   an HTTP status has an unknown cause.
3. For recurring REF or BLOB failures inspect the existing classifier. Add
   bounded diagnostics using fixed categories and redaction tests if needed.
   Keep raw command output private. Verify the exact pin and annotated tag.
   The full refs/tags form is supported by the pinned CLI version.
4. Repeat applicable checks after resolving the cause. If the base changed,
   preserve both lines of work and coordinate the next microversion in one
   integration slot.
5. Squash only after required checks pass for the exact candidate and base.
   Verify main-branch CI and annotated tags under the project rules. Remove
   the owned branch and worktree only after checking for unique data, dependent
   PRs and uncommitted changes.

## Roadmap

### 1. Accept the foundation

This depends on green CI and an accepted PR. Verify local package installation
in a clean temporary project, type imports, DOM and React lifecycle, export and
rejection of unsafe SVG. Repeat keyboard, reduced-motion, theme and narrow-screen
checks. Record the exact SHA, environment versions, reproducible results and
skips. Fix defects before expanding the catalog.

### 2. Pilot user value

Prepare 12 matched tasks comparing a ready figure, manual SVG and an available
alternative. Include empty states, documentation, demonstrations, import,
editing, motion control and export. Record initial conditions, time to usable
output, success, manual corrections, errors and output size. Measure frame
latency and memory on a mobile device separately. Have multiple users assess
suitability blindly and retain negative results.

Agree thresholds with the pilot owner in advance. A proposed GO requires at
least 10 of 12 successful tasks with no critical accessibility or security
defects and lower median time than the manual approach at comparable quality.
Without participants or measurements the result is INCONCLUSIVE. Saved time
represents capacity. Monetary benefit and payback require verified costs, volume
and realization of the effect.

### 3. Improve from evidence

If import repeatedly blocks tasks, define the smallest safe geometry subset and
write negative tests before implementation. If performance is a problem,
measure DOM work separately from geometry and then reduce update frequency or
detail. Add a scene when a frequently observed use case justifies it. Verify
framing at maximum intensity. Stop expansion if demand is weak and retain the
pilot results.

### 4. Distribution and maintenance

After the pilot, evaluate a separate package and inclusion in the catalog ZIP.
Check licensing, reproducible packaging, size, type and version compatibility,
and upgrades that preserve user scenes. Publication requires an owner decision.
Maintain changelogs, examples and a tested-environment matrix. Test implicit
skill activation in a fresh session with positive and negative tasks. File
discovery alone does not establish activation.

## Sources and decisions

[Accessibility criterion 2.3.3](https://www.w3.org/WAI/WCAG21/Understanding/animation-from-interactions)
supports control over nonessential motion. The [transition study](https://idl.uw.edu/papers/animated-transitions)
concerns data visualization. Transfer to decorative scenes remains a hypothesis.
Category-level research decisions are recorded in the research register.
This roadmap records decisions and verifiable criteria without listing other products.

## Contracts and troubleshooting

| Entry | Behavior and verification |
| --- | --- |
| index.mjs / mount | Accepts a DOM element and figure, intensity, play, label and boxes options. Returns update and destroy. Repeated destruction is safe. |
| index.mjs / toSvg | Returns static SVG with an escaped label and fixed export colors. |
| react.mjs / Figure | Creates a host, mounts SVG and disposes it on unmount. Prop changes reach update. |
| adopt.mjs / adoptRectSvg | Limits input to 65536 characters and 256 rectangles. Requires a positive viewBox and dimensions within it. Never executes source markup. |
| geometry.mjs | Validates volumes and computes projection and bounds. Prepared scenes snapshot input. Pass boxes again to update when changing the scene. |
| demo.html | Local preview and editor. Invalid JSON or SVG retains the last valid scene and displays a message. |

Intensity is bounded to 0–1. Volume coordinates and dimensions are finite
and have absolute values at most 20. Dimensions are positive. Face ordering
is approximate for axis-aligned volumes. Intersecting volumes can have
ambiguous overlap. Arbitrary curves, text, groups, transforms, materials and
complex 3D scenes remain unsupported.

For motion problems check the system reduced-motion preference, tab visibility,
viewport intersection and play. For framing problems preserve JSON, intensity,
pointer coordinates and container size. For resource leaks check destroy,
visibility changes and SVG count after remounting. For import issues retain a
minimal sanitized example and the error code. Avoid inserting untrusted markup
into the DOM.

## Twelve-task pilot

1. Insert a ready figure into an empty state.
2. Connect a figure to a documentation page.
3. Prepare a pointer-controlled demonstration.
4. Set colors for light and dark themes.
5. Enable keyboard control.
6. Verify behavior with reduced motion enabled.
7. Edit scene geometry through JSON.
8. Import a valid rectangle SVG.
9. Reject unsupported SVG while preserving the scene.
10. Export static SVG and check the label.
11. Mount and unmount the component in an application.
12. Check a narrow screen, sustained use and resource cleanup.

For each participant record identical starting conditions, variant order,
start and finish times, outcome, errors and manual corrections. Alternate
variant order to reduce learning effects. Score quality on an agreed scale
and record reasons for failure. Measure transferred code size, median and
upper-percentile frame times on a named device. Keep observations separate
from conclusions. Participants and measurements remain unavailable.

## Next-session handoff

- Start with AGENTS.md, current acceptance rules and PR status. Check git status,
  git worktree list, the current HEAD and origin/main.
- Preserve worktrees belonging to other tasks. Remove branches only after
  verifying integration and the absence of unique data.
- Finish mandatory acceptance for #257 first. For recurring CI failure inspect
  safe diagnostics, choose a fix and repeat checks. Respect the reset time
  for confirmed rate limits.
- After acceptance verify main CI, versions and annotated tags. Record exact
  SHAs and links to successful checks in the current handoff.
- Run the pilot. If users are unavailable record INCONCLUSIVE and retain the
  measurement plan. Establish comparative results before claiming superiority.
- Then choose improvements from observed problems. The roadmap above specifies
  priorities and stopping conditions.

## Version checks on a working branch

The VERSION check compares HEAD with its first parent. After multiple commits
on a branch, a local run can report 0.1.85 → 0.1.85. Required PR CI checks the
synthetic merge commit against the current base. After squash, main checks the
new commit against its predecessor. Keep the assigned version for the branch
and preserve CI environment settings. Verify the actual merge ref and SHA in CI.

### Latest documentation check

[Run 50694989777](https://github.com/TalonSQU/TESSERA/actions/runs/50694989777)
checked bddaebe238623097a4269cb247b8739abf43e972. Catalog checks found a historical
identifier in the copied module license. The license was replaced with the
current template and the targeted identity check passed locally. A new CI run
for the corrected HEAD is required. Superseded run 50693788385 was canceled.
