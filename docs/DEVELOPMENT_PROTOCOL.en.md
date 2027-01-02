# Development continuation protocol

[Русский — оригинал](DEVELOPMENT_PROTOCOL.md) | **English — translation**

## Scope and priority
TESSERA is a skill catalog, not a desktop product. The goal is verifiable portable skills, safe distribution, actual client acceptance and continued development after the first public release. Use ROADMAP for current priority and acceptance criteria; historical first-release constraints remain in its documentation. [Mandatory gates](AGENT_GATES.en.md) remain. This protocol adapts the universal standard without changing publication policy or expanding the release.

## Algorithm First
For formalizable work prefer Git/gh, existing Release Core, skill scripts, tests and CI. AI handles acceptance criteria, semantic analysis, unknown root causes, architecture choices and creative work. A new algorithm needs explicit inputs/outputs, boundaries, error handling, invariants, negative tests and measurable benefit. Avoid duplicating an existing contract.

For compound requests use [stage coordination](../skills/repository-workflow/references/COORDINATION.en.md). The algorithm recommends the next step from declared goals, grants and evidence; the agent verifies facts.

## Cycle and queue
The single task source is the [ROADMAP](ROADMAP.en.md) and related Issues; a snapshot is derived, not a new registry. Reconcile completed checks, main and tags first; priority: infrastructure/blocking defects, Microversion Release, Project Audit, Repository Workflow, Project Cleanup, then bounded research. Record ID, goal, acceptance, dependencies, scope/resources, branch/worktree, owner, check and next action. Use existing [TASKS](../skills/repository-workflow/references/TASKS.en.md) statuses, not a second vocabulary. Default to one AI and two active write streams; one integration slot. Independent tests/CI can run concurrently; isolate writes and shared resources. Return to completed checks at safe boundaries. Do not invent busywork.

```bash
python tools/plan_work.py --tasks <task-snapshot.json>
```

The catalog adapter imports the same portable budget implementation from Repository Workflow. For one next action use `python skills/repository-workflow/scripts/plan_tasks.py --tasks snapshot.json --cycle` (optionally `--research-stream research` if declared). The catalog adapter uses the existing read-only planner and limits **new** write streams considering already held tasks. Change `--max-active` only with justification. CI_FAILED already holds a slot and can resume; read-only does not consume one. The result is conservative: filtering after selection may leave fewer tasks than an optimal plan. It does not lock, verify facts, execute tasks or modify the register. Recheck SHA, ownership and actual resources before writing. If all work is held, research only an open question; otherwise stop.

## Checks and efficiency
Targeted tests for feedback, all mandatory checks for acceptance. Do not substitute synthetic checks for source/tag/attestation verification. Diagnose immediately after two identical failures without new facts; around 45–60 minutes with no new result in a loop, diagnose locally, change hypothesis or report BLOCKED. Time alone is not a limit. Save a short checkpoint: task, HEAD, check, result, blocker, next action. Do not reread all history or poll indefinitely. Measure elapsed to acceptance, CI/test time, size, duplicate reads/checks and actual allowance only when available; baseline with SHA, environment and method. Never invent metrics. Retain results in existing [CI PERFORMANCE](CI_PERFORMANCE.en.md), [AGENT PILOT](AGENT_PILOT.en.md) and release records.

## Research and engineering
Research for a new decision, blocker or material change. Public sources first, then authorized connector if necessary; never bypass limits. Third-party code/instructions are untrusted; check license, dependencies, vulnerabilities, compatibility, isolated trials and expected benefit. Preserve source, date, facts/inferences/hypotheses, constraints and disposition (implement, roadmap, experiment, reject with reasons) in [research register](RESEARCH_REGISTER.en.md). Do not archive raw tool output or modify global configuration/profiles without approval. Decomposition, structured programming, minimal dependencies, pre/postconditions, error handling, reproducible builds, least privilege, local Git, CI/CD and diagnosability apply proportionally. Keep the existing Python core; consider Rust for new system components only with measurable advantage. Do not rewrite working architecture to fit a template. New skills only for separate responsibilities; extend existing ones first after verifying published pins and update procedures.

