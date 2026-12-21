#!/usr/bin/env python3
"""Install fresh TESSERA skills for Codex from a trusted local catalog."""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import re
import stat
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
NAME = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*\Z")
REPARSE = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)
MAX_BYTES = 16 * 1024 * 1024
MAX_FILES = 1024


def direct(path: pathlib.Path) -> None:
    """Reject symlinks and Windows junctions, including existing ancestors."""
    for part in (*reversed(path.parents), path):
        try:
            info = part.lstat()
        except FileNotFoundError:
            continue
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & REPARSE:
            raise ValueError(f"Redirected path: {part}")


def snapshot(root: pathlib.Path) -> dict[str, bytes]:
    direct(root)
    if not root.is_dir():
        raise ValueError(f"Missing directory: {root}")
    files = {}
    total = 0
    pending = [root]
    while pending:
        folder = pending.pop()
        direct(folder)
        for path in sorted(folder.iterdir()):
            if path.name == "__pycache__" or path.suffix == ".pyc":
                continue
            direct(path)
            info = path.lstat()
            if stat.S_ISDIR(info.st_mode):
                pending.append(path)
            elif stat.S_ISREG(info.st_mode):
                if info.st_size > MAX_BYTES - total or len(files) >= MAX_FILES:
                    raise ValueError("Skill exceeds size limit")
                data = path.read_bytes()
                total += len(data)
                if total > MAX_BYTES:
                    raise ValueError("Skill exceeds size limit")
                files[path.relative_to(root).as_posix()] = data
            else:
                raise ValueError(f"Unsupported file: {path}")
    if "SKILL.md" not in files:
        raise ValueError(f"Missing SKILL.md: {root}")
    return files


def catalog() -> dict[str, pathlib.Path]:
    data = json.loads((ROOT / "CATALOG.json").read_text(encoding="utf-8"))
    result = {}
    for row in data["skills"]:
        name = row["id"]
        if not NAME.fullmatch(name) or name == "tessera" or row["path"] != f"skills/{name}" or name in result:
            raise ValueError("Invalid catalog entry")
        result[name] = ROOT / "skills" / name
    return result


def runtime_snapshot(root: pathlib.Path, *, router: bool = False) -> dict[str, bytes]:
    """Match the catalog ZIP runtime layout, excluding development tests."""
    data = snapshot(root)
    if router:
        return {k: v for k, v in data.items() if k in ("SKILL.md", "references/SKILL.en.md")}
    top = {"SKILL.md", "README.md", "README.en.md", "LICENSE.txt", "VERSION",
           "CHANGELOG.md", "CHANGELOG.en.md"}
    return {k: v for k, v in data.items() if k in top or
            re.fullmatch(r"references/[^/]+\.md|scripts/[^/]+\.py", k) or
            (root.name == "design-direction" and re.fullmatch(
                r"assets/ui-workbench/catalog\.json|assets/ui-workbench/components/[a-z0-9-]+\.tsx", k))}


def run(target: pathlib.Path, names: list[str], apply: bool) -> int:
    available = catalog()
    if len(set(names)) != len(names) or any(n not in available for n in names):
        raise ValueError("Unknown or duplicate skill")
    target = pathlib.Path(os.path.abspath(target.expanduser()))
    direct(target)
    sources = {"tessera": ROOT / "tools/integrations/codex/tessera"}
    sources.update((name, available[name]) for name in names)
    plans = []
    blocked = False
    for name, source in sources.items():
        dest = target / name
        direct(dest)
        if dest == source or source in dest.parents:
            raise ValueError("Destination is inside source")
        content = runtime_snapshot(source, router=name == "tessera")
        if dest.exists():
            if dest.is_dir() and snapshot(dest) == content:
                print(f"SKIP {name}")
            else:
                print(f"BLOCKED {name}: existing content differs")
                blocked = True
        else:
            print(f"{'INSTALL' if apply else 'PLAN'} {name}")
            plans.append((dest, content))
    if blocked:
        return 1
    if not apply:
        return 0
    for dest, content in plans:
        direct(target)
        target.mkdir(parents=True, exist_ok=True)
        direct(target)
        dest.mkdir()  # Exclusive creation. Never replace an existing skill.
        for relative, data in content.items():
            path = dest / relative
            direct(path)
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as stream:
                stream.write(data)
        if snapshot(dest) != content:
            raise ValueError(f"Verification failed: {dest}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    location = parser.add_mutually_exclusive_group()
    location.add_argument("--user", action="store_true", help="Install to the Codex user skills directory (default)")
    location.add_argument("--project-root", type=pathlib.Path)
    location.add_argument("--target-root", type=pathlib.Path, help="Explicit skills directory")
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--all", action="store_true")
    selection.add_argument("--router-only", action="store_true", help="Install only the TESSERA routing skill")
    selection.add_argument("--skill", action="append", default=[])
    parser.add_argument("--apply", action="store_true", help="Write new directories")
    args = parser.parse_args()
    try:
        if args.project_root and not args.project_root.is_dir():
            raise ValueError("Project root must exist")
        target = (args.target_root or
                  (args.project_root / ".agents/skills" if args.project_root else
                   pathlib.Path.home() / ".agents/skills"))
        names = [] if args.router_only else (args.skill or list(catalog()))
        return run(target, names, args.apply)
    except (OSError, ValueError, KeyError) as exc:
        print(f"BLOCKED: {exc}. Inspect any newly created directories after a write failure.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
