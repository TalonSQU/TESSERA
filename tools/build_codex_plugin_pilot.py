#!/usr/bin/env python3
"""Prepare an isolated Codex plugin pilot from a separately identified catalog ZIP."""
from __future__ import annotations

import argparse
import hashlib
import hmac
import io
import json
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
    parser.add_argument("--output", required=True, type=pathlib.Path)
    parser.add_argument("--apply", action="store_true", help="Create a new pilot directory")
    args = parser.parse_args()
    inputs = dict(archive=args.archive, version=args.version, source_commit=args.source_commit,
                  archive_sha256=args.archive_sha256)
    try:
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
