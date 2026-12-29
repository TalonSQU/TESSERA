#!/usr/bin/env python3
"""Validate copied skill entry points with an explicitly selected Claude CLI."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile

from catalog_index import MAX_INDEX, parse_index
from profile_plan import metadata, ordinary_root, read_file


class ProbeError(ValueError):
    pass


def require(condition, reason):
    if not condition:
        raise ProbeError(reason)


def validate(executable, directory, env, cwd):
    result = subprocess.run([str(executable), "plugin", "validate", "--strict", "--json", str(directory)],
                            cwd=cwd, env=env, capture_output=True, timeout=30, check=False)
    require(len(result.stdout) <= 1024 * 1024, "CLAUDE_OUTPUT_LIMIT")
    try:
        report = json.loads(result.stdout)
    except (ValueError, UnicodeError):
        raise ProbeError("CLAUDE_RESPONSE_INVALID") from None
    require(isinstance(report, dict) and type(report.get("success")) is bool
            and isinstance(report.get("contents"), list), "CLAUDE_RESPONSE_INVALID")
    return result.returncode, report


def probe(root, executable, check=validate):
    root, executable = Path(root), Path(executable)
    ordinary_root(root)
    require(executable.is_absolute() and executable.is_file(), "CLAUDE_EXECUTABLE_INVALID")
    catalog = root / "CATALOG.json"
    info = metadata(catalog)
    require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_size <= MAX_INDEX,
            "CLAUDE_CATALOG_INVALID")
    rows = parse_index(read_file(catalog, info))
    require(0 < len(rows) <= 128, "CLAUDE_CATALOG_LIMIT")
    digest, passed, rejected = hashlib.sha256(), 0, 0
    with tempfile.TemporaryDirectory(prefix="tessera-claude-check-") as temporary:
        temp = Path(temporary)
        home = temp / "home"
        home.mkdir()
        env = {k: os.environ[k] for k in ("PATH", "SystemRoot", "SYSTEMROOT", "COMSPEC",
                                         "PATHEXT", "TEMP", "TMP") if k in os.environ}
        env.update(HOME=str(home), USERPROFILE=str(home), APPDATA=str(home), LOCALAPPDATA=str(home),
                   CLAUDE_CONFIG_DIR=str(home / "claude"), DISABLE_AUTOUPDATER="1",
                   CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC="1")
        for row in rows:
            name = row["id"]
            folder = root / row["path"]
            ordinary_root(root / "skills")
            ordinary_root(folder)
            source = folder / "SKILL.md"
            info = metadata(source)
            require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1
                    and info.st_size <= 128 * 1024, "CLAUDE_SKILL_INVALID")
            raw = read_file(source, info)
            digest.update(name.encode("ascii") + b"\0" + hashlib.sha256(raw).digest())
            directory = temp / name / "skills"
            target = directory / name / "SKILL.md"
            target.parent.mkdir(parents=True)
            target.write_bytes(raw)
            code, report = check(executable, directory, env, temp)
            require(code == 0 and report["success"], "CLAUDE_VALIDATION_FAILED")
            passed += 1
            target.write_text("---\nname: invalid-name\n---\n", encoding="utf-8")
            code, report = check(executable, directory, env, temp)
            require(code != 0 and not report["success"] and report["contents"],
                    "CLAUDE_NEGATIVE_CONTROL_FAILED")
            rejected += 1
    return {"status": "PASS", "skills": len(rows), "valid": passed, "negative_controls": rejected,
            "skill_digest": digest.hexdigest(), "activation": "NOT_VERIFIED",
            "installation": "NOT_RUN", "authorization_granted": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--claude", type=Path, required=True, help="Absolute path to trusted Claude executable")
    args = parser.parse_args()
    try:
        print(json.dumps(probe(args.repo, args.claude), sort_keys=True))
        return 0
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        reason = str(exc) if isinstance(exc, ProbeError) else "CLAUDE_PROBE_UNAVAILABLE"
        print(json.dumps({"status": "BLOCKED", "reason": reason}), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
