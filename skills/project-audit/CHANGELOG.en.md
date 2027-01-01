# Project Audit changelog

## 0.0.35

- Added verification of supplied review artifact bytes.

## 0.0.34

- Added command checks in a clean checkout of an exact commit.

## 0.0.33

- Clarified current usage boundaries without a first-release label.

## 0.0.32

- Fixed coverage binding to the report snapshot.

## 0.0.31

- Added local byte verification for explicitly allowed files.

## 0.0.30

- Added supplied byte checks for implementation and test file bindings.

## 0.0.29

- Added requirement revision comparison for pinned links.

## 0.0.28

- Added optional requirement inventory coverage to the report.

## 0.0.27

- Added reconciliation of declared links against a separate requirement inventory.

## 0.0.26

- Added bounded verification of supplied regular-file bytes against Git blob IDs.

## 0.0.25

- Added validation of supplied GitHub commit/tree metadata.

## 0.0.24

- Bound the nested Git exclusion option to the inventory digest during reconciliation.

## 0.0.23

- Fixed reconciliation of excluded nested Git checkouts with inventory.

## 0.0.22

- Added optional exclusion of nested Git checkouts with explicit inventory boundaries.

[Русский — оригинал](CHANGELOG.md) | **English — translation**

## 0.0.21

- Added report rendering from evidence, trace links and findings.

## 0.0.20

- Clarified the purpose for bilingual search.

## 0.0.19

- Clarified the English purpose for bilingual search.

## 0.0.18 — Added requirement link checks

- Validate declared links and preserve Evidence Core states; hash the links. #160.

## 0.0.17 — Added Python stub analysis

- AST identifies syntactic candidates without execution and records abstractmethod and overload hints. Seven tests and self-use on the byte verifier. Findings require review. #160.

## 0.0.16 — Added supplied-byte verification

- Checks byte length and SHA-256 against Coverage Ledger, bounds input and rejects incomplete ledgers. Seven targeted tests, Inventory Engine composition. Provenance and audit execution remain unverified. #160.

## 0.0.15 — Added per-file coverage reconciliation

- PA03: reconcile declarations with metadata, missing and duplicate entries, separate exclusions and unknown denominator. 8/8 Linux tests and 3/3 composition checks. Content and native acceptance unverified. #160.

## 0.0.14 — Added runtime symbol provenance checks

- Project Audit 0.0.14: Runtime Symbol Provenance — bounded comparison of Python dataclass identity, independent roles and wire descriptions; rejects reused observations. Adds a stale bytecode cache regression. Targeted Linux checks cover 16 methods and 9 scenarios; full CI pending. Actual SDK, loaded-code provenance and production readiness NOT_VERIFIED. #160 #183.

## 0.0.13 — Strengthened monetary precision checks

- Project Audit 0.0.13: additional file-backed SQLite monetary precision regression: independent TEXT/NUMERIC/REAL readback, two collisions and three exact loss cases; targeted Linux test using the verified evaluator 1/1 PASS, full CI pending. Actual SDK/storage not verified. #160 #183.

## 0.0.12 — Added semantic preservation gate

- Ten mandatory semantic control kinds; explicit presence, seconds/nanos, decimal amount/unit/currency, request context, multiset events. Exact snapshot/contract match, BLOCKED on missing or undeclared loss, DECLARED_LOSS_REVIEW on exact declared deviations. 16 prepared methods, actual file-backed SQLite test plan and reuse of Fixture Integrity. Actual SDK/persistence and CI pending. #160 #183.

## 0.0.11 — Added test fixture integrity checks

- #165/#160/#209/#183: optional fixture_integrity.py helper for trusted local test callbacks. Independent canonical JSON pin, single replacement, exact reason, baseline before/after, refusal on corrupted or mutated fixture. 22/22 local methods and 2/2 cross-skill regressions on accepted IO06a source (9 negative, 10 positive calls, 8 reasons, 2 corruption controls). No network, new dependencies, authority or proof of complete semantic coverage. CI/Windows/native pending.

