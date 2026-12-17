# ADR: Release Manager composition (pilot)

[**Русский — оригинал**](RELEASE_MANAGER_COMPOSITION.md) | [English — translation](RELEASE_MANAGER_COMPOSITION.en.md)

Decision #140: reuse CATALOG.json and four independent skills. No second registry, executor, client adapter or automated publication. The release-manager-readonly profile is an internal TESSERA contract, not an Agent Skills standard. An agent composes components; a profile constrains actions; a workflow orders them. Skill installation is unchanged.

| Step | Skill | Capability |
| --- | --- | --- |
| inventory | project-audit | inspect |
| plan | repository-workflow | plan |
| review | project-cleanup | review |
| report | microversion-release | report |

Review is diagnostic only, never deletion. Report prepares a report, never a tag or release. Every step after the first depends only on its predecessor; fixed ordering is intentional, general graphs are deferred.

`python tools/plan_release_manager.py` reads one JSON document from stdin (up to 256 KiB). Fields: schema_version=1, profile="release-manager-readonly", catalog (exact CATALOG.json), pins (object keyed by the four IDs, each with ref and commit), steps (four objects with id, skill, version, depends_on and capabilities), host_capabilities (list of granted capabilities from the table). First depends_on is empty; subsequent lists contain the previous step ID. capabilities contains exactly the corresponding capability. Versions and refs come from the catalog; commit must be a full nonzero SHA obtained by independent annotated-tag verification. The validator checks shape and consistency, not SHA provenance or host authority.

Exit 0 — PLAN_PREPARED, exit 2 — BLOCKED. Unknown profiles/fields/skills, mismatched pins, missing/duplicate/cyclic steps, unknown or ungranted capabilities block the plan. No commands, file writes, network, installation, permission changes or publication. Output proves neither execution nor authority; actual checks use existing tools and are recorded separately in Evidence Core. The trusted host verifies sources, authority and applicability before execution; publication remains owner-only under #146.

Limits: no native activation, general DAG, version-range resolver, enforcement or second-client acceptance. Next: practical use on an authorized read-only fixture and independent evaluation, without expanding the profile.
