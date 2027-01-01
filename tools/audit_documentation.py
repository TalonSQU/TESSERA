#!/usr/bin/env python3
"""Inventory every file in a Git snapshot and flag documentation claims for review."""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import io
import json
from pathlib import Path
import tarfile
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
RULES = {
    "OLD_NAVIGATION": re.compile(r"github\.com/TalonSQU/TESSERA/(?:blob|tree)/v0\.(?:0|1|2)\.\d+/", re.I),
    "CURRENT_CLAIM": re.compile(r"current priority|current release|latest release|supported versions|current baseline|"
                                r"текущая версия|текущий приоритет|актуальн\w* (?:верси|состояни|приоритет)|"
                                r"поддерживаемые версии|последний выпуск", re.I),
    "LEGACY_SCOPE": re.compile(r"0\.1\.[x0].{0,90}(?:support|release|production|перв|поддерж|выпуск|релиз)|"
                               r"(?:support|release|production|поддерж|выпуск|релиз).{0,90}0\.1\.[x0]", re.I),
    "PLANNED_IMPLEMENTATION": re.compile(r"(?:skills-ref|gh skill).{0,90}(?:planned|планиру|предлага)|"
                                         r"(?:planned|планиру|предлага).{0,90}(?:skills-ref|gh skill)", re.I),
}


def role(path: str) -> str:
    name = Path(path).name
    if "CHANGELOG" in name or "RELEASE_NOTES" in name or "/examples/" in path:
        return "HISTORY_OR_EXAMPLE"
    if path.startswith("skills/"):
        return "SKILL"
    if path.endswith(".md"):
        return "DOCUMENTATION"
    return "SOURCE_OR_CONFIG"


def record(path: str, raw: bytes) -> dict:
    result = {"path": path, "sha256": hashlib.sha256(raw).hexdigest(), "role": role(path)}
    try:
        body = raw.decode("utf-8")
    except UnicodeDecodeError:
        return {**result, "text": False, "findings": []}
    findings = []
    for line_no, line in enumerate(body.splitlines(), 1):
        for rule, pattern in RULES.items():
            if pattern.search(line):
                findings.append({"line": line_no, "rule": rule})
    return {**result, "text": True, "findings": findings}


def snapshot(root: Path, revision: str) -> tuple[str, list[dict]]:
    def git(*args):
        return subprocess.run(["git", "--no-replace-objects", "-C", str(root), *args],
                              capture_output=True, check=True, timeout=60).stdout
    commit = git("rev-parse", "--verify", revision + "^{commit}").decode("ascii").strip()
    if not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", commit):
        raise ValueError("INVALID_COMMIT")
    archive = git("archive", "--format=tar", commit)
    if len(archive) > 128 * 1024 * 1024:
        raise ValueError("ARCHIVE_LIMIT")
    records = []
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:") as tar:
        for member in tar:
            if member.isdir():
                continue
            if not member.isfile() or member.size > 1024 * 1024:
                raise ValueError("UNSUPPORTED_ENTRY")
            stream = tar.extractfile(member)
            if stream is None:
                raise ValueError("UNREADABLE_ENTRY")
            records.append(record(member.name, stream.read()))
    return commit, sorted(records, key=lambda row: row["path"])


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=ROOT)
    parser.add_argument("--revision", default="HEAD")
    parser.add_argument("--summary", action="store_true", help="Print counts instead of per-file JSONL")
    args = parser.parse_args()
    try:
        commit, rows = snapshot(args.repo, args.revision)
    except (OSError, ValueError, UnicodeError, subprocess.SubprocessError, tarfile.TarError):
        print("DOCUMENTATION_AUDIT_BLOCKED", file=sys.stderr)
        return 1
    if args.summary:
        print(json.dumps({"commit": commit, "files": len(rows), "roles": dict(Counter(r["role"] for r in rows)),
                          "rules": dict(Counter(f["rule"] for r in rows for f in r["findings"])),
                          "semantic_review": "NOT_PERFORMED"}, sort_keys=True))
    else:
        for row in rows:
            print(json.dumps({"commit": commit, **row}, ensure_ascii=True, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