## 0.0.10 — Added semantic evidence adapter

- Optional offline helper for two explicitly versioned report formats: SDK probe (negative result) and SCA toolchain (OSV/PyPI, coverage, control, lock hash, inventory). Separate process/exit/semantic, exact repo/workflow/run/attempt/job/event/base/head/checkout; unknown bindings prevent positive classification. Bounded strict JSON, no raw echo; register reuses unchanged Evidence Core and emits OBSERVATION only. 46/46 local Linux tests (two reconstructed real reports and synthetic controls), full CI/tag/native pending. No readiness, authenticity, freshness or authority; no requests or writes. #160 #165 #162 #183.

## 0.0.9 — Updated Windows audit evidence link

- Canonical GitHub issue address updated after owner rename. Inventory code, historical SHAs and results are unchanged; new version requires CI and a new tag.

## 0.0.8 — Clarified first release boundaries

- Updated source version and actual P04 evidence; clarified read-only selected-object scope. Helper code unchanged; CI pending.

## 0.0.7 — Avoid mutating process environment in tests

Git Inspector tests temporarily replace the `os.environ` mapping instead of clearing and restoring the whole process with `patch.dict`. The production inspector and its fail-closed rules are unchanged. Windows suite: 76 tests, 1 skipped; a separate inherited-context check confirmed `GIT_*` names were preserved and a subsequent `git init` succeeded.

## 0.0.6 — Protect mutating Git fixtures

Git Inspector unit-test setup refuses inherited Git_* except pager before fixture creation or Git mutation, separate regression. Production read-only inspector unchanged. Individual owner-pilot error causes NOT_DIAGNOSED; CI and client acceptance required.

## 0.0.5 — DELTA recheck plan

Deterministic delta_plan.py validates explicitly supplied DAGs and propagates invalidation. Global context or graph changes require full rechecks. No PASS reuse or input authentication. 14/14 isolated Linux tests; full CI, tag and actual activation required. Reconciled historical CI and 0.0.4 release evidence.

## 0.0.4 — Evidence register

Added Evidence Core, a local validator for an explicitly supplied JSON evidence register. It strictly validates fields, references, scopes, snapshot and fingerprints; retains conflicting PASS/FAIL and labels STALE, UNBOUND and INDIRECT. It does not read projects, run checks, or authenticate facts. Windows 11 / Python 3.14.3: 15/15 tests. Full catalog CI and the independent skill tag require completed acceptance.

## 0.0.3 — Local Git state observation

Git Inspector: HEAD (including unborn/detached), status/ref/remote counts, repeated observations, explicit STALE. Local Linux tests 13/13; no file names or remote URLs emitted; not an atomic snapshot or content check. Updated instructions, documentation and structural regression. Windows and full acceptance open.

Correct false DEVICE_BOUNDARY on Windows (#80), strengthen metadata-only regression (#77); 21/21 Linux Inventory Engine tests, simulated Windows RED→GREEN. Native Windows CI and scanner verdict still unverified.

- Git Inspector: explicit child Git environment allowlist instead of forwarding arbitrary variables (HIGH E2); absolute git.exe/git. Strengthen hypothetical audit scope after actual Codex acceptance. Scanner and agent retest required.

- Inventory and Git Inspector test loaders use ordinary imports with a scoped path and explicit module-origin checks; removed importlib loader execution, added import-origin tests. Scanner and repeat tests required.

## 0.0.2 — Bounded metadata inventory

Optional local tool, relative paths, counters, markers, limits, visible exclusions, metadata SHA-256 (not contents), no known redirects or device traversal. 17 local Linux tests; Windows, full CI and independent release unverified. Level II PARTIAL.

Independent local test plan prepared; preflight depends on PR #70 and still requires CI.

## 0.0.1 — Level I candidate

Bilingual instructions, 30 directions, FAST/FULL/DEEP, evidence, coverage, report, 20 behavioral scenarios, five evolution levels. DELTA and tooling are planned. Actual agent trials and independent publication have not been performed.
