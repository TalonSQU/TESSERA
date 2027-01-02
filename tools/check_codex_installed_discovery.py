#!/usr/bin/env python3
"""Opt-in observation of installed TESSERA user-scope discovery in Codex."""
import argparse
import hashlib
import json
import pathlib
import re
import subprocess
import sys

from catalog_index import parse_index
from check_codex_discovery_pilot import (
    ROOT, ProbeError, Server, disposable_directory, fixture_environment,
    observed_user_scope, probe_executable, require,
)


def classify(response, expected):
    found, missing = [], []
    for name in sorted(expected):
        status = observed_user_scope(response, {name: expected[name]})
        (found if status == "PASS" else missing).append(name)
    return {"found": found, "missing": missing}


def check(executable, expected_sha256, home, names):
    executable = probe_executable(executable)
    require(isinstance(expected_sha256, str) and re.fullmatch(r"[0-9a-f]{64}", expected_sha256),
            "PROBE_EXECUTABLE_HASH")
    digest = hashlib.sha256()
    with executable.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    require(digest.hexdigest() == expected_sha256, "PROBE_EXECUTABLE_HASH")
    require(home.is_absolute() and home.is_dir(), "PROBE_USER_HOME")
    require(isinstance(names, list) and names and len(names) == len(set(names))
            and all(isinstance(n, str) and re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", n)
                    for n in names), "PROBE_NAMES")
    expected = {name: home / ".agents" / "skills" / name / "SKILL.md" for name in names}
    with disposable_directory() as folder:
        _, _, repo, env = fixture_environment(folder)
        # Codex needs the real home to discover .agents/skills. CODEX_HOME and
        # application-data directories remain temporary. This is not OS isolation.
        env.update(HOME=str(home), USERPROFILE=str(home))
        server = Server(executable, repo, env)
        try:
            server.initialize()
            initial = classify(server.request(2, "skills/list", {"cwds": [str(repo)]}), expected)
            reload = classify(server.request(3, "skills/list",
                              {"cwds": [str(repo)], "forceReload": True}), expected)
        finally:
            server.close()
        server = Server(executable, repo, env)
        try:
            server.initialize()
            fresh = classify(server.request(2, "skills/list", {"cwds": [str(repo)]}), expected)
        finally:
            server.close()
    return {"scope": "USER_AGENTS_SKILLS_OBSERVATION", "codex_sha256": expected_sha256,
            "initial": initial, "force_reload": reload, "fresh_process": fresh,
            "skill_execution": "NOT_VERIFIED", "desktop_activation": "NOT_VERIFIED",
            "release_byte_equivalence": "NOT_VERIFIED", "os_isolation": "NOT_VERIFIED",
            "production_apply": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--codex", required=True, type=pathlib.Path)
    parser.add_argument("--codex-sha256", required=True, help="Independently verified executable SHA-256")
    parser.add_argument("--allow-user-scope", required=True, action="store_true",
                        help="Authorize read-only discovery of the current user's global skill names")
    args = parser.parse_args()
    try:
        names = [row["id"] for row in parse_index((ROOT / "CATALOG.json").read_bytes())] + ["tessera"]
        result = check(args.codex, args.codex_sha256, pathlib.Path.home(), names)
        print(json.dumps(result, sort_keys=True))
        return 0 if all(not result[phase]["missing"] for phase in
                        ("initial", "force_reload", "fresh_process")) else 1
    except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError) as exc:
        code = str(exc) if isinstance(exc, ProbeError) else "PROBE_RUNTIME"
        print("BLOCKED: " + code, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
