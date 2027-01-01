# Project Cleanup

[Русский — оригинал](README.md) | **English — translation**

**Source version: [0.0.21](VERSION).** Metadata inventory, REVIEW planning and explicit reversible single-file staging in an authorized test environment are available. Permanent deletion is unsupported and production acceptance remains open. Use an exact verified pin; a new version requires CI and an annotated tag.

Historical version 0.0.4 included: PC01/PC02 and bounded fixture-only PC03 stage/restore; 0.0.1 accepted by independent tag. A standalone skill for local and GitHub hygiene, storage measurement and growth prevention. Install the entire directory; see [SKILL](references/SKILL.en.md). No paid APIs or external packages required.

```bash
python -B scripts/inventory.py --root <project-root>
python -B scripts/inventory.py --root <project-root> --details
```

The first mode outputs aggregates only; the second adds private relative paths of the largest observed REVIEW files (do not publish). No deletion. See [inventory](references/INVENTORY.en.md), [Git/GitHub](references/GIT_STORAGE.en.md), [roadmap](references/ROADMAP.en.md). PC01: native CI Linux 21 PASS, Windows 20 PASS + FIFO SKIP (v0.0.90). PC02: catalog tests accepted; agent acceptance NOT_VERIFIED.

Private details also report up to 20 largest top-level directory groups (null denotes root files). Aggregation keeps at most 8192 groups; private_top_level_complete=false marks omitted groups, not a change to the aggregate inventory. A directory group is not an approved deletion target.

Isolated Linux evidence: 18/18 tests PASS; source and test Git blobs matched exactly. Synthetic fixture: 10000 files × 128 bytes = 1280000 logical bytes, three inventory passes 104/114/103 ms, median 104 ms. Not a Windows or actual project benchmark; native CI and client tests pending.

Scope hardening: known credential-store directories are not enumerated; excluded subtrees have unknown size and a separate sensitive_dirs count. Explicit roots within such directories or Git metadata, the detected user profile and its ancestors are refused. If the profile cannot be determined, return BLOCKED rather than changing the host environment. Protected filename hints additionally cover credential/password/token stems, key names and common credential filenames. Regression tests guard against content opens; this is not a security sandbox or an exhaustive sensitive-name detector.

## Git-aware plan

[PC02](references/CLEANUP_PLAN.en.md) — optional read-only `cleanup_plan.py` checks two explicitly supplied Git captures, bounded scopes and metadata. REVIEW only, never deletion authority. 28/28 Linux tests; native CI required. Actual execution, recovery and client pilot open.

## PC03: reversible execution

[PC03](references/CLEANUP_EXECUTION.en.md) stages one confirmed file in `.cleanup-quarantine` and restores it without overwriting. There is no permanent deletion and no physical reclaim claim. Synthetic fixtures cover the positive path, refusals, conflicts and recovery; native CI for this candidate and use on a real project remain NOT_VERIFIED.

## Backup manifest comparison

[Recovery Manifest](references/RECOVERY_MANIFEST.en.md) — optional read-only helper comparing separately supplied runtime/recovery manifests against independently pinned expectations. Does not prove provenance, observation completeness or recoverability and never authorizes deletion. Candidate CI pending.

[Storage budget](references/STORAGE_BUDGET.en.md): observed logical bytes only.
