# GitHub commit/tree metadata

[Русский — оригинал](GITHUB_TREE_SNAPSHOT.md) | **English — translation**

`python scripts/github_tree_snapshot.py` reads up to 16 MiB of JSON and 50,000 tree entries from stdin. The top-level fields are `schema_version: 1`, `commit_sha`, `commit` and `tree`. Supply the GitHub Git commits API response for the exact commit and the Git trees API response with `recursive=1` for `commit.tree.sha`. Use an authorized repository and separately verify its identity. Example GET requests using gh

```text
gh api repos/OWNER/REPO/git/commits/COMMIT
gh api "repos/OWNER/REPO/git/trees/TREE?recursive=1"
```

The script makes no network requests. It rebuilds Git tree objects and compares their SHA values with the supplied IDs. It checks SHA linkage, `truncated=false`, paths, parent trees, modes, types and blob sizes. Incomplete or conflicting responses are blocked. For large trees, use an authorized per-tree traversal and a separate completeness check. The script does not perform that traversal.

The default result contains aggregate counts and a SHA-256 of normalized metadata. `--include-paths` adds paths and requires care with output confidentiality. Symlinks and gitlinks are counted separately and are never followed. The check does not authenticate JSON, verify file bytes or audit execution, or establish branch freshness. For a branch, separately compare its SHA before and after collection.

API references — [Git commits](https://docs.github.com/en/rest/git/commits), [Git trees](https://docs.github.com/en/rest/git/trees).

Tree hashes bind names, modes and object IDs to the supplied root tree ID. Blob sizes and the commit object itself are not independently verified. SHA-1 is used for Git object compatibility.

## Supplied blob bytes

Use `--verify-blobs` with an envelope containing `snapshot` (the metadata input above) and `blobs` (records with `path` and canonical `base64`). Decode GitHub's base64 line wrapping before supplying it. Only regular files are accepted. Each supplied file is limited to 1 MiB and the total to 8 MiB, within the 16 MiB input limit. The Git blob ID and declared size are checked against the bytes. Missing files produce PARTIAL and exit 1. Complete regular-file matches exit 0. Invalid input exits 2. A tree with no regular files exits 1 in this mode. This does not verify symlink targets, gitlinks, commit authenticity or audit execution.
