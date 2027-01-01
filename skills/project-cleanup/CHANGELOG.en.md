# Project Cleanup changelog

[Русский — оригинал](CHANGELOG.md) | **English — translation**

## 0.0.21

- Added ignore verification and staging of selected untracked files within checked boundaries.

## 0.0.20

- Added workspace placement checks and file restoration in disposable fixtures.

## 0.0.19

- Clarified current usage boundaries without a first-release label.

## 0.0.18

- Added filesystem refusal diagnostics (#126).

## 0.0.17

- Added cache equivalence checks and producer run markers (#126).

## 0.0.16

- Added ZIP restoration rehearsal, space checks and sparse-write verification (#126).

## 0.0.15

- Added disk dependency, staging budget and space measurement reviews (#126).

## 0.0.14

- Added streaming ZIP membership and byte verification without extraction (#126).

## 0.0.13

- Added read-only retention and recovery confirmation review (#126).

## 0.0.12

- Added read-only checks for exact producer output paths and collisions (#126).

## 0.0.11

- Added per-category logical byte and file count comparisons for comparable workloads (#126).

## 0.0.10

- Added read-only comparison of supplied root entries with project policy and evidence (#126).

## 0.0.9

- Clarified the purpose for bilingual search.

## 0.0.8

- Clarified the English purpose for bilingual search.

## 0.0.7

- Added read-only PC04, no deletion authority. #126.

## 0.0.6 — Added backup manifest comparison

- Bounded read-only runtime/recovery membership contract, independent expected-manifest pin, path, SHA-256, size and identity differences, legacy runtime-only. Regressions and file fixture prepared. CI and actual recovery NOT_VERIFIED.

Targeted Linux fixture: 12/12 test methods PASS, Python 3.13.5, 4.740 s. Exact source and test Git blobs matched (f2cc92b53d6ffc30e5b1e7b70fbe66054799ca9b and 8d23a2c961935a34ff6182baeaeab5014ba0f12b); the path_parts/PlanError dependency was reproduced in an isolated module from inspected PC02. Import of the full original PC02 module, Windows and CI remain NOT_VERIFIED; no actual backup modified.

Repeated targeted Linux fixture: 12/12 PASS, Python 3.13.5, 4.111 s. All four complete Git blobs matched: recovery_manifest.py f2cc92b53d6ffc30e5b1e7b70fbe66054799ca9b, test_recovery_manifest.py 8d23a2c961935a34ff6182baeaeab5014ba0f12b, cleanup_plan.py 4c8349456a95bfabc2d498ef68e71e0ff2f0b5f6, inventory.py 2059692d550fd4b380cae3e8fe24540bf5c9ffe0. Actual imports of original PC02/PC01, no stub. Windows, full catalog CI, client activation and live recovery NOT_VERIFIED. No real data modified.

## 0.0.5 — Clarified first release boundaries

- First release limited to read-only inventory and REVIEW plan; execution deferred, PC03 disposable only. Helper code unchanged; CI pending.

## 0.0.4 — Avoid mutating process environment in tests

- PC03 is documented as bounded manual stage/restore on disposable fixtures only: recheck SHA/size, refuse changes, conflicts and collisions, and recover after interruption. No permanent deletion or reclaimed-space claim; see `references/CLEANUP_EXECUTION.en.md`.

The Git fixture test uses a temporary `os.environ` mapping replacement instead of `patch.dict`, which changes the whole process environment. Cleanup production code is unchanged. Windows suite: 53 tests, 2 skipped; the full catalog run used a separate test child.

## 0.0.3 — Stable root Git marker observation

- Main 0.0.94 Windows CI 46042052275, job 140651970098: test_git_marker_changed_during_plan FAIL (48 other executions, 2 FIFO SKIP); old test assumed an immediate directory metadata change when creating a child file. Replace with actual directory substitution retaining the old object and separate metadata-change injection. Add refusals for disappeared marker, unknown root/marker inode and hardlinked .git file. Runtime rechecks ordinary_root and marker identity; reads no .git contents, does not authenticate Git state or authorize deletion. Renewed native CI required.

## 0.0.2 — Git-aware cleanup plan

- Optional comparison of two Git capture sets and metadata, HEAD/index/untracked protection, explicit scopes, resource bounds, opt-in private details. No deletion or Git execution. 28/28 Linux PASS, including staged deletion and sparse-index actual Git fixtures. Native CI and client acceptance open.
- PC01 0.0.1 verified by independent annotated tag; Linux 21 PASS, Windows 20 PASS + FIFO SKIP in v0.0.90.

## 0.0.1 — Safe inventory and cleanup workflow

- Initial independent skill, metadata-only inventory, traversal bounds, REVIEW classification, aggregates and private details.
- Local, Git and GitHub cleanup verification, growth prevention and measurable acceptance. No automated deletion; CI and client acceptance required.

Isolated Linux evidence: 18/18 tests PASS; source and test Git blobs matched exactly. Synthetic fixture: 10000 files × 128 bytes = 1280000 logical bytes, three inventory passes 104/114/103 ms, median 104 ms. Not a Windows or actual project benchmark; native CI and client tests pending.

- Pre-merge hardening: protected-store exclusions, explicit profile/ancestor refusal, additional protected filename hints, three regression methods including no-content-access assertions. Prior 18-test evidence applies to the earlier source; renewed CI required. No scanner suppression.
