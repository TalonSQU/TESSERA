# Project Bootstrap

[Русский — оригинал](../SKILL.md) | **English — translation**

## Purpose

Create a minimal application or product foundation from requirements, with a safe file plan and a verifiable MVP. Extend an existing project only within authorized scope.

1. Recover supplied requirements, decisions, design and research; do not ask for known information again. Identify NEW or EXTENSION, target runtime, user, useful result, write scope and independent acceptance criteria. Unknown critical input or authority → BLOCKED; label draft assumptions. For an existing project without an approved extension use Project Audit / Repository Workflow; do not reinitialize Git.
2. For material choices compare suitable existing solutions and stacks against requirements, support, resources, security, licenses and cost. Reuse Deep Research, the existing register, Naming Studio and Design Direction if available; do not assume unfinished components are available. Do not impose a language or template. Preserve the rationale and rejected alternatives.
3. Define minimal architecture: input → processing → result, data contract, trust boundaries, errors and recovery, tests. Prepare a short dependency queue, minimal documentation and real run criteria. If microversioning applies, the initial version is 0.0.0. For VITRA prepare a declared PLANNED model and update it when observed traces exist; do not simulate runtime.
4. Establish exact scope and baseline. LOCAL: trusted empty directory for NEW, tree snapshot and clean affected scope for EXTENSION; no overwrite, links, root escape or arbitrary hooks. GITHUB: exact repo/ref/tree, branch state and authorized writes; do not create a remote or repository without authority; use the normal PR flow. HYBRID: synchronize safely first. PROVIDED: plan and artifact without promising external writes. Reuse ScopeAnchor and Repository Workflow when available. Optional [create-plan](CREATE_PLAN.en.md) compares relative paths with an explicitly supplied snapshot; it neither proves completeness nor performs writes.
5. Immediately before creation recheck current boundaries, parent paths, collisions, authorized operations and other people's changes. Create only necessary new files using normal no-overwrite tools, without third-party hooks or unexpected installation. Stop writes if boundaries cannot be guaranteed. Preserve evidence on failure; do not delete unknown data to roll back.
6. Implement one real vertical scenario and a negative case, then the minimal interface. Do not represent scaffolding, mockups, stubs, compilation or a substituted product in a test as an MVP. Check actual input and independent expected output, exact revision, build/run, state and failures. GUI, integrations and native checks are separate; unavailable evidence → NOT_VERIFIED. Do not claim production readiness.
7. Hand off the accepted result: source scope and decisions, exact source/version, runnable entrypoint, check commands and results, limitations and the next task with its criterion. Reuse Evidence Core, FlowParity, Microversion Release and Repository Workflow as applicable. In TESSERA dogfood the skill on the next authorized new component and preserve independent evidence; synthetic CI scenarios do not prove agent use.

Use the [handoff check](HANDOFF.en.md) to compare supplied run and test output bytes.

Explicit invocation: $project-bootstrap. Standalone manual instructions; not a template generator, executor or source of authority. Actual use and automatic activation require separate acceptance.
