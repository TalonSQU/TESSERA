# Backup manifest comparison

[Русский — оригинал](RECOVERY_MANIFEST.md) | **English — translation**

Optional `python -B scripts/recovery_manifest.py` accepts one UTF-8 JSON document from stdin, up to 4 MiB. Compares **supplied** records; reads no project files, backup archives, Git or network and executes no commands. Not a new backup engine or cleanup authorization.

## Input

An object with exactly schema_version=1, expected_sha256, observed_complete=true, expected and observed. Each manifest has exactly runtime_id (64 lowercase hex — an independent runtime identity, not necessarily a file hash), recovery_commit (40/64 lowercase hex Git OID), runtime and recovery. Every record in either list contains a relative path (`path`), file size in bytes (`size`), and file SHA-256 (`sha256`, 64 lowercase hexadecimal digits). Paths are relative to their own logical root; never merge lists. Expected runtime/recovery must be nonempty; an observed list may be empty to expose missing files. For legacy, observed.recovery=null and observed.recovery_commit=null; unknown observed.runtime_id may be null. All-zero identities are refused. Do not represent an inaccessible set as empty. observed_complete is a supplier assertion about the supplied scope, not verified coverage. For legacy it applies only to runtime.

expected_sha256 is SHA-256 of the independently retained canonical JSON expected object: Use Python `json.dumps` with sorted keys (`sort_keys=True`), ASCII escaping (`ensure_ascii=True`), and compact comma and colon separators without spaces. Encode as ASCII with no trailing newline. List order affects the pin; membership comparison is order-independent. Obtain the pin from a trusted independent baseline before observation; never derive it from a newly supplied copy. Pin match checks internal consistency only. Without independent baseline or trusted provenance, do not use the result as recovery evidence.

Up to 4096 records per list, 1024 UTF-8 bytes and 64 components per path, size 0..2^63-1 bytes. Reuses portable path_parts from PC02; rejects traversal, .git, reserved and ambiguous paths. Additionally rejects duplicates/aliases, file/descendant conflicts, parent-folder aliases, and more than 65536 prefixes or 8 MiB of prefix UTF-8 representations per list. Ordinary files only; links, special objects, topology, ACL/ADS, ownership and empty directories are outside this contract and need separate proof. Do not split independent membership evidence to bypass limits.

## Result

- Exit 0 SUPPLIED_MANIFESTS_MATCH — exact match of both lists (path, size, hash) and identities.
- Exit 1 DIFFERENT — missing/extra/changed in either domain or differing/unknown identity. An alias across expected and observed path counts as changed.
- Exit 1 LEGACY_RUNTIME_ONLY — runtime records match but recovery is absent; identity separately reported as MATCH, DIFFERENT or UNKNOWN. Different runtime records give DIFFERENT.
- Exit 2 BLOCKED — invalid/incomplete input, unsupported path or wrong pin.

Only aggregate counts and fixed statuses are returned, never names, hashes or paths. Always deletion_authorized=false, provenance=NOT_VERIFIED, live_completeness=NOT_VERIFIED, recovery_exercise=NOT_VERIFIED. No reclaimed-space computation. Runtime MATCH is not a full backup. Real acceptance requires independent source, exact revision, full observation of membership/types, isolated restore, dependency/reference/freshness checks and retention policy. Even full MATCH never authorizes deletion.

## Basis and verification

[BagIt RFC 8493](https://www.rfc-editor.org/rfc/rfc8493.html) distinguishes payload listing and checksum verification; [restic check](https://restic.readthedocs.io/en/v0.16.5/045_working_with_repos.html) distinguishes structural checks and data reads. Reuse the principle, not a BagIt/restic implementation or dependency. PC02 path_parts and existing skill_tree membership comparison approach; Fixture Integrity remains the independent negative-test contract. Tests prepared for matching, different recovery with matching runtime, legacy, missing/extra/changed records, aliases, wrong pin, incomplete observation and actual temporary files. CI and live restoration pending. #126 #183.

Targeted Linux fixture: 12/12 test methods PASS, Python 3.13.5, 4.740 s. Exact source and test Git blobs matched (f2cc92b53d6ffc30e5b1e7b70fbe66054799ca9b and 8d23a2c961935a34ff6182baeaeab5014ba0f12b); the path_parts/PlanError dependency was reproduced in an isolated module from inspected PC02. Import of the full original PC02 module, Windows and CI remain NOT_VERIFIED; no actual backup modified.

Repeated targeted Linux fixture: 12/12 PASS, Python 3.13.5, 4.111 s. All four complete Git blobs matched: recovery_manifest.py f2cc92b53d6ffc30e5b1e7b70fbe66054799ca9b, test_recovery_manifest.py 8d23a2c961935a34ff6182baeaeab5014ba0f12b, cleanup_plan.py 4c8349456a95bfabc2d498ef68e71e0ff2f0b5f6, inventory.py 2059692d550fd4b380cae3e8fe24540bf5c9ffe0. Actual imports of original PC02/PC01, no stub. Windows, full catalog CI, client activation and live recovery NOT_VERIFIED. No real data modified.

## Comparing reproducible caches

`python -B scripts/cache_equivalence.py` reads up to 4 MiB of JSON from stdin. Schema 1 contains `canonical` with `source_id` and `entries`, `canonical_sha256` (canonical JSON SHA-256 as described above), `observed` entries, `observed_complete`, `observed_source_id` and `recovery_verified`. Source identifiers are SHA-256. Obtain the pin and canonical manifest independently of the cache being compared.

Each entry contains `path` and `type`. File requires `size` and `sha256`, symlink/junction requires `target`, and directory has no additional fields. Paths and targets must be portable relative names without parent traversal. Targets are never followed. Absolute targets, hardlinks and special types require separate review. Limits are 4096 entries and 65536 prefixes per list.

SUPPLIED_EQUIVALENT means the supplied records, claimed source and recovery confirmation match. UNKNOWN, DIFFERENT and RECOVERY_UNVERIFIED require retention for review. A match does not establish provenance, completeness of live observation or deletion authority. Check consumers and freshness before any action.

## Filesystem refusal

On a stage/restore refusal the executor stops without retrying. `failure_kind` distinguishes access denial, locking, unsupported filesystem operations and other OS errors. The policy cause remains NOT_VERIFIED. When `recovery_required=true`, preserve the journal and payload for a separate recovery review. Do not bypass the refusal through another shell, API or GUI.
