#!/usr/bin/env python3
"""Prepare an isolated Codex plugin pilot from a separately identified catalog ZIP."""
from __future__ import annotations

import argparse
import hashlib
import hmac
import io
import json
import os
import stat
import pathlib
import re
import sys
import tempfile
import zipfile

from verify_catalog_package import MAX_ARCHIVE, verify

WINDOWS_DEVICE = re.compile(r"(?:CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\..*)?\Z", re.IGNORECASE)


def json_bytes(value: object) -> bytes:
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")


def prepare(*, archive: pathlib.Path, version: str, source_commit: str,
            archive_sha256: str) -> tuple[dict[str, bytes], dict[str, object]]:
    if not isinstance(archive_sha256, str) or not re.fullmatch(r"[0-9a-f]{64}", archive_sha256):
        raise ValueError("PILOT_DIGEST_INVALID")
    archive = pathlib.Path(archive)
    if archive.is_symlink() or not archive.is_file():
        raise ValueError("PILOT_ARCHIVE_INVALID")
    with archive.open("rb") as stream:
        raw = stream.read(MAX_ARCHIVE + 1)
    if len(raw) > MAX_ARCHIVE or not hmac.compare_digest(hashlib.sha256(raw).hexdigest(), archive_sha256):
        raise ValueError("PILOT_DIGEST_MISMATCH")
    # Verify a private snapshot of the same bytes that will be read below.
    with tempfile.TemporaryDirectory() as temporary:
        snapshot = pathlib.Path(temporary) / "catalog.zip"
        snapshot.write_bytes(raw)
        verify(snapshot, version=version, source_commit=source_commit)
    prefix = f"TESSERA-{version}/"
    files = {}
    seen = set()
    with zipfile.ZipFile(io.BytesIO(raw)) as package:
        for entry in package.infolist():
            relative = entry.filename[len(prefix):]
            if not relative.startswith("skills/") and relative != "LICENSE":
                continue
            parts = relative.split("/")
            if any(not re.fullmatch(r"[A-Za-z0-9._-]+", part)
                   or WINDOWS_DEVICE.fullmatch(part) or part.endswith(".")
                   for part in parts):
                raise ValueError("PILOT_PATH_INVALID")
            destination = "plugins/tessera/" + relative
            if destination.casefold() in seen:
                raise ValueError("PILOT_PATH_COLLISION")
            seen.add(destination.casefold())
            files[destination] = package.read(entry)
    files["plugins/tessera/.codex-plugin/plugin.json"] = json_bytes({
        "name": "tessera", "version": version,
        "description": "Portable TESSERA Agent Skills catalog",
        "skills": "./skills/",
    })
    # Git-backed marketplace checkouts must preserve the catalog's LF text bytes.
    files["plugins/tessera/.gitattributes"] = b"* text=auto eol=lf\n"
    files[".agents/plugins/marketplace.json"] = json_bytes({
        "name": "tessera-pilot", "interface": {"displayName": "TESSERA Pilot"},
        "plugins": [{"name": "tessera", "source": {"source": "local", "path": "./plugins/tessera"},
                     "policy": {"installation": "AVAILABLE", "authentication": "ON_INSTALL"},
                     "category": "Productivity"}],
    })
    receipt = {"schema_version": 1, "catalog_version": version, "source_commit": source_commit,
               "archive_sha256": archive_sha256, "file_count": len(files),
               "archive_integrity": "PASS", "attestation": "NOT_VERIFIED",
               "native_client": "NOT_VERIFIED", "marketplace_source": "LOCAL"}
    return files, receipt


def redirected(info: os.stat_result) -> bool:
    return stat.S_ISLNK(info.st_mode) or bool(
        getattr(info, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400))


def compare_existing(output: pathlib.Path, files: dict[str, bytes],
                     receipt: dict[str, object]) -> dict[str, object]:
    """Read-only comparison of a generated pilot source directory, never a cache update."""
    expected = {**files, "PILOT-RECEIPT.json": json_bytes(receipt)}
    return {"mode": "CHECK_EXISTING", **compare_tree(output, expected)}


def compare_cache(output: pathlib.Path, files: dict[str, bytes]) -> dict[str, object]:
    """Compare only the plugin subtree against independently prepared archive bytes."""
    prefix = "plugins/tessera/"
    expected = {name.removeprefix(prefix): data for name, data in files.items()
                if name.startswith(prefix)}
    if ".codex-plugin/plugin.json" not in expected or not any(
            name.startswith("skills/") for name in expected):
        raise ValueError("PILOT_CACHE_EXPECTED_INVALID")
    return {"mode": "CHECK_CACHE", **compare_tree(output, expected)}


