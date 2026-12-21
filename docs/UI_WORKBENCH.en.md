# UI Workbench

[Русский — оригинал](UI_WORKBENCH.md) | [English](UI_WORKBENCH.en.md)

## CLI and templates

The Design Direction skill's local `scripts/ui_tool.py` provides search, retrieval, planning, templates, composition and diagnostics. MCP uses the same catalog and builder. The catalog contains six sources and two templates. [Commands and limits](../skills/design-direction/references/UI_CATALOG.en.md). Generation returns proposals without writing. Application, handlers and type checks remain with the receiving project.

## Purpose

The local catalog helps an agent find a component in an authorized set, retrieve its SHA-256-verified source, and prepare an integration plan. The implementation is part of `design-direction`. The separately launched MCP server works without network access, keys, or project writes. The owner supplies the catalog. Search returns metadata; source verification happens on retrieval and planning.

## Decision basis

Research on 20–21 December 2026 covered component discovery and retrieval, screen generation, design context and state testing. The comparison considered value, maturity, compatibility, code rights, network costs and maintenance. Demand for TESSERA remains unmeasured.

| Approach | Value | Constraints and decision |
|---|---|---|
| Remote catalog and generation | Fast discovery and broad coverage | Context transfer, service availability, pricing and per-component rights require review. The first stage uses a local catalog. |
| Connected source registry | Ready source and dependency information | Compatibility and licenses require entry-level review. Universal import is deferred until the pilot. |
| Generation from a description | Helps create new screens | Quality and reproducibility depend on the model. The agent handles semantic work. |
| Mockups and state testing | Provide context and observable flows | Require authorized access and a real application. Connect checks when applicable. |
| TESSERA local catalog | Verifiable sources, explicit stack and a read-only plan | Three examples, manual maintenance and lexical search. An advantage over the normal agent workflow remains unproven. |

