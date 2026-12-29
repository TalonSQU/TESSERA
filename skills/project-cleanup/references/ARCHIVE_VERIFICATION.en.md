# Streaming ZIP verification

[Русский — оригинал](ARCHIVE_VERIFICATION.md) | **English — translation**

`scripts/archive_verification.py` compares a supplied ZIP with an independently pinned list of regular files. Run from the skill directory.

```bash
python -B scripts/archive_verification.py --archive backup.zip --manifest manifest.json --archive-sha256 <archive-sha256> --manifest-sha256 <manifest-sha256>
```

The UTF-8 JSON manifest is a list of objects with `path`, `size`, and `sha256` fields as defined in [Recovery Manifest](RECOVERY_MANIFEST.en.md). Obtain both SHA-256 pins from a trusted independent source. Recomputing pins from the archive under review does not establish provenance.

The check compares exact names and membership, types, sizes, CRC-32 and SHA-256 of decompressed bytes. It streams data without extraction or writes. Explicit directories are accepted only as exact parents of expected files. Links, special files, aliases, extra and duplicate entries, encryption, ZIP64 and multi-disk archives are rejected. Stored and deflate are supported. Limits are 128 MiB archive, 2 MiB central directory, 4 MiB manifest, 256 MiB per file, 512 MiB total content, 4096 files and 8192 ZIP entries.

`ARCHIVE_BYTES_MATCH` and exit 0 mean the checked bytes match. Exit 2 and `BLOCKED` indicate refusal, including a change to the open file's observable metadata. Reports omit paths. The check does not establish provenance, source-project completeness, permissions, ACLs, alternate streams, restore semantics or deletion authority. Restoration requires a separate isolated exercise and dependency review. Retain unsupported archives for separate review.

## Basis

[Python zipfile](https://docs.python.org/3/library/zipfile.html) permits duplicate names and describes name encoding. [Python zlib](https://docs.python.org/3/library/zlib.html) defines `unconsumed_tail`, `unused_data` and `eof`. The verifier rejects duplicates, bounds decompression and checks the end of the stream. Negative fixtures cover forged sizes and CRC. Checked 2026-12-29.

## Isolated restore rehearsal

The separate `scripts/archive_restore_exercise.py` command accepts the same four archive and manifest options plus required `--scratch-root` and `--reserve-bytes`. Run only with owner authorization in a preselected private ordinary directory without concurrent writers. The command verifies the archive, creates a new unique directory, writes files without overwriting and reads them back to check size and SHA-256. Before writing and before each file it checks estimated remaining space with a reserve. The estimate omits some overhead and cannot guarantee free space.

The directory remains after success or partial failure, and its name is returned as `exercise_directory`. There is no automatic cleanup or deletion. Inspect the content and agree on subsequent actions separately. Windows ACLs inherit from scratch, so verify its privacy. RESTORED_BYTES_MATCH confirms only regular-file bytes. Permissions, sparseness, alternate streams, application operation and restore semantics remain NOT_VERIFIED.

The `--sparse` option seeks over all-zero chunks and checks restored bytes. Actual allocation depends on the filesystem. `observed_allocated_bytes` is available only when the OS exposes a corresponding counter and does not prove physical savings.