def compare_tree(output: pathlib.Path, expected: dict[str, bytes]) -> dict[str, object]:
    """Compare exact bytes and names without reading unexpected entries."""
    output = pathlib.Path(os.path.abspath(output))
    for ancestor in reversed((output, *output.parents)):
        info = ancestor.lstat()
        if redirected(info) or not stat.S_ISDIR(info.st_mode):
            raise ValueError("PILOT_OUTPUT_INVALID")
    directories = {""}
    for name in expected:
        parent = pathlib.PurePosixPath(name).parent
        while str(parent) != ".":
            directories.add(str(parent))
            parent = parent.parent
    seen = set()
    changed = unexpected = invalid = visited = 0
    pending = [("", output)]
    while pending:
        prefix, directory = pending.pop()
        with os.scandir(directory) as entries:
            for entry in entries:
                visited += 1
                if visited > len(expected) + len(directories) + 128:
                    raise ValueError("PILOT_SCAN_LIMIT")
                name = prefix + entry.name
                path = pathlib.Path(entry.path)
                # Windows DirEntry.stat may omit file identity and link count.
                info = path.lstat()
                if redirected(info) or (stat.S_ISREG(info.st_mode) and info.st_nlink != 1):
                    invalid += 1
                elif stat.S_ISDIR(info.st_mode):
                    if name in directories:
                        pending.append((name + "/", path))
                    else:
                        unexpected += 1
                elif name not in expected:
                    unexpected += 1
                elif not stat.S_ISREG(info.st_mode):
                    invalid += 1
                else:
                    seen.add(name)
                    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0) | getattr(os, "O_NONBLOCK", 0)
                    with os.fdopen(os.open(path, flags), "rb") as stream:
                        opened = os.fstat(stream.fileno())
                        if (not stat.S_ISREG(opened.st_mode) or opened.st_nlink != 1
                                or (opened.st_dev, opened.st_ino) != (info.st_dev, info.st_ino)):
                            invalid += 1
                        elif stream.read(len(expected[name]) + 1) != expected[name]:
                            changed += 1
    missing = len(set(expected) - seen)
    return {"result": "MATCH" if not (changed or unexpected or invalid or missing) else "DIFFERENT",
            "changed": changed, "unexpected": unexpected, "invalid": invalid, "missing": missing}


def build(*, output: pathlib.Path, **inputs) -> dict[str, object]:
    files, receipt = prepare(**inputs)
    output = pathlib.Path(output)
    try:
        output.mkdir(parents=False, exist_ok=False)
    except FileExistsError:
        raise ValueError("PILOT_OUTPUT_EXISTS") from None
    for name, data in sorted(files.items()):
        destination = output.joinpath(*name.split("/"))
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open("xb") as stream:
            stream.write(data)
    with (output / "PILOT-RECEIPT.json").open("xb") as stream:
        stream.write(json_bytes(receipt))
    return receipt


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", required=True, type=pathlib.Path)
    parser.add_argument("--version", required=True)
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--archive-sha256", required=True)
    parser.add_argument("--output", type=pathlib.Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--apply", action="store_true", help="Create a new pilot directory")
    mode.add_argument("--check-existing", action="store_true", help="Compare an existing pilot source without writing")
    mode.add_argument("--check-cache", type=pathlib.Path,
                      help="Compare an explicitly selected plugin cache directory without writing")
    args = parser.parse_args()
    inputs = dict(archive=args.archive, version=args.version, source_commit=args.source_commit,
                  archive_sha256=args.archive_sha256)
    try:
        if args.check_cache is not None:
            if args.output is not None:
                raise ValueError("PILOT_OUTPUT_INVALID")
            files, _ = prepare(**inputs)
            result = compare_cache(args.check_cache, files)
            print(json.dumps(result, sort_keys=True))
            return 0 if result["result"] == "MATCH" else 2
        if args.output is None:
            raise ValueError("PILOT_OUTPUT_INVALID")
        if args.check_existing:
            files, receipt = prepare(**inputs)
            result = compare_existing(args.output, files, receipt)
            print(json.dumps(result, sort_keys=True))
            return 0 if result["result"] == "MATCH" else 2
        if args.output.exists() or args.output.is_symlink() or not args.output.parent.is_dir():
            raise ValueError("PILOT_OUTPUT_INVALID")
        if args.apply:
            receipt = build(output=args.output, **inputs)
        else:
            _, receipt = prepare(**inputs)
        print(json.dumps({**receipt, "mode": "CREATED" if args.apply else "PREVIEW"}, sort_keys=True))
    except (ValueError, OSError, zipfile.BadZipFile):
        print("BLOCKED: PILOT_INPUT_OR_OUTPUT_INVALID", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
