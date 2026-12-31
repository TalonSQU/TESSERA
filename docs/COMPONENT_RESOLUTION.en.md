# Passing resolved pins to a composition plan

[Русский — оригинал](COMPONENT_RESOLUTION.md) | **English — translation**

`tools/plan_resolved_components.py` reads one JSON document from stdin, up to 256 KiB. Fields are schema_version (1), catalog, resolution, contracts, roots and host_capabilities. The catalog follows CATALOG.json. The resolution is the complete result of `catalog_index.resolve`, including tag objects, commits and skill trees. Contracts, roots and host capabilities follow `plan_component_dependencies.py`.

The helper compares selected skill IDs, versions and refs with the catalog, checks counts and SHA shape, then passes pins to the existing dependency planner. It returns a fingerprint of the supplied resolution and retains tree details. Contracts must cover exactly the observed skills. Inconsistency blocks input. No write, installation or execution authority is granted.

This is offline reconciliation of supplied data. It cannot verify response provenance, Git tag authenticity, current permissions or snapshot atomicity. Use the existing authorized read-only catalog_index route to obtain observations. CI reuses an existing catalog observation without additional network requests. Its one-skill example contract does not establish real composition behavior.
