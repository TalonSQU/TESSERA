#!/usr/bin/env python3
"""Probe Codex app-server discovery in a disposable synthetic repository."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import pathlib
import queue
import shutil
import subprocess
import sys
import tempfile
import threading
import time


class ProbeError(ValueError):
    pass


ROOT = pathlib.Path(__file__).resolve().parents[1]


def tessera_skill(repo):
    """Copy the repository's public workflow instructions into the disposable repo."""
    source = ROOT / "skills" / "repository-workflow" / "SKILL.md"
    require(source.is_file() and not source.is_symlink(), "PROBE_SELF_SOURCE")
    with source.open("rb") as stream:
        raw = stream.read(128 * 1024 + 1)
    require(len(raw) <= 128 * 1024 and raw.splitlines()[:2] ==
            [b"---", b"name: repository-workflow"], "PROBE_SELF_SOURCE")
    folder = repo / ".agents" / "skills" / "repository-workflow"
    folder.mkdir(parents=True)
    path = folder / "SKILL.md"
    path.write_bytes(raw)
    return path, hashlib.sha256(raw).hexdigest()


def require(condition, code):
    if not condition:
        raise ProbeError(code)


def synthetic_skill(repo, name):
    folder = repo / ".agents" / "skills" / name
    folder.mkdir(parents=True)
    (folder / "SKILL.md").write_text(
        f"---\nname: {name}\ndescription: Synthetic discovery probe {name}\n---\n\n# Probe\n",
        encoding="utf-8")
    return folder / "SKILL.md"


def observed(response, expected):
    """Require exact repo paths and report same-name entries in other scopes."""
    require(isinstance(response, dict) and isinstance(response.get("data"), list)
            and len(response["data"]) == 1 and isinstance(response["data"][0], dict),
            "PROBE_RESPONSE")
    rows = response["data"][0].get("skills")
    require(isinstance(rows, list), "PROBE_RESPONSE")
    result, other_scope = {}, False
    for row in rows:
        require(isinstance(row, dict), "PROBE_RESPONSE")
        name = row.get("name")
        if name not in expected:
            continue
        if row.get("scope") != "repo":
            other_scope = True
            continue
        require(name not in result and row.get("enabled") is True
                and row.get("scope") == "repo" and isinstance(row.get("path"), str)
                and os.path.normcase(os.path.abspath(row["path"])) ==
                os.path.normcase(os.path.abspath(expected[name])), "PROBE_SKILL_IDENTITY")
        result[name] = True
    require(set(result) == set(expected), "PROBE_SKILLS_MISSING")
    return other_scope


class Server:
    def __init__(self, executable, cwd, env):
        self.messages = queue.Queue(maxsize=256)
        self.process = subprocess.Popen(
            [str(executable), "app-server", "--stdio"], cwd=cwd, env=env,
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            text=True, encoding="utf-8")
        self.thread = threading.Thread(target=self.read, daemon=True)
        self.thread.start()

    def read(self):
        try:
            while line := self.process.stdout.readline(1024 * 1024 + 1):
                require(len(line) <= 1024 * 1024, "PROBE_RESPONSE_LIMIT")
                if not line.strip() or (line.strip().startswith("Active code page: ")
                                        and line.strip().removeprefix("Active code page: ").isdigit()):
                    continue
                self.messages.put_nowait(json.loads(line))
        except (ValueError, queue.Full, OSError):
            pass
        finally:
            try:
                self.messages.put_nowait(None)
            except queue.Full:
                pass

    def send(self, message):
        self.process.stdin.write(json.dumps(message) + "\n")
        self.process.stdin.flush()

    def request(self, number, method, params):
        self.send({"id": number, "method": method, "params": params})
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            try:
                message = self.messages.get(timeout=max(0.01, deadline - time.monotonic()))
            except queue.Empty:
                break
            require(isinstance(message, dict), "PROBE_RESPONSE")
            if message.get("id") == number:
                require("result" in message and "error" not in message, "PROBE_RPC")
                return message["result"]
        raise ProbeError("PROBE_TIMEOUT")

    def initialize(self):
        self.request(1, "initialize", {"clientInfo": {"name": "tessera-discovery-probe",
                                                      "version": "0.1.0"}})
        self.send({"method": "initialized"})

    def close(self):
        self.process.stdin.close()
        try:
            self.process.wait(timeout=8)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait(timeout=8)
        self.thread.join(timeout=2)
        self.process.stdout.close()


def probe(executable, *, self_test=False):
    executable = pathlib.Path(executable)
    require(executable.is_absolute() and executable.is_file()
            and (os.name != "nt" or executable.suffix.lower() == ".exe"), "PROBE_EXECUTABLE")
    git = shutil.which("git")
    require(git is not None, "PROBE_GIT")
    with tempfile.TemporaryDirectory(prefix="tessera-discovery-") as tmp:
        root = pathlib.Path(tmp)
        home, codex, repo = (root / name for name in ("home", "codex", "repo"))
        for path in (home, codex, repo):
            path.mkdir()
        env = {key: os.environ[key] for key in
               ("PATH", "SystemRoot", "SYSTEMROOT", "COMSPEC", "PATHEXT", "TEMP", "TMP")
               if key in os.environ}
        env.update(HOME=str(home), USERPROFILE=str(home), CODEX_HOME=str(codex),
                   LOCALAPPDATA=str(home), APPDATA=str(home), CODEX_DISABLE_TELEMETRY="1",
                   GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
        subprocess.run([git, "init", "-q", str(repo)], env=env, check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30)
        first = {"tessera-probe-first": synthetic_skill(repo, "tessera-probe-first")}
        source_digest = None
        if self_test:
            path, source_digest = tessera_skill(repo)
            first["repository-workflow"] = path
        server = Server(executable, repo, env)
        try:
            server.initialize()
            options = {"cwds": [str(repo)], "forceReload": True}
            collision = observed(server.request(2, "skills/list", options), first)
            second = {**first, "tessera-probe-second": synthetic_skill(repo, "tessera-probe-second")}
            collision |= observed(server.request(3, "skills/list", options), second)
        finally:
            server.close()
        server = Server(executable, repo, env)
        try:
            server.initialize()
            collision |= observed(server.request(2, "skills/list", options), second)
        finally:
            server.close()
    return {"status": "PASS", "scope": "DISPOSABLE_REPO_APP_SERVER",
            "initial": "PASS", "force_reload": "PASS", "fresh_process": "PASS",
            "tessera_self_test": "PASS" if self_test else "NOT_RUN",
            "source_skill_sha256": source_digest,
            "same_name_other_scope": collision,
            "user_scope": "NOT_VERIFIED", "desktop_discovery": "NOT_VERIFIED",
            "exclusive_access": "NOT_VERIFIED", "production_apply": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--codex", required=True, type=pathlib.Path,
                        help="Absolute path to the trusted native Codex CLI executable")
    parser.add_argument("--tessera-self-test", action="store_true",
                        help="Also discover the repository-workflow source in the disposable repo")
    args = parser.parse_args()
    try:
        print(json.dumps(probe(args.codex, self_test=args.tessera_self_test), sort_keys=True))
    except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError) as exc:
        code = str(exc) if isinstance(exc, ProbeError) else "PROBE_RUNTIME"
        print("BLOCKED: " + code, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
