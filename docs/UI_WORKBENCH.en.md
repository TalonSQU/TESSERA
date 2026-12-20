# UI Workbench

[Русский — оригинал](UI_WORKBENCH.md) | [English](UI_WORKBENCH.en.md)

## Purpose

The local catalog helps an agent find a component in an authorized set, retrieve its SHA-256-verified source, and prepare an integration plan. The implementation is part of `design-direction`. The separately launched MCP server works without network access, keys, or project writes. The owner supplies the catalog. Search returns metadata; source verification happens on retrieval and planning.

## Research and selection

Primary sources were checked on 2026-12-20. The comparison covers capabilities and constraints of available solutions. Commercial demand for TESSERA remains unmeasured.

| Solution | Value and maturity | Constraints, cost and decision |
|---|---|---|
| [21st MCP](https://github.com/21st-dev/magic-mcp) | Search, component retrieval, generation and context through a hosted service | Proxy code is ISC; catalog rights need separate review. Account and paid features depend on the [plan](https://mcp.21st.dev/pricing). Adopt the short agent workflow idea. |
| [shadcn registry](https://ui.shadcn.com/docs/registry/getting-started) and [MCP](https://ui.shadcn.com/docs/mcp) | Mature delivery of React components, file and dependency schemas | A good fit for compatible stacks. Review each registry's rights and commands. Rebuilding the whole registry adds little value. |
| [v0](https://v0.app/solutions/ai-ui-design-generator) | UI generation from descriptions and images | Review cloud data transfer and costs. Leave generation to the user's agent. |
| [Figma MCP](https://developers.figma.com/docs/figma-mcp-server/) and [Storybook](https://storybook.js.org/docs/writing-tests/interaction-testing/) | Design context and component-state testing | Useful when designs and a test environment exist. Connect separately with authorized access. |
| TESSERA | Local sources, explicit stack, hash verification and a read-only plan | Small example and manual catalog maintenance. Search is lexical. An advantage over the existing agent or shadcn remains unverified. |

The [Stack Overflow survey](https://survey.stackoverflow.co/2025/ai) reports 46% distrusting AI accuracy and 33% trusting it among respondents to the question. This is a signal about trust in AI, without measuring demand for a UI tool. [FigmaEval](https://arxiv.org/abs/2611.32321) studies 84 tasks and expert design evaluation. [VISTA](https://arxiv.org/abs/2605.26144) examines end-to-end evaluation of visual specifications. These studies motivate state testing and human evaluation. TESSERA has not been evaluated on them. [WCAG 2.2](https://www.w3.org/WAI/WCAG22/Understanding/) defines accessibility criteria; automated checks cover only part of them.

## Run

Python 3.10+ is required. From the checkout root run

```text
python skills/design-direction/scripts/ui_mcp.py --catalog docs/examples/ui-workbench/catalog.json --root docs/examples/ui-workbench
```

The process receives MCP messages on stdin and responds on stdout. For Codex, add a separate configuration entry with absolute paths to your checkout and interpreter. Preserve existing configuration.

```toml
[mcp_servers.tessera_ui]
command = "python"
args = ["/absolute/checkout/skills/design-direction/scripts/ui_mcp.py", "--catalog", "/absolute/checkout/docs/examples/ui-workbench/catalog.json", "--root", "/absolute/checkout/docs/examples/ui-workbench"]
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

## Acceptance and next decisions

Unit and end-to-end tests cover protocol, path boundaries, hashes, conflicts and generation. Local checks covered connection, listing and calls with the official MCP TypeScript client 2.6.0 and types for the examples. An isolated Codex app-server 0.179 discovered all four tools without calling a model. Automatic skill selection in the working profile and full accessibility testing remain unverified. For the pilot, compare the existing agent, shadcn and TESSERA on 12 identical tasks. Record model version, time to acceptance, cost, flow and accessibility defects, manual fixes and blinded design ratings. If no advantage appears, reduce the catalog and retain useful checks. Consider semantic search and external registries after the pilot and cost assessment.

The transport implements a limited MCP profile with 2025 initialization versions. The [specification](https://modelcontextprotocol.io/specification/2025-11-25) and [security guidance](https://modelcontextprotocol.io/specification/2025-11-25/basic/security_best_practices) describe broader requirements. [Codex setup](https://developers.openai.com/codex/mcp/) requires a separate connection.
