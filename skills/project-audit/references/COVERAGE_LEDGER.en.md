# Per-file coverage reconciliation — PA03 (candidate)

[**Русский — оригинал**](COVERAGE_LEDGER.md) | [English — translation](COVERAGE_LEDGER.en.md)

`python scripts/coverage_ledger.py` reads JSON from stdin (up to 16 MiB, up to 50,000 files). It does not read the project, execute analyzers, access the network or write files. It reconciles supplied declarations, not actual audit depth.

Input: schema_version=1, inventory — [Inventory Engine](INVENTORY.en.md) report, inventory_sha256 — separately retained metadata_sha256 for that snapshot, reviews — records {path, kind, reason, content_sha256, evidence_sha256}. Recompute the inventory payload fingerprint using its current format. Check file counts and sizes, gaps and traversal status. Paths match exact case-sensitive relative strings; colon, backslash, control characters and empty/dot/dotdot components are unsupported. This is neither filesystem normalization nor full validation of every inventory field.

| kind | reason | Fingerprints |
| --- | --- | --- |
| CONTENT_REVIEW | null | Both SHA-256 |
| BINARY_REVIEW | null | Both SHA-256 |
| METADATA_ONLY | METADATA_SCOPE / SIZE_LIMIT / TOOL_UNAVAILABLE | null |
| EXCLUDED | PRIVATE / OUT_OF_SCOPE / POLICY | null |
| NOT_VERIFIED | NOT_REVIEWED / TOOL_UNAVAILABLE / CHANGED / SIZE_LIMIT | null |

When `exclude_nested_git` is present, it must be `true` and is included in the fingerprint. An absent flag retains the original inventory format.

Content/binary review requires supplied nonzero SHA-256 digests of the reviewed bytes and associated evidence, not metadata or a commit SHA. The tool checks format and relations, not the bytes, source authenticity, review quality or execution. Duplicate/foreign paths, mismatched fingerprints and contradictory counters are blocked. Missing declarations count as NOT_VERIFIED. Output contains aggregate counts, input digests and missing-declaration ordinals (1-based in inventory.files), never the paths or evidence themselves.

scoped_denominator is the supplied file count only for SCOPED_COMPLETE without unresolved gaps or pending directories; otherwise null. Excluded subtrees and individually excluded files are separate, never treated as reviewed. Do not compute a percentage for an unknown denominator or zero files. LEDGER_RECONCILED only means all supplied paths are classified, including EXCLUDED/NOT_VERIFIED. Exit 0 — declaration reconciliation in the declared complete scope, 1 — missing declarations or incomplete traversal, 2 — invalid input. No exit establishes actual audit acceptance.

Keep the input list private: paths and evidence may be confidential. Establish content integrity, repeat observations and criterion status separately with independent observations and [Evidence Core](EVIDENCE_CORE.en.md). Metadata can remain unchanged after byte substitution; this tool cannot detect that. GitHub/HYBRID adapters, actual content reads and semantic verification remain open.


## Supplied-byte verification

`python scripts/verify_coverage_bytes.py` reads JSON `{ledger, contents}` with optional `review_evidence`. `ledger` follows the contract above, and `contents` contains `{path, base64}` records only for CONTENT_REVIEW and BINARY_REVIEW. It checks exact paths, lengths and SHA-256. Limits are 16 MiB of input JSON, 1 MiB per file and 8 MiB of decoded data in total. Output excludes contents and paths. Supply authorized data only.

Exit 0 means BYTES_MATCH or BYTES_AND_EVIDENCE_MATCH with a complete inventory and ledger. Exit 1 means incomplete data or no declared content reviews. Exit 2 means invalid input or mismatch. Matching bytes do not establish provenance, semantic review or audit completion. The script does not read project files or access the network.

Inventory with `--exclude-nested-git` counts `NESTED_GIT_EXCLUSION` as an excluded subtree, alongside `DEFAULT_EXCLUSION`. Its contents are not counted as reviewed.
## Review artifact bytes

To check review artifacts, add `review_evidence` entries `{path, base64}` for
CONTENT_REVIEW and BINARY_REVIEW. Each path must match a declaration and its
bytes must match `evidence_sha256`. The 8 MiB limit covers content and evidence
together, with 1 MiB per entry. BYTES_AND_EVIDENCE_MATCH confirms only supplied
byte equality. MISSING_EVIDENCE_BYTES indicates an incomplete set. Source
authenticity and review execution remain NOT_VERIFIED.

## Local verification of allowed files

`python scripts/local_coverage_bytes.py --root <project>` accepts JSON
`{ledger, allowed_paths}`. The separate allowlist must exactly match the
CONTENT_REVIEW and BINARY_REVIEW paths. Other files are not read. Use a trusted,
stable snapshot. Size, modification time, file type, redirects, hardlinks and
SHA-256 are checked through the existing byte verifier. The program does not
output paths or content. It does not provide an atomic snapshot, sandbox or proof
of semantic review. Observed changes block the result. Exit 0 means only that
the supplied bytes match.
