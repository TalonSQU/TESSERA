#!/usr/bin/env python3
"""Check release notes before a current-intent catalog tag is created."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
import subprocess
import sys

from release_automation import Blocked, parse_intent, release_notes, require


def check(root: Path) -> str:
    root = root.resolve(strict=True)
    intent = parse_intent(json.loads((root / ".github/release-intent.json").read_text(encoding="utf-8")))
    version = (root / "VERSION").read_text(encoding="utf-8").strip()
    if intent["mode"] != "current" or intent["version"] != version:
        return "NOT_APPLICABLE"
    stem = "docs/RELEASE_NOTES_" + version.replace(".", "_")
    tracked = subprocess.run(
        ["git", "-C", str(root), "ls-tree", "-r", "--name-only", "HEAD"],
        check=True, capture_output=True, text=True, encoding="utf-8", timeout=30
    ).stdout.splitlines()
    require(all(stem + suffix in tracked for suffix in (".md", ".en.md")), "RELEASE_NOTES_MISSING")
    for suffix in (".md", ".en.md"):
        name = stem + suffix
        raw = subprocess.run(["git", "-C", str(root), "show", "HEAD:" + name],
                             check=True, capture_output=True, timeout=30).stdout.decode("utf-8")
        actual = (root / name).read_text(encoding="utf-8")
        require(raw.splitlines() == actual.splitlines(), "RELEASE_NOTES_DIRTY")
        first = actual.splitlines()[0] if actual.splitlines() else ""
        require(re.search(r"(?<![\d.])" + re.escape(version) + r"(?![\d.])", first),
                "RELEASE_NOTES_VERSION")
    release_notes(root, {"version": version, "tag": "v" + version})
    return "PASS"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    try:
        print("RELEASE_NOTES_PREFLIGHT:", check(args.repo))
        return 0
    except Blocked as exc:
        print("BLOCKED:", exc, file=sys.stderr)
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
        print("BLOCKED: RELEASE_NOTES_INVALID", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
