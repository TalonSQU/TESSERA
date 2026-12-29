#!/usr/bin/env python3
"""Verify a supplied ZIP against an independently pinned file manifest, read-only."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import stat
import struct
import sys
import zipfile
import zlib

from cleanup_plan import PlanError, path_parts
from recovery_manifest import SHA, identity, records, require, unique

MAX_MANIFEST = 4 * 1024 * 1024
MAX_ARCHIVE = 128 * 1024 * 1024
MAX_PAYLOAD = 512 * 1024 * 1024
MAX_MEMBER = 256 * 1024 * 1024
MAX_ENTRIES = 8192
MAX_CENTRAL = 2 * 1024 * 1024
CHUNK = 64 * 1024


def open_regular(path):
    before = os.lstat(path)
    require(stat.S_ISREG(before.st_mode) and not
            getattr(before, "st_file_attributes", 0) & 0x400, "FILE_TYPE")
    flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(path, flags)
    stream = os.fdopen(fd, "rb")
    after = os.fstat(fd)
    if not stat.S_ISREG(after.st_mode) or not os.path.samestat(before, after):
        stream.close()
        raise PlanError("FILE_CHANGED")
    return stream


def fingerprint(stream, limit):
    total, sha = 0, hashlib.sha256()
    while chunk := stream.read(CHUNK):
        total += len(chunk)
        require(total <= limit, "SIZE_LIMIT")
        sha.update(chunk)
    return total, sha.hexdigest()


def stamp(stream):
    s = os.fstat(stream.fileno())
    return s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns


def check_directory_bound(stream, size):
    # Bound central-directory allocation before ZipFile parses it. ZIP64 and
    # multi-disk archives are outside this verifier's contract.
    stream.seek(max(0, size - 65557))
    tail = stream.read(65557)
    offset = tail.rfind(b"PK\x05\x06")
    require(offset >= 0 and offset + 22 <= len(tail), "ZIP_DIRECTORY")
    _, disk, central_disk, local_count, count, length, start, comment = struct.unpack_from(
        "<4s4H2LH", tail, offset)
    require(offset + 22 + comment == len(tail) and disk == central_disk == 0
            and local_count == count and count <= MAX_ENTRIES and length <= MAX_CENTRAL
            and start + length == size - len(tail) + offset, "ZIP_DIRECTORY")
    stream.seek(0)
    return count


def member_digest(source, archive, entry, limit, sink=None):
    # ZipFile validates local names and overlapping entries. Read the bounded
    # compressed region independently so a forged uncompressed size cannot
    # hide extra decompressed bytes from ZipExtFile's size-limited reader.
    with archive.open(entry):
        pass
    source.seek(entry.header_offset)
    header = source.read(30)
    require(len(header) == 30, "LOCAL_HEADER")
    fields = struct.unpack("<4s5H3L2H", header)
    require(fields[0] == b"PK\x03\x04" and fields[2] == entry.flag_bits
            and fields[3] == entry.compress_type and fields[1] < 45
            and fields[7] != 0xffffffff and fields[8] != 0xffffffff, "LOCAL_HEADER")
    expected_header = (entry.CRC, entry.compress_size, entry.file_size)
    require(fields[6:9] == expected_header or
            (entry.flag_bits & 8 and fields[6:9] == (0, 0, 0)), "LOCAL_HEADER")
    source.seek(fields[-2] + fields[-1], os.SEEK_CUR)
    remaining = entry.compress_size
    decoder = zlib.decompressobj(-15) if entry.compress_type == zipfile.ZIP_DEFLATED else None
    total, crc, sha = 0, 0, hashlib.sha256()

    def consume(data):
        nonlocal total, crc
        total += len(data)
        require(total <= limit, "MEMBER_SIZE")
        crc = zlib.crc32(data, crc)
        sha.update(data)
        if sink is not None:
            sink.write(data)

    while remaining:
        chunk = source.read(min(CHUNK, remaining))
        require(chunk, "MEMBER_TRUNCATED")
        remaining -= len(chunk)
        if decoder is None:
            consume(chunk)
        else:
            while chunk:
                consume(decoder.decompress(chunk, CHUNK))
                chunk = decoder.unconsumed_tail
                require(not decoder.unused_data and (not decoder.eof or not remaining),
                        "MEMBER_TRAILING_DATA")
    require(decoder is None or decoder.eof, "MEMBER_TRUNCATED")
    require(crc == entry.CRC, "MEMBER_CRC")
    if entry.flag_bits & 8:
        descriptor = source.read(4)
        if descriptor == b"PK\x07\x08":
            descriptor = source.read(4)
        descriptor += source.read(8)
        require(len(descriptor) == 12 and struct.unpack("<3L", descriptor) == expected_header,
                "DATA_DESCRIPTOR")
    return total, sha.hexdigest()


def verify(archive_path, manifest_path, archive_sha256, manifest_sha256):
    identity(archive_sha256, SHA)
    identity(manifest_sha256, SHA)
    with open_regular(manifest_path) as source:
        raw = source.read(MAX_MANIFEST + 1)
    require(len(raw) <= MAX_MANIFEST and hashlib.sha256(raw).hexdigest() == manifest_sha256,
            "MANIFEST_PIN")
    expected = records(json.loads(raw.decode("utf-8"), object_pairs_hook=unique), True)
    require(all(row[1] <= MAX_MEMBER for row in expected.values()) and
            sum(row[1] for row in expected.values()) <= MAX_PAYLOAD, "PAYLOAD_LIMIT")
    directories = set()
    for name, _, _ in expected.values():
        parts = name.split("/")
        directories.update("/".join(parts[:i]) for i in range(1, len(parts)))
    with open_regular(archive_path) as source:
        initial = stamp(source)
        archive_bytes, sha = fingerprint(source, MAX_ARCHIVE)
        require(sha == archive_sha256, "ARCHIVE_PIN")
        count = check_directory_bound(source, archive_bytes)
        seen, seen_dirs, payload_bytes = set(), set(), 0
        with zipfile.ZipFile(source) as archive:
            entries = archive.infolist()
            require(len(entries) == count, "ENTRY_LIMIT")
            for entry in entries:
                name = entry.orig_filename
                require(name == entry.filename and len(name.encode("utf-8")) <= 1024,
                        "PATH_INVALID")
                is_dir = entry.is_dir()
                name = name[:-1] if is_dir else name
                _, key = path_parts(name.encode("utf-8"))
                mode = stat.S_IFMT(entry.external_attr >> 16)
                require(mode in (0, stat.S_IFDIR if is_dir else stat.S_IFREG), "ENTRY_TYPE")
                require(entry.extract_version < 45 and not entry.flag_bits & ~0x080e and entry.compress_type in
                        (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED), "ENTRY_ENCODING")
                if is_dir:
                    require(name in directories and name not in seen_dirs and entry.file_size == 0,
                            "DIRECTORY_INVALID")
                    seen_dirs.add(name)
                    require(member_digest(source, archive, entry, 0)[0] == 0,
                            "DIRECTORY_INVALID")
                    continue
                require(key in expected and key not in seen and expected[key][0] == name,
                        "MEMBER_UNEXPECTED_OR_ALIAS")
                _, size, expected_sha = expected[key]
                require(entry.file_size == size, "MEMBER_SIZE")
                actual_size, actual_sha = member_digest(source, archive, entry, size)
                require(actual_size == size and actual_sha == expected_sha, "MEMBER_DIGEST")
                seen.add(key)
                payload_bytes += actual_size
        require(len(seen) == len(expected), "MEMBER_MISSING")
        require(stamp(source) == initial, "FILE_CHANGED")
    return {"status": "ARCHIVE_BYTES_MATCH", "files": len(seen), "payload_bytes": payload_bytes,
            "archive_bytes": archive_bytes, "restore_semantics": "NOT_VERIFIED",
            "provenance": "NOT_VERIFIED", "deletion_authorized": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", required=True)
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--archive-sha256", required=True)
    parser.add_argument("--manifest-sha256", required=True)
    args = parser.parse_args()
    try:
        result = verify(args.archive, args.manifest, args.archive_sha256, args.manifest_sha256)
        code = 0
    except PlanError as exc:
        result, code = {"status": "BLOCKED", "reason": str(exc), "deletion_authorized": False}, 2
    except (OSError, ValueError, UnicodeError, RecursionError, RuntimeError,
            NotImplementedError, zipfile.BadZipFile, zlib.error, EOFError):
        result, code = {"status": "BLOCKED", "reason": "ARCHIVE_OR_INPUT_INVALID",
                        "deletion_authorized": False}, 2
    print(json.dumps(result, sort_keys=True))
    return code


if __name__ == "__main__":
    sys.exit(main())
