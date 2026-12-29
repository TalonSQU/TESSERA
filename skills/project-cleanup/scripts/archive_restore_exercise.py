#!/usr/bin/env python3
"""Rehearse ZIP byte restoration into a new private scratch directory."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import sys
import tempfile
import zipfile
import zlib

import archive_verification as av
from inventory import ordinary_root, reparse
from storage_budget import review_staging_budget


def directory(root, parts):
    current = root
    for part in parts:
        current = current / part
        try:
            current.mkdir(mode=0o700)
        except FileExistsError:
            pass
        info = current.lstat()
        av.require(stat.S_ISDIR(info.st_mode) and not reparse(info), "SCRATCH_CHANGED")
    return current


class SparseWriter:
    """Seek over zero chunks; actual sparse allocation depends on the filesystem."""
    def __init__(self, stream):
        self.stream = stream

    def write(self, data):
        if data and not any(data):
            self.stream.seek(len(data), os.SEEK_CUR)
        else:
            self.stream.write(data)

    def finish(self):
        self.stream.truncate(self.stream.tell())


def exercise(archive_path, manifest_path, archive_sha256, manifest_sha256, scratch_root, reserve_bytes,
             sparse=False):
    """Leave the new directory in place, including on failure. Never overwrite."""
    created = None
    try:
        checked = av.verify(archive_path, manifest_path, archive_sha256, manifest_sha256)
        root = ordinary_root(scratch_root)
        with av.open_regular(manifest_path) as source:
            raw = source.read(av.MAX_MANIFEST + 1)
        av.require(len(raw) <= av.MAX_MANIFEST and hashlib.sha256(raw).hexdigest() == manifest_sha256,
                   "MANIFEST_PIN")
        expected = av.records(json.loads(raw.decode("utf-8"), object_pairs_hook=av.unique), True)
        with av.open_regular(archive_path) as source:
            initial = av.stamp(source)
            _, digest = av.fingerprint(source, av.MAX_ARCHIVE)
            av.require(digest == archive_sha256, "ARCHIVE_PIN")
            source.seek(0)
            remaining = checked["payload_bytes"]

            def budget():
                result = review_staging_budget(shutil.disk_usage(root).free, reserve_bytes, remaining)
                av.require(result["status"] == "ESTIMATED_FIT", "SCRATCH_BUDGET")

            budget()
            created = Path(tempfile.mkdtemp(prefix="restore-exercise-", dir=root))
            restored, allocated = 0, 0
            with zipfile.ZipFile(source) as archive:
                for entry in archive.infolist():
                    if entry.is_dir():
                        continue
                    _, key = av.path_parts(entry.orig_filename.encode("utf-8"))
                    av.require(key in expected and expected[key][0] == entry.orig_filename,
                               "MEMBER_UNEXPECTED_OR_ALIAS")
                    name, size, sha = expected[key]
                    budget()
                    parts = name.split("/")
                    parent = directory(created, parts[:-1])
                    target = parent / parts[-1]
                    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
                    with os.fdopen(os.open(target, flags, 0o600), "wb") as output:
                        writer = SparseWriter(output) if sparse else output
                        actual_size, actual_sha = av.member_digest(source, archive, entry, size, writer)
                        if sparse:
                            writer.finish()
                    av.require(actual_size == size and actual_sha == sha, "MEMBER_DIGEST")
                    with av.open_regular(target) as output:
                        av.require(av.fingerprint(output, size) == (size, sha), "RESTORED_DIGEST")
                        blocks = getattr(os.fstat(output.fileno()), "st_blocks", None)
                        allocated = None if blocks is None or allocated is None else allocated + blocks * 512
                    remaining -= size
                    restored += 1
            av.require(remaining == 0 and restored == len(expected) and av.stamp(source) == initial,
                       "RESTORE_INCOMPLETE")
        return {"status": "RESTORED_BYTES_MATCH", "files": restored, "payload_bytes": checked["payload_bytes"],
                "exercise_directory": created.name, "restore_semantics": "NOT_VERIFIED",
                "sparse_requested": sparse, "observed_allocated_bytes": allocated,
                "deletion_authorized": False}
    except (ValueError, OSError, UnicodeError, RecursionError, RuntimeError, NotImplementedError,
            zipfile.BadZipFile, zlib.error, EOFError):
        return {"status": "BLOCKED", "exercise_directory": created.name if created else None,
                "partial_artifacts_retained": created is not None, "deletion_authorized": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ("archive", "manifest", "archive-sha256", "manifest-sha256", "scratch-root"):
        parser.add_argument("--" + option, required=True)
    parser.add_argument("--reserve-bytes", type=int, required=True)
    parser.add_argument("--sparse", action="store_true", help="seek over zero chunks where supported")
    args = parser.parse_args()
    result = exercise(args.archive, args.manifest, args.archive_sha256, args.manifest_sha256,
                      args.scratch_root, args.reserve_bytes, args.sparse)
    print(json.dumps(result, sort_keys=True))
    return 0 if result["status"] == "RESTORED_BYTES_MATCH" else 2


if __name__ == "__main__":
    sys.exit(main())
