# Project Audit

[Русский — оригинал](README.md) | **English — translation**

**Source version: [0.0.32](VERSION).** Catalog 0.1.0 boundary: manual evidence-based audit of the selected project, without automatic fixes. Start with [SKILL.md](SKILL.md) or [English translation](references/SKILL.en.md), then [directions](references/DIRECTIONS.en.md), [evidence](references/EVIDENCE.en.md), [report](references/REPORT.en.md), [acceptance](references/ACCEPTANCE.en.md) and [roadmap](references/ROADMAP.en.md). New version requires CI and annotated tag.

Install the entire skill directory according to your Agent Skills host. P04 explicitly applied in Codex CLI at catalog 0.0.172 (pin 0.0.7); automatic activation and full client acceptance NOT_VERIFIED; no mandatory third-party libraries.

Optional [Inventory Engine](references/INVENTORY.en.md) works without network or Git. Linux candidate Inventory Engine unit tests 21/21; historical Windows v0.0.74 failure (#80) fixed and accepted in native v0.0.76 CI; TOCTOU remains open. Do not substitute metadata for a content hash.

From a trusted TESSERA checkout root: `python -B tools/run_skill_tests.py --skill project-audit` runs only Project Audit tests. For independent preflight with `--skill`: `python core/release_preflight.py --repo . --skill project-audit --version 0.0.17 --config release-checks-project-audit.json --plan`. Use `--execute` only with authorization. No GitHub required; this creates no tag and does not prove agent behavior. Release Core was accepted in v0.0.70; v0.0.78 CI verified; separate preflight execution is not proven by catalog CI alone.

Optional [Git Inspector](references/GIT_INSPECTOR.en.md): 13/13 local Linux tests, status and ref counts without emitting names or remote URLs. Trusted Git checkout only. Not an integrity check; for a non-Git project use Inventory Engine and other available evidence.

Optional [Evidence Core](references/EVIDENCE_CORE.en.md): accepts only an explicitly supplied JSON register and checks its format, links, scope and binding to the declared snapshot. Windows 11 / Python 3.14.3: 15/15 tests. It does not read projects, run checks, or authenticate sources or facts; CI 45658775191 SUCCESS and the exact independent tag verified; actual agent use NOT_VERIFIED.

Optional [DELTA planner](references/DELTA_PLAN.en.md) is a candidate comparing two declared graphs and planning rechecks without evidence reuse. 14/14 isolated Linux tests; full CI and agent acceptance remain open.

Optional [Semantic Evidence Adapter](references/SEMANTIC_EVIDENCE.en.md) is a candidate for separate CI and machine-report evaluation; 46/46 local Linux tests, exact Evidence Core format compatibility. No network, writes or automatic acceptance. Full CI, tag and native pending.

Optional [Test Fixture Integrity](references/FIXTURE_INTEGRITY.en.md): 22/22 focused and 2/2 cross-skill local tests, exact refusal reason and baseline controls before/after. No new test framework. Full CI, tag and native pending.

Optional [Semantic Preservation Gate](references/SEMANTIC_PRESERVATION.en.md) compares supplied independent controls across protocol/SDK/application/storage. Declared loss is review, not PASS; synthetic controls including temporary SQLite, actual producer/native acceptance pending.

Optional [Runtime Symbol Provenance](references/RUNTIME_SYMBOL.en.md) compares trusted Python dataclass identity and supplied wire descriptions; reused observations block. Does not establish package provenance, actual execution or independent acquisition.

Optional [Coverage Ledger](references/COVERAGE_LEDGER.en.md) reconciles supplied per-file declarations with Inventory Engine. 8/8 targeted Linux tests and 3/3 composition checks; does not prove content review, Windows and native pending.

Use `scripts/verify_coverage_bytes.py` for supplied-byte verification. For explicitly allowed local paths, use `scripts/local_coverage_bytes.py`. See [Coverage Ledger](references/COVERAGE_LEDGER.en.md) for the contract and limits.

Optional Python syntax analysis is documented in [Python stub analysis](references/PYTHON_STUB_ANALYSIS.en.md).