Visual evaluation studies [1](https://arxiv.org/abs/2611.32321) and [2](https://arxiv.org/abs/2605.26144) support state testing and human review. Their results are not measurements of TESSERA. [WCAG 2.2](https://www.w3.org/WAI/WCAG22/Understanding/) defines accessibility criteria, some requiring manual review. The [MCP specification](https://modelcontextprotocol.io/specification/2025-11-25) and [security guidance](https://modelcontextprotocol.io/specification/2025-11-25/basic/security_best_practices) cover a broader protocol than the profile implemented here.

## Run

Python 3.10+ is required. From the checkout root run

```text
python skills/design-direction/scripts/ui_mcp.py
```

The process uses the bundled skill catalog and receives MCP messages on stdin. Supply `--catalog` and `--root` together for a custom catalog. For global Codex use, install the skill with the standard installer and add a configuration entry with the absolute path to the installed skill. Preserve existing configuration.

```toml
[mcp_servers.tessera_ui]
command = "python"
args = ["/absolute/user/skills/design-direction/scripts/ui_mcp.py"]
```

On Windows use forward slashes or escape backslashes in TOML. An absolute Python executable path can be used. After connecting, check the MCP list and ask the agent to find a search component. Automatic tool selection depends on the client and task wording. Without MCP, the skill continues its usual design workflow.

## Contract

`ui_search` takes `query` and optional `stack` and `limit` (1–50). It ranks exact words and nearby prefixes across names, tags and descriptions, then sorts ties by ID. `ui_get` takes `id` and returns UTF-8 source after SHA-256 verification. `ui_plan` takes `id`, a relative `target` and optional `existing_paths`. It checks conflicts only against the supplied list. It never writes to the target project. Before integration the agent must inspect the actual destination, dependencies, license, owner changes and tests.

`ui_compose` takes a screen `name`, relative `target` and an `items` list containing `id`, proposed `path`, scalar `props` and optional string `state`. It returns TSX and source hashes without writing files. Components require `export_name` and the `react` stack; `binding: "string"` allows `value` and `onChange` to share local state. The agent adds complex props, children and action handlers after review. The compiler does not typecheck components or inspect destination files.

```json
{"name":"SearchPage","target":"src/SearchPage.tsx","items":[{"id":"search-filter","path":"src/SearchFilter.tsx","props":{"label":"Search"},"state":""},{"id":"empty-state","path":"src/EmptyState.tsx","props":{"title":"No results","description":"Change your query"}}]}
```

A version 1 catalog contains `schema_version` and a `components` array. Each entry contains `id`, `name`, `description`, `stack`, `tags`, `path`, `sha256`, `license`, `source`. Composition uses optional `export_name` and `binding`. Source paths are relative to `--root`; rights and provenance are claims made by the catalog author. A matching hash establishes byte equality with the catalog, without establishing authorship or rights. Supply a trusted catalog and root. Limits and resolved-path checks reduce accidental reads outside the root; concurrent malicious filesystem changes remain a risk.

The React/TypeScript examples were written for TESSERA and are MIT licensed. The consuming project needs React. Styles use `--ui-*` variables with fallbacks. Adapt text and actions to the project. An owner may supply a different catalog after checking rights and hashes.

## Evidence and handoff

State as of 21 December 2026. Catalog search, retrieval, planning and TSX proposals are implemented. Three MIT-licensed sources are bundled. Twelve positive and three negative queries produced 12 top-three hits and zero false results. These queries were used for tuning, so the result demonstrates behavior on known examples.

The full local suite on the candidate based on main 531e8eb passed 1635 tests with 10 skipped. Skill, public-path, translation and version checks passed. Tests covered installation into a separate directory, launch from that installation, discovery of four tools in isolated Codex, MCP client calls, type checking and browser flows at widths 320, 390 and 1280. Automatic model selection and complete accessibility testing remain unverified.

The previous SHA deaab468bb9f80445a8c31fd57eb15a389cefcea passed full CI 50690919209. Run 50693818187 for merged candidate e21fafe25bc8bdf776beea2db067c3206b295dc1 reported a historical CLI installation failure. Documentation changes require a new SHA and a new mandatory CI run. A previous PASS does not apply to a new SHA. Before merging, check main, HEAD, versions, results and mergeability.

### Continuation order

1. **M0 — accept the foundation.** Check PR #254 and current main. If the base changed, merge without force-pushing and reconcile VERSION and both CHANGELOG files. Repeat structural, translation, public-path, version, skill and full-suite checks plus CI. If historical installation fails, inspect the diagnostic code, quota and pinned tag availability. Release and installation into a working profile require the project's separate procedure.
2. **M1 — visual review.** PR #258 contains a separate candidate for capture and screenshot verification. After accepting the foundation, carry over its unique changes, preserve the MCP catalog and instructions, and reconcile skill and catalog versions. Test real captures, light and dark themes, keyboard flows, sizes, states, integrity and negative cases. Browser fixtures establish only their own scenarios. Full CI and native acceptance remain separate.
3. **M2 — independent pilot.** Before running, fix 12 representative tasks and separate tuning from holdout cases. Compare the normal agent workflow with the catalog workflow using the same inputs and model version. Measure time to acceptance, manual fixes, path conflicts, flow and accessibility defects, cost and blinded design ratings. Record each run and omission. Set GO/NO-GO criteria before the pilot. Insufficient data means INCONCLUSIVE.
4. **M3 — expand on evidence.** With a measured benefit, add components for recurring tasks with verifiable rights, hashes, types and tests. Without benefit, reduce the catalog and retain useful checks. Assess semantic search, external sources and automatic writing separately for cost and risk. The current contract grants no automatic writes.
5. **M4 — operation.** Verify installation and updates in an authorized isolated profile, then obtain separate authorization for a working profile. Check discovery in a new session, rollback and preservation of user changes and configuration. A file or running server alone does not establish automatic activation.

### Boundaries and recovery

- Search uses metadata and can return irrelevant results. Hashes are checked on source reads. A matching hash does not establish rights or authorship.
- Plans check conflicts only against existing_paths. Before writing, the agent separately checks actual paths, dependencies, Git state and owner permission. The generator executes no code and writes no files.
- The catalog and root must be trusted. Path and size checks reduce accidental escapes. Concurrent file substitution and untrusted executable code require separate protection.
- To disable the server, back up configuration, remove only its own MCP entry and restart the client. Update the installed skill using the standard procedure while preserving local changes. Stop on conflicts and compare snapshots.
- Installation integration in #255 remains separate. Preserve its unique instructions and tests after checking current main. Do not close umbrella tasks before all criteria are met.

### Checks for the next session

Check current PRs, main, versions, CI, tags and local worktree state. Use current SHAs and reevaluate old results. Inspect unfinished #254, #258 and #255 and their dependencies. Remove only accepted, unused branches with no unique data. Preserve modified worktrees. Choose the next unfinished stage in the order above.

### Implementation and verification map

| Area | Location | Acceptance |
|---|---|---|
| Protocol | `skills/design-direction/scripts/ui_mcp.py` | Initialization, listing and four tool calls work. Unknown methods and invalid arguments are rejected. |
| Catalog | `skills/design-direction/scripts/ui_catalog.py`, `assets/ui-workbench/catalog.json` | Search is deterministic and respects the stack. Reads check path, size and SHA-256. |
| Composition | `skills/design-direction/scripts/ui_compose.py` | Returns TSX and source inventory. Conflicts and unsupported properties are handled explicitly. Destination files remain unchanged. |
| Distribution | `tools/install_codex.py`, `tools/build_catalog_package.py`, `tools/catalog_package_policy.py` | Installed skill and archive contain identical runtime files. The bundled catalog works without a checkout. |
| Acceptance | `tests/test_ui_catalog.py`, `tests/test_ui_compose.py`, `tests/test_ui_mcp.py`, `tests/test_ui_example.py` | Positive and negative cases pass on the exact candidate. Full CI is checked separately. |

### Pre-integration checks

1. Record HEAD, base, version and working-tree state. Verify the tests use the intended checkout and preserve owner changes.
2. Run `python tools/validate_skills.py`, `python tools/check_public_paths.py`, `python tools/check_translations.py` and `python tools/check_repository_version.py`.
3. Run `python -m unittest discover -s tests -v`. Record test and skip counts, environment and SHA. If Git environment variables contaminate the process, investigate and repeat locally in a clean process without changing global configuration.
4. Install into an authorized separate directory, launch MCP from the installed skill and call `ui_search`, `ui_get`, `ui_plan` and `ui_compose`. Check rejection of modified source, paths outside the root and conflicting paths.
5. Typecheck the generated TSX and test actual application flows. Review keyboard, focus, contrast, scaling, error and loading states separately. Structural automation leaves some visual and native acceptance open.
6. Check CI for the exact HEAD and current base. Investigate historical network-check failures using logs without exposing secrets. If the cause remains unknown, record BLOCKED and retry after resolving the dependency. Keep mandatory checks enabled.

### Pilot data

For each task record the input flow, stack, constraints, starting snapshot, model and tool versions, comparison mode, start and acceptance times, corrections, defects and reviewer comments. Record launch failures, omissions and cost when measurable. Compare identical tasks under identical conditions. Blind the reviewer to the method where possible. Set the acceptance threshold and allowed regressions in advance. Leave the advantage unverified until independent evidence is available.
