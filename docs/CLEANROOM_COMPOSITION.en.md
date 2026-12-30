# Independent development — proposed CR02 contract

[Русский — оригинал](CLEANROOM_COMPOSITION.md) | **English — translation**

Proposal for #156 and #140. Agreement and practical acceptance remain unverified.
The basis is the [source review](RESEARCH_REGISTER.en.md) and
[restriction contract](RELEASE_MANAGER_COMPOSITION.en.md).

## Responsibilities and boundaries

| Responsibility | Reuse | Permitted output |
| --- | --- | --- |
| Research | Deep Research, Capability Discovery | Permitted sources and observations |
| Specification | Repository Workflow | Draft functional criteria and limits |
| Handoff review | Project Audit | Provenance and evidence-gap report |
| Implementation | Separately authorized implementer only | Changes in a designated root after handoff acceptance |

Use versions and refs from CATALOG.json and existing #140 checks to verify them.
Do not add another catalog, manager or persistent runtime. A trusted host supplies
profiles and permissions. Research access does not automatically pass to the
implementer. The handoff contains only functions, constraints, scenarios and
criteria. Record its digest before transfer. Exclude source code, third-party
prompts, confidential material and research logs. Keep source and license records
separately under appropriate access controls.

## Verification and stops

The host must independently verify the authorized root, lack of implementer
access to research material and integrity of the handoff. Stop on unknown rights,
license conflict, digest change or contamination. Preserve evidence and start a
fresh clean context. Different prompts alone do not prove isolation. Strict mode
remains NOT_VERIFIED without technical checks.

This contract is documentary. CR03–CR09 wait for agreement with #140.
Native activation, permission enforcement, licensing of a specific result
and legal review require separate evidence.
