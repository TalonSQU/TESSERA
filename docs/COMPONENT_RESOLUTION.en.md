# Passing resolved pins to a composition plan

[Русский — оригинал](COMPONENT_RESOLUTION.md) | **English — translation**

`tools/plan_resolved_components.py` reads one JSON document from stdin, up to 256 KiB. Fields are schema_version (1), catalog, resolution, contracts, roots and host_capabilities. The catalog follows CATALOG.json. The resolution is the complete result of `catalog_index.resolve`, including tag objects, commits and skill trees. Contracts, roots and host capabilities follow `plan_component_dependencies.py`.

The helper compares selected skill IDs, versions and refs with the catalog, checks counts and SHA shape, then passes pins to the existing dependency planner. It returns a fingerprint of the supplied resolution and retains tree details. Contracts must cover exactly the observed skills. Inconsistency blocks input. No write, installation or execution authority is granted.

This is offline reconciliation of supplied data. It cannot verify response provenance, Git tag authenticity, current permissions or snapshot atomicity. Use the existing authorized read-only catalog_index route to obtain observations. CI reuses an existing catalog observation without additional network requests. Its one-skill example contract does not establish real composition behavior.

## Profile restrictions

`python -B tools/plan_profiled_components.py < input.json` combines the existing profile and component planners. Supply schema_version 1, a `profile` object for plan_profile_composition and a `components` object for plan_resolved_components without its host_capabilities field. The composed profile ceiling is the only supplied capability ceiling. Component requirements still apply. Unknown or denied capabilities block the plan.

The caller supplies host capabilities and profile declarations. Neither is authenticated, and the result grants no execution authority. The catalog pilot uses real resolved pins with synthetic host and profile declarations. It cannot establish actual host capabilities.

## Comparing change plans

`python -B tools/plan_component_change.py < input.json` accepts schema_version 1 and two inputs, `before` and `after`, for plan_resolved_components. Both plans undergo full contract validation. The repository must match. The result identifies added, removed and changed selected components, including changes to pins, trees, dependencies and required capabilities. review_order includes transitive consumers in dependency order, while retirement_order lists removed components in reverse order.

The result supports change review. It does not verify input provenance, execute migration or authorize writes.
For profile-aware comparisons, supply `plan_profiled_components.py` inputs in
both `before` and `after`. Both profiles and component plans are validated before
comparison. The result also reports `capabilities_added`, `capabilities_removed`
and `profile_review_required`. Profile changes require review even when components
are unchanged. An injected ceiling inside `components` is rejected. Host
capabilities remain caller-supplied.
