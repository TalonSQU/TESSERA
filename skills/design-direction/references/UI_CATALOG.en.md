# Local UI catalog

[Русский — оригинал](UI_CATALOG.md)

## Local CLI and templates

From the skill root run `python -B scripts/ui_tool.py doctor` to verify hashes and build every template. `templates`, `search`, `get`, `plan`, `build` and `compose` return JSON. For example

```text
python -B scripts/ui_tool.py templates
python -B scripts/ui_tool.py search "search" --stack react
python -B scripts/ui_tool.py build search-results --name SearchPage --target src/SearchPage.tsx
python -B scripts/ui_tool.py build metrics-overview --name MetricsPage --target src/MetricsPage.tsx
```

`build` returns screen TSX and verified sources with proposed paths. It writes no files. Templates demonstrate composition, with business logic left to the receiving project. Check path conflicts, types and real scenarios before applying.

`compose --spec <file>` accepts JSON with `name`, `target`, `items` under the `ui_compose` contract. `tokens --contract <file> --expect <scope>` emits CSS from the existing color contract; scope verification requires a separate expected snapshot. CLI errors exit with code 2. For a custom catalog pass `--catalog <file> --root <dir>` before the command. The catalog may contain an optional `templates` array with `id`, `name`, `description`, `items`.

MCP also exposes `ui_templates` and `ui_build` with the same result. The bundled catalog contains six components and two templates.

When the `tessera_ui` MCP server is connected, use `ui_search` to search by task and stack, `ui_get` to retrieve source, and `ui_plan` for a preliminary plan. `ui_compose` proposes React TSX from selected components. Check types and actual flows before integration. Inspect the actual path, rights, dependencies and Git state before writing. Pass only observed paths in `existing_paths`. The plan covers only the supplied list.

Start the server from `scripts/ui_mcp.py` to use the installed skill's `assets/ui-workbench` catalog. Supply `--catalog` and `--root` together for a custom catalog. A version 1 JSON catalog contains `components` with `id`, `name`, `description`, `stack`, `tags`, `path`, `sha256`, `license` and `source`. Retrieval verifies the source against SHA-256. Supply a trusted catalog and root. The catalog author declares licensing and provenance. The tool executes no code and writes nothing to the project.

Codex MCP connection requires separate configuration. The TESSERA repository includes an example and pilot in `docs/UI_WORKBENCH.en.md`. When MCP is unavailable, continue with existing design tools. Evaluate the selected component in actual flows and for accessibility.

## Component compatibility

`Catalog.search_compatible(query, stack="react", required=["focus"])` returns matches with scores, matched_terms, compatible and reasons. Incompatible components remain visible with explanations. Declare capabilities in the optional features array of each catalog entry. An absent array declares no capabilities. Ordinary search retains its stack filter.