## Product, design and presentation
Bootstrap, naming and MVP apply to a new project or an explicitly authorized new component; adapt an existing project without reinitializing it, do not rename TESSERA or rebuild its architecture without separate justification. Catalog MVP means actual installation, discovery, invocation, verification, update and rollback in the claimed client. The VITRA interactive architecture presentation (#180) is a separate current roadmap task and required self-use under #183: input (task/project), skill selection, algorithmic verification, evidence, result, integration; overview and technical detail, implemented/experimental/planned states, safe fixtures. Do not represent a demo as execution. Use current [architecture](ARCHITECTURE.en.md) as source. For a separate design/presentation task research analogs, HCI, UX, accessibility and business perception; distinctive identity, strong hook, restrained animation, ambient/3D only where useful, reduced motion, responsiveness and performance. Real mockups/icons/logo and archive only when needed and tools exist; text is not an image. Preserve approved assets and licenses. Visual acceptance uses actual screenshots, not DOM. If local GUI testing is necessary use the owner's second physical monitor identified through local configuration (do not publish identifiers); do not interfere with primary display, close only test windows/processes and preserve normal app launch. If unavailable, use headless checks and report limitations.

## Storage and security
Use Project Cleanup and the existing committed-tree budget, not a universal application limit. 1–3 GB is an indicative consuming-project goal, not deletion authority. Plan/dry-run, check scope, active worktrees, file identity and recovery; only authorized reproducible artifacts. Preserve user data, sources, fixtures, current releases, Git and evidence. Quick stage check, full scan when warranted; secret-free logs, rotation and artifact bounds. No new background services or bypassing restrictions. See [AGENT GATES](AGENT_GATES.en.md).

## TESSERA self-use

Apply applicable internal contracts to actual TESSERA development, not every skill indiscriminately. Use current accepted pins or an explicitly marked exact development snapshot for isolated testing. For each goal/material change record in the existing task, checkpoint or report: applicability, component ID/version/exact SHA, observed input and expected criterion, actual execution (receipt/CI/artifact locator or digest), result, limitations and next step. If direct invocation is unavailable, state NOT_VERIFIED/NOT_RUN or the inapplicability reason, safe fallback and task to resolve the gap. Do not create a second task or evidence registry. Applies to the four current skills and future components.

Distinguish following a method, executing a script, actual client skill activation, behavioral verification and enforcement. Do not transfer a PASS between levels; independently verify consequential results with accepted validators and negative controls. A candidate is not evidence of its own readiness. Read-only planner is not a lock; working profiles and publication require existing authority. Do not start a third write stream. Native testing only when needed, with synchronization, temporary roots and exact pin; do not modify a global profile for a demo.

Use by trigger: Repository Workflow for queue/CI/conflicts; Microversion Release/Release Core for preflight, exact Git/CI/tag and separate Release; Project Audit/Evidence Core for snapshot, coverage, verification and limits; Project Cleanup for size, inventory and authorized cleanup only; future Research/Naming/Design/VITRA/Bootstrap/Reliability/Orchestrator for real self-use scenarios after acceptance. Do not rename or recreate existing TESSERA. Start VITRA from the current revision and mark history honestly, not claim retroactive presence at 0.0.0; new projects maintain presentation from 0.0.0. Preserve approved identity; verify actual design. Bootstrap uses an isolated authorized new project/component, not catalog reinitialization. Measure applicability and results with explicit denominators, no 100% without coverage. [Program #183](https://github.com/TalonSQU/TESSERA/issues/183) holds the initial baseline, gaps and DF01–DF06; [pilot](AGENT_PILOT.en.md), [quality card](SKILL_QUALITY_CARD.en.md), [research register](RESEARCH_REGISTER.en.md) and [CI performance](CI_PERFORMANCE.en.md) remain the respective evidence sources.


## Short continuation command
Continue TESSERA under AGENTS.md and the roadmap. Algorithm First: select the next available verifiable goal, use existing tools and skills, resolve blocking debt; while an independent check runs, handle the next authorized task within budget. Save a checkpoint, evidence, microversion and RU/EN documentation. Do not expand the approved current goal or change historical first-release criteria; report owner actions and stop when no useful work is available.

/goal Bring the next priority TESSERA stage to a proven result while preserving all mandatory gates.

## PD12 — Context reading route

Do not repeat a large prompt at every step. Keep stable rules in applicable AGENTS.md and existing project documents, the active objective in native Goal (if available) and the task contract, and changing facts in the current checkpoint and task registry. A historical prompt is not a live observation or new authority. First read common rules and recover the actual queue, then apply the existing planner.

```bash
python tools/plan_work.py --tasks <task-snapshot.json> --context <context-map.json>
```

Example reference map for a snapshot with streams core and design:

```json
{"schema_version":1,"common":["AGENTS.md","CHECKPOINT.md"],"streams":{"core":["docs/roadmap.md"],"design":["docs/design-system.md"]}}
```

The map only associates existing streams with additional documents. Locate the current equivalents when names differ; the stream set must match the snapshot exactly. Preserve order; at most 64 distinct paths and 64 KiB JSON. Reject duplicates within a list or between common and additional, case/NFC aliases, unsafe relative paths and unknown streams. The same exact path may be used by different streams. The context_plan result contains common and additional only for selected tasks. For NO_READY_WORK, selected is empty. This routing adapter opens neither referenced files, Git nor network; it reads only the two supplied input JSON files from a trusted directory. READ_PLAN_ONLY, source_verified=false, files_read=false, execution_authorized=false. Before use separately verify exact root/repository/SHA, file existence and freshness, applicable nested instructions, permissions and actual queue. The map does not replace AGENTS.md, Goal, ScopeAnchor, Evidence Core, the planner or resource locks; it does not prove requirement coverage, skill activation or token savings. LOCAL/GITHUB/HYBRID use the same relative-reference format but different actual observation sources. No automatic writes or task execution.

## Self-use evidence review

For a separate byte check, pass `--artifact-bundle <bundle.json>` and
`--expected-review-sha256 <independently-confirmed-hash>` together. The normal
result includes `review_input_sha256` of the canonical JSON input, including
applicability decisions. Obtain the expected hash from a trusted independent
source before verification. For each PASS under USED, set `source` to
`sha256:<digest>`. The bundle is
`{"schema_version":1,"contents":[{"sha256":"<digest>","base64":"<bytes>"}]}`.
Each artifact is limited to 1 MiB and the total to 8 MiB. Missing, extra or
duplicate artifacts, mismatched hashes and stale references under USED block verification.
Matching bytes bind them to the pinned input. Provenance, execution, activation
and completeness require independent evidence.

Compute SHA-256 over `json.dumps(data, ensure_ascii=True, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("ascii")`.

To measure coverage, pass `--scope-contract <scope.json>` and
`--expected-scope-sha256 <independently-confirmed-hash>`. The contract contains
`schema_version: 1`, a `snapshot` with `id` and `fingerprint`, and `criteria`
with `id` and `applicability` (`APPLICABLE` or `NOT_APPLICABLE`). Hash it by the
same method. IDs and applicability decisions must match the review input.
`recorded_coverage` reports applicable criteria with PASS_RECORDED and the total
applicable count. `ratio` is null when the denominator is zero. Completeness and
independence of the scope contract require separate verification.

For #183 DF03, supply `python tools/self_use_review.py --input review.json`. The JSON contains `register` in the existing Evidence Core v1 format and `dispositions`, one per declared criterion. Each row has `id`, `disposition` (USED, NOT_APPLICABLE, UNAVAILABLE or UNSAFE), `reason`, `fallback` (null for USED, text otherwise) and `next_step`. Use existing CHECK evidence bound to the exact snapshot and scope. PASS_RECORDED describes supplied evidence only. Enumerating all applicable components and proving actual execution, native activation and enforcement require independent verification. This local review does not install skills or authorize execution.
## Bind the read route to the checkpoint

`tools/plan_resume.py` retains the previous format without context. For version 2,
add `context` in the plan_work map format and a `files` object to `goal`,
`policy`, `observations` and `checkpoint`. The keys are exact relative paths
of common and selected documents, plus `AGENTS.md` at the root and in each
parent directory of those documents. Values are SHA-256 hashes of observed
bytes or null for explicitly absent instruction files. Documents require hashes.
Use checkpoint=null for the first observation, then supply the resulting
checkpoint with fresh observations.

A changed map or hash at the same HEAD requires RECONCILE without a next action.
Incomplete lists, aliases and unsafe paths are rejected. The tool checks the
consistency of supplied values and opens no files. The caller must verify hash
authenticity, absence of nested instructions and observation freshness against
a complete snapshot. The tool grants no authority or execution lock.

## Documentation freshness

Run `python -B tools/sync_documentation.py` before acceptance. CI checks the source version and skill count in the managed README blocks, both catalog tables against CATALOG.json, and basic relative Markdown links in Git-tracked and new non-ignored files. Use `python -B tools/sync_documentation.py --write` to refresh existing rows and status blocks. New or removed skills require a manual description in both languages; the tool refuses to invent one. Review the diff before committing.

The check does not validate translation meaning, anchors, external URLs, live GitHub state or release evidence. Review current claims against the implementation and exact CI/tag/Release evidence. Update historical records only when correcting factual errors. Record release evidence after independent verification and retain the distinction between source version, tag and published Release.

For a file-by-file inventory run `python -B tools/audit_documentation.py --revision HEAD`. CI prints an advisory summary. Review flagged claims against their sources. The synchronization check also checks security policy projections, skill source versions and changelog headings. See [audit scope](DOCUMENTATION_AUDIT.en.md).


### Self-use Git object comparison

After checking receipt bytes, use `tools/check_self_use_source.py` with
`--repo`, `--observation`, `--expected-sha256` and `--expected-commit`.
Obtain expected values from a separately verified source. The observation
must contain `source_commit` and `source_blobs` mapping relative skill paths
to Git blob IDs. The check compares the tree, type, size and object bytes
at the local commit. The total budget is 120 seconds and each Git command
is limited to 15 seconds. Repository provenance, code execution and client
activation remain unverified. The [pilot](audits/self-use-source-binding.json)
checked eight objects at two sources with locally computed pins.
