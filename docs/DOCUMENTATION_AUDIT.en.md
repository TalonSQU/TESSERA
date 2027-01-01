# File-by-file documentation audit

[Русский — оригинал](DOCUMENTATION_AUDIT.md) | **English — translation**

## Snapshot 2027-01-01

Source Git commit `b7787af2ae4b4d655b6546b34b67c1d9960ea736`. The [file inventory](audits/documentation-b7787af.jsonl) records paths, content SHA-256, roles, text status and lines matching potential staleness rules. The snapshot contains 1047 files, including 428 Markdown files. The inventory includes source, configuration, examples and history. Roles are inferred from paths.

The algorithm reported 230 rule matches, including historical examples and test data. Matches require contextual review and do not establish defects. Coverage establishes enumeration and hashing. Semantic review of every line remains unverified.

## Corrections and evidence

- Updated security policy, README navigation, installation guidance, architecture and dependency map. Checked links and claims about current versions and capabilities.
- Checked protection settings using GitHub Rulesets API and repository settings. The dated result is in [GitHub Security](GITHUB_SECURITY.en.md). Private vulnerability reporting was disabled at observation time.
- Clarified the boundaries of four skills and their source versions in READMEs. Independent source versions and both changelogs were updated. Catalog pins target the new independent tags, verified after CI.
- Historical CI results, instructions for old tags and examples were preserved. Historical qualifiers were added to older release claims.
- The first candidate CI stopped at `HISTORY_TOTAL_BYTES_LIMIT`. A local reachable-ref inventory measured 168457513 unique blob bytes against the previous 160 MiB limit. The budget was raised to 192 MiB, retaining all-blob scanning and other limits. The new CI must confirm execution.

## Repeat the checks

`python -B tools/audit_documentation.py --revision HEAD` emits per-file JSONL for the selected commit. `--summary` prints a summary. The tool reads a Git archive without executing file contents. Its rules provide review leads and cannot replace semantic review.

`python -B tools/sync_documentation.py` checks managed README and SECURITY blocks, links, skill versions and CHANGELOG headings. `--write` refreshes managed blocks. CI runs both checks. GitHub state, external links, translation meaning and release evidence require separate verification.
