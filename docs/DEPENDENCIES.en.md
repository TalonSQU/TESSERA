# TESSERA dependencies and constraints

[Русский — оригинал](DEPENDENCIES.md) | **English — translation**

## Approved policy

This document records the owner's decision of 23 November 2026. The Russian document is canonical. These are **allowed tools and constraints**, not proof that tools are installed or tested in the owner's local environment.

## Approved foundation

| Tool | Status | Purpose |
| --- | --- | --- |
| Git | Required for Git operations | Commits, history, annotated tags |
| Python 3 standard library | Core custom tooling | Version calculation, checks, minimal offline installer |
| Official GitHub CLI (`gh skill`) | Pinned version checked in CI for dry-run and local/remote pinned installation | Discovery, installation, SHA/tag pins, updates |
| Agent Skills | Skill publishing standard | Portable SKILL.md and directory layout |
| Official `skills-ref` | Pinned CI reference validator | Standard-format verification |
| NVIDIA SkillEvaluator **Tier 1** | 1.2.0 — isolated T12.01 evaluation | [schema/quality, separate venv, hash-locked wheels](NVIDIA_TIER1.en.md); not a runtime dependency |
| Custom adapters | Codex installer implemented; other clients require separate acceptance | Shared core invocation and enforcement |

The description of Tier 1 as free refers to not requiring paid AI APIs. CI infrastructure may still incur its normal operational limitations and costs. Verify commands, pinned versions, and actual resource use before adoption.

## Explicit exclusions

- **No third-party skill package managers are part of the stack.** Official GitHub CLI is the preferred distribution tool once tested; the minimal Python installer supports offline use. Do not name excluded products in public documentation.
- **NVIDIA SkillEvaluator Tier 2 and Tier 3 are excluded.** Do not run, configure, or list them as future mandatory stages.
- Paid AI APIs, external embeddings, and cloud LLM services **must not be mandatory** for installation, validation, release, or use of skills.
- Do not automatically install third-party agent plugins. Audit origin, license, version, permissions, and necessity first.
- Do not implement separate versioning cores for each agent: build one independent TESSERA core with thin adapters.
- Do not reimplement GitHub CLI's native package-management functionality without a demonstrated technical need.

## How to evaluate any new tool

1. Verify official origin and current version.
2. Inspect license and executable dependencies.
3. Confirm no paid keys are required and that the tool performs the necessary function.
4. Test in isolation, without access to private credentials or unrelated projects.
5. Measure runtime, dependency footprint, results, and side effects.
6. Pin verified versions and add reproducible tests/CI.
7. Record findings in canonical Russian and full English translation. Mark untested behavior NOT_VERIFIED.

## Offline installer

The existing Python `install.py` remains a minimal offline and custom-profile option. Official `gh 2.105.0` in `--from-local` mode may overwrite preexisting files even without `--force`; check target absence before using the CLI. See [T10.01](GH_SKILL_INSTALL.en.md). It must not compete with `gh skill` as a universal package manager. Copying into a project requires explicit authorization and must not silently overwrite an installed skill.

## Related documentation

- [Roadmap](ROADMAP.en.md)
- [Architecture](ARCHITECTURE.en.md)
- [Version policy](VERSIONING.en.md)
- [Language policy](I18N.en.md)

**T12.02.02.03:** SkillSpector 2.13.6 is limited to isolated static review, pinned source/wheel/lock hashes, no LLM; acceptance pending. See [SKILLSPECTOR_REVIEW](SKILLSPECTOR_REVIEW.en.md).

[CI 45370414762](https://github.com/TalonSQU/TESSERA/actions/runs/45370414762) PASS: 454+19 tests; 16/16 files, 100% coverage, complete_with_caveats (4 reference_missing), risk 78/100 HIGH, exit 1 (threshold 50 exceeded), 12 findings (10 MEDIUM, 2 HIGH), zero suppressions, both synthetic fixtures PASS, 13.32 s. T12.02.02.03 COMPLETE within direct static execution scope; findings and full NVIDIA security acceptance remain open.

**T12.03.03:** [SkillSpector 2.13.7 security upgrade](SKILLSPECTOR_UPGRADE.en.md) — candidate; live acceptance pending. Historical 2.13.6 results retained.

[CI 45376675127](https://github.com/TalonSQU/TESSERA/actions/runs/45376675127) PASS: 494+19 tests; SkillSpector 2.13.7, 17/17 files, complete, 100%, 16 MEDIUM (AE4 6, AST3 6, AST4 3, LP3 1), zero HIGH, risk 53/100 HIGH, exit 1, zero suppressions, both fixtures PASS, 11.37 s. OSV: 74 Python distributions, zero packages with entries, zero source-commit entries; cryptography 50.0.2, langgraph 1.2.20, pyasn1 0.6.5. T12.03.03 COMPLETE within upgrade and repeat OSV scope; new AST3 and threshold exceedance remain open. Release awaits sequential acceptance.
