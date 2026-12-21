# Local UI catalog

[Русский — оригинал](UI_CATALOG.md)

When the `tessera_ui` MCP server is connected, use `ui_search` to search by task and stack, `ui_get` to retrieve source, and `ui_plan` for a preliminary plan. `ui_compose` proposes React TSX from selected components. Check types and actual flows before integration. Inspect the actual path, rights, dependencies and Git state before writing. Pass only observed paths in `existing_paths`. The plan covers only the supplied list.

Start the server from `scripts/ui_mcp.py` to use the installed skill's `assets/ui-workbench` catalog. Supply `--catalog` and `--root` together for a custom catalog. A version 1 JSON catalog contains `components` with `id`, `name`, `description`, `stack`, `tags`, `path`, `sha256`, `license` and `source`. Retrieval verifies the source against SHA-256. Supply a trusted catalog and root. The catalog author declares licensing and provenance. The tool executes no code and writes nothing to the project.

Codex MCP connection requires separate configuration. The TESSERA repository includes an example and pilot in `docs/UI_WORKBENCH.en.md`. When MCP is unavailable, continue with existing design tools. Evaluate the selected component in actual flows and for accessibility.
