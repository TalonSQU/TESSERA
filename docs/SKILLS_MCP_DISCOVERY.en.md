# Checking declared Skills over MCP capabilities

[Русский — оригинал](SKILLS_MCP_DISCOVERY.md) | [English](SKILLS_MCP_DISCOVERY.en.md)

`python -B tools/skills_mcp_discovery.py` reads JSON from stdin. Supply
`protocol_version` (only `2026-07-28` is supported), `client_capabilities`
from request metadata, `discover_result` from the `server/discover` response,
and the proposed `method`. The result must be complete and list the selected version in `supportedVersions`. Supported methods are `skills/list`, `skills/get`,
`resources/read`, and `resources/directory/read`.

The check requires the `io.modelcontextprotocol/skills` extension on both
sides and server `resources` support. Directory reads require an explicit
server `directoryRead: true`. Exit 0 means declarations match. Exit 2 means
the proposal is unverified. This offline check examines supplied data only.
It does not establish actual client or server behavior, connection identity,
permissions, or activation. Use the [manifest check](SKILLS_MCP_MANIFEST.en.md)
to check content.

See the [extension specification](https://skills.extensions.modelcontextprotocol.io/)
and [MCP versioning](https://modelcontextprotocol.io/specification/2026-07-28/basic/versioning).
The host is responsible for discovery and action authorization.

## Compatibility boundaries

As of 2026-12-30, the [Python SDK](https://py.sdk.modelcontextprotocol.io/v2/advanced/skills/)
documents file reads and verification, and the [TypeScript SDK](https://ts.sdk.modelcontextprotocol.io/v2/api/%40modelcontextprotocol/client/ext/skills/skillsClient.html)
documents a client API. Joint execution was not tested.
[OpenAI documentation](https://developers.openai.com/plugins/concepts/skills?site_locale=en)
describes plugin skills alongside MCP tools. It does not establish support for
the remote Skills extension in a particular Codex version. Native client and
server verification remains NOT_VERIFIED.
