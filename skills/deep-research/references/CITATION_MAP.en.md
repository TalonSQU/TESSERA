# Research citation map

[Русский — оригинал](CITATION_MAP.md) | **English — translation**

Optional read-only Python 3.10+ helper, no network or third-party dependencies. Supply trusted bounded JSON via stdin: `python scripts/citation_map.py < map.json` (in a shell supporting stdin redirection). No secrets or private paths. Do not automatically create a file; stdout is the result, fixed error codes go to stderr.

Version 1:

```json
{"schema_version":1,"as_of":"2026-12-16","sources":[{"id":"s1","origin":"group1","locator":"fixture:s1","access":"FULL","observed_on":"2026-12-16"}],"claims":[{"id":"c1","support":["s1"],"counter":[]}]}
```

IDs are non-private labels. locator is an exact link/identifier/section where possible; availability is not checked. origin is a declared common provenance group, not independent provenance proof. FULL denotes reported inspection of relevant source material; PARTIAL/UNAVAILABLE do not count as full support. Dates are observation calendar dates in a consistently declared timezone; as_of is not trusted time. Retain supporting and contrary links separately for each claim. A source in both groups of one claim requires clarification and is rejected. An empty source set is allowed; claims must be nonempty.

SUPPORT_RECORDED, COUNTER_RECORDED, CONFLICT_RECORDED and NO_FULL_SOURCE_RECORDED describe supplied links only. Incomplete sources are unresolved; identical origin counts once on each side. SUPPORT_RECORDED does not prove a claim. Compare with an independently defined set of material claims and inspect the sources separately. Out of scope: authenticity, freshness, relevance, real independence, citation quality and search completeness. Do not create a mandatory second register; use a temporary projection of the existing research register. Evidence Core records separate checks and is not replaced by this tool.

Limits: 256 KiB input, 512 sources and claims of each kind, 64 references per side of a claim; duplicate keys/IDs, unknown links, invalid dates and observations after as_of are rejected. SHA-256 binds canonical JSON, with array order significant. Exit 0 means accepted structure including conflicts; 2 means invalid input. Output excludes locator. Absence of evidence is not disproof.

Method references: [PRISMA-S](https://www.prisma-statement.org/prisma-search) — adapted transparent search reporting, not formal systematic review compliance; [Agent Skills evals](https://developers.openai.com/blog/eval-skills) — independent agent behavior evaluation, not replaced by validator tests.

Exact duplicate locators are rejected. Different URLs for the same publication require manual origin grouping. Optional `--max-age-days N` (0–36500) excludes observations older than N calendar days relative to as_of from full support. Stale links appear in stale and unresolved. Without the option age is not assessed. This is a local policy, not verification of actual freshness.


## Plan before searching

`python -B skills/deep-research/scripts/research_plan.py` reads JSON from stdin.
Fields are schema_version=1, question, subquestions (id and question),
assumptions, include, exclude, source_classes and stop. Classes are
PRIMARY_RESEARCH, OFFICIAL_DOC, STANDARD, SOURCE_CODE and SECONDARY. Stop contains
condition, max_queries and max_sources. Inclusion and exclusion criteria must
be distinct. The --expect-plan-sha256 option compares a previously pinned plan.
The tool checks structure and fingerprint. It does not search or verify coverage.

[PRISMA-P](https://www.prisma-statement.org/s/PRISMA-P-checklist.pdf) provides
an example of specifying eligibility and sources in advance. This short plan
does not claim full systematic-review protocol compliance.


## Reconcile results with the plan

`research_coverage.py` reads JSON with schema_version=1, plan, plan_sha256,
citation_map, question_claims, search_log and stop_reason. Map subquestion IDs
to claim IDs. Each log row contains id, question and sources. Stop reasons are
CONDITION_REPORTED, BUDGET_REPORTED or INTERRUPTED. A reported budget stop
requires reaching the query or source limit. The check rejects a changed plan,
unknown references and exceeded limits. Missing links and unlogged sources are
shown separately. Logs and claims are caller supplied. Search execution, source
independence and completeness remain NOT_VERIFIED.

## Search log details

Coverage schema version 2 adds query, route, observed_on and outcome to each
search_log row. Routes are WEB_SEARCH, OFFICIAL_API, GITHUB, LOCAL or PROVIDED.
Outcomes are FOUND, NO_RESULTS, UNAVAILABLE or PARTIAL. FOUND requires source
IDs, while NO_RESULTS and UNAVAILABLE require none. Observation dates cannot
be later than the citation map's as_of date. Version 1 remains accepted with
query_details NOT_PROVIDED. Record only authorized query text, without secrets.
The helper does not execute queries or authenticate the log.
