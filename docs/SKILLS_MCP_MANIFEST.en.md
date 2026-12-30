# Skills over MCP resource check

[Русский — оригинал](SKILLS_MCP_MANIFEST.md) | **English — translation**

`python -B tools/skills_mcp_manifest.py --expected-server-id <id> --resource-uri <uri>`
reads one JSON object from stdin. Supply `server_id` from the trusted host
connection, `skill_result` from `skills/get` and `read_result` from
`resources/read`. Pass the expected ID and URI separately. Preserve the server
identity together with the URI.

The check supports static manifests with simple `skill://name/...` URIs.
It checks unique in-skill URIs, size and SHA-256 for the selected text or
base64 resource. Other schemes, dynamic manifests and unsupported paths need
separate review. Limits are 2 MiB input, 1 MiB per resource and 256 entries.
Exit 0 means the supplied data matches. Exit 2 means NOT_VERIFIED.

The tool does not connect to a server or verify connection authenticity,
actual manifest completeness, permissions or activation. On a later read,
compare the resource with the approved manifest and connection identity.
Avoid fetching resources in advance. This is a narrow contract based on the
[Skills specification](https://modelcontextprotocol.io/extensions/skills),
with no claim of full client compatibility.

## Recheck the manifest

The output includes `manifest_sha256` over the connection identity, skill URI,
frontmatter and sorted resource entries. Preserve this fingerprint in a trusted
context after independent review. Pass `--expected-manifest-sha256 <sha256>`
on a later read. A changed declaration returns MANIFEST_CHANGED. A matching
fingerprint does not authenticate the server or authorize activation.
