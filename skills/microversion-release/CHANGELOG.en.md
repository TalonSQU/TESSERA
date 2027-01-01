# Microversion Release changelog

[Русский — оригинал](CHANGELOG.md) | **English — translation**

## 0.0.17

- Clarified usage boundaries in the README.

## 0.0.16

- Added preparation receipt comparison against an independent record.

## 0.0.15

- Added an annotated release milestone check and a separate manual owner request.

## 0.0.14

- Clarified initial version assignment during project extraction without Git and release boundaries.

## 0.0.13 — Updated installation URLs after owner rename

- Canonical Hermes commands and TESSERA links use TalonSQU. Helper code and prior annotated tags are unchanged; new version requires CI and a new tag.

## 0.0.12 — Clarified first release boundaries

- Manual mode, correct tag CLI arguments, automated enforcement experimental; client evidence remains tied to earlier pin. Helper code unchanged; CI pending.

## 0.0.11 — Rejected active Git filters and indexed submodules in Completion Gate

- Before git status, inspect effective clean/process filter names, working-tree and index attributes, and indexed path modes; active filters and gitlinks fail closed. Guarded Run does not execute tests after detecting a filter added by the agent. Seven regressions, including include.path, info/attributes and the literal name unspecified. Basic-profile limitations and races remain; full CI pending.

## 0.0.10 — Rejected project-local Git in Completion Gate

- Completion Gate rejects an executable candidate inside the checked project before Git runs, including resolved directory/target paths. Guarded Run inherits the fail-closed check. Added direct and alias-path negative tests and a controller regression verifying neither agent nor tests execute. External PATH trust and race risks remain; full CI pending.

## 0.0.9 — Supported scoped Git context in Codex

- Explicit root-only opt-in for the Windows sandbox's exact safe.directory entries. The child retains only the selected root, without changing parent environment or accepting mixed/unknown overrides. Added real Git and structural gate regressions. Candidate code CI and the Windows owner-create/sandbox-verify scenario passed; corrected CLI examples. Desktop and actual hook acceptance remain open.

## 0.0.8 — Isolate safe local Git operations

- Successful local tag CLI output escapes unrepresentable characters so Cyrillic cannot interrupt an operation after the tag was written. An isolated regression forces `PYTHONIOENCODING=cp1252:strict` and checks the `PASS` status after create-and-verify.

## 0.0.8 — Isolate safe local Git operations

- Successful local tag CLI output now works with legacy Windows encodings by escaping unrepresentable characters. A regression forces `PYTHONIOENCODING=cp1252:strict` for an isolated create-and-verify fixture.

- Allow only structurally valid indexed `credential.*` and network settings; their values are never read or passed to child Git. Other, incomplete, duplicate, and malformed entries are blocked before Git.
- Diagnostics report category summaries only, run no Git, and do not claim release readiness. The first full local skill suite finished FAIL (85 tests: 26 errors) because Git fixtures refused the unsafe inherited context. Tests now replace `patch.dict` with a temporary mapping substitution that does not mutate the process; expectations cover aggregated indexed-setting names. The repeated Windows suite passed 85/85 in a child test process where `GIT_*` was removed only for that child. A separate inherited-context regression and subsequent `git init` passed; the production guard is unchanged. CI, wrapper provenance, and activation in Codex/Harness remain NOT_VERIFIED.

## 0.0.7 — Refuse unknown Git restrictions

- All unknown/unapproved GIT_* cause BLOCKED before Git; unknown names and values are not published. XDG_CONFIG_HOME preserved in tag/gate, local Git operation explicitly noninteractive, no protocols or lazy fetch. Three new regression methods; four separate Linux probes PASS, full CI/clients NOT_VERIFIED. #81 OPEN.

## 0.0.6 — Require a new history entry

- Completion Gate requires one baseline heading and one newly introduced next-version heading, retaining the previous one. Predeclared versions, duplicates and lost previous heading BLOCKED. Four new Git regression methods.
- Minimal environment for two diagnostic CLI fixtures, only explicitly required system keys and synthetic overrides. Separate regression. Production policy and permissions unchanged. CI and actual client acceptance required.

## 0.0.5 — Exact target and fixture protection

- Guarded Run requires --expected-version, rejects wrong target before tests; new regression scenarios exact release, missing tag, invalid/old target, CI required.
- Old mutating Git fixtures refuse inherited Git_* before writes; new isolated fixtures use only explicit system-context allowlist. Production Git context remains fail-closed.

## 0.0.4 — Completion gate and mandatory acceptance

- Basic completion_gate.py checks exact linear history from baseline, VERSION/CHANGELOG, release tags and index flags. Stop adapter with one continuation. No commits or tags created.
- guarded_run.py: independent owner-controlled process, PLAN_ONLY by default, approved agent/tests with --execute, no-op refusal and unchanged checked SHA/tag verification. 26/26 Linux tests with disposable Git fixtures and actual child processes; full CI and actual clients NOT_VERIFIED for candidate.

## 0.0.3 — Inherited Git context diagnostics

- The context command reports recognized blocking names only, without executing Git or modifying the environment. Orphaned indexed Git config overrides are rejected. Three new skill test methods; actual host integration #81 remains open. CI and independent tag required.

## 0.0.2 — Windows installer compatibility

- Safe output to legacy console encodings; tests compare canonical paths including Windows short names. Redirect and overwrite protections retained. Native CI rerun required.

## 0.0.1 — Independent version baseline

- Establish the baseline of the existing skill; prior history remains in the catalog changelog. Runtime behavior is unchanged. Independent release requires its own verified annotated tag; activation in actual clients is not verified.
