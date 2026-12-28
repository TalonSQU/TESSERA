#!/usr/bin/env python3
"""Probe Codex app-server discovery in a disposable synthetic repository."""
from __future__ import annotations

import argparse
import contextlib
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
from catalog_index import MAX_INDEX, parse_index
from profile_plan import metadata, ordinary_root, read_file
import stat


class ProbeError(ValueError):
    pass


ROOT = pathlib.Path(__file__).resolve().parents[1]
CLEANUP_DELAYS = (0.1, 0.2, 0.4, 0.8, 1.6, 3.2, 6.4, 8.0, 8.0)


@contextlib.contextmanager
def disposable_directory(*, parent=None, prefix="tessera-discovery-"):
    require((parent is None and prefix == "tessera-discovery-") or
            (parent is not None and prefix == "tessera-hosted-discovery-"), "PROBE_TEMP_SCOPE")
    temporary = tempfile.TemporaryDirectory(prefix=prefix, dir=parent)
    try:
        yield pathlib.Path(temporary.name)
    finally:
        # Windows can retain handles in a Git child after the app-server exits.
        for delay in (*CLEANUP_DELAYS, None):
            try:
                temporary.cleanup()
                break
            except PermissionError:
                if delay is None:
                    raise ProbeError("PROBE_CLEANUP") from None
                time.sleep(delay)


def catalog_skills(repo, source_root=ROOT):
    """Copy only catalog-listed public entry points into a disposable repo."""
    ordinary_root(source_root)
    catalog = source_root / "CATALOG.json"
    skills = source_root / "skills"
    ordinary_root(skills)
    catalog_info = metadata(catalog)
    require(stat.S_ISREG(catalog_info.st_mode) and catalog_info.st_nlink == 1
            and catalog_info.st_size <= MAX_INDEX, "PROBE_SELF_SOURCE")
    rows = parse_index(read_file(catalog, catalog_info))
    sources = {}
    for row in rows:
        name = row["id"]
        folder = skills / name
        path = folder / "SKILL.md"
        ordinary_root(folder)
        info = metadata(path)
        require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1
                and info.st_size <= 128 * 1024, "PROBE_SELF_SOURCE")
        raw = read_file(path, info)
        require(len(raw) <= 128 * 1024 and raw.splitlines()[:2]
                == [b"---", ("name: " + name).encode("ascii")], "PROBE_SELF_SOURCE")
        sources[name] = raw
    expected, digest = {}, hashlib.sha256()
    for name, raw in sources.items():
        folder = repo / ".agents" / "skills" / name
        folder.mkdir(parents=True)
        path = folder / "SKILL.md"
        path.write_bytes(raw)
        expected[name] = path
        digest.update(name.encode("ascii") + b"\0" + hashlib.sha256(raw).digest())
    return expected, digest.hexdigest()


def tessera_skill(repo):
    """Copy the repository's public workflow instructions into the disposable repo."""
    ordinary_root(ROOT / "skills" / "repository-workflow")
    source = ROOT / "skills" / "repository-workflow" / "SKILL.md"
    info = metadata(source)
    require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1
            and info.st_size <= 128 * 1024, "PROBE_SELF_SOURCE")
    raw = read_file(source, info)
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
    return synthetic_at(repo / ".agents" / "skills", name)


def synthetic_at(skills_root, name):
    folder = skills_root / name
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


def observed_user_scope(response, expected):
    """Classify exact user-scope fixture paths, without exposing other entries."""
    require(isinstance(response, dict) and isinstance(response.get("data"), list)
            and len(response["data"]) == 1 and isinstance(response["data"][0], dict),
            "PROBE_RESPONSE")
    rows = response["data"][0].get("skills")
    require(isinstance(rows, list) and all(isinstance(row, dict) for row in rows), "PROBE_RESPONSE")
    found = set()
    for row in rows:
        name = row.get("name")
        if name not in expected or row.get("scope") != "user":
            continue
        require(name not in found and row.get("enabled") is True
                and isinstance(row.get("path"), str)
                and os.path.normcase(os.path.abspath(row["path"])) ==
                os.path.normcase(os.path.abspath(expected[name])), "PROBE_USER_IDENTITY")
        found.add(name)
    return "PASS" if found == set(expected) else "PARTIAL" if found else "NOT_OBSERVED"


class Server:
    def __init__(self, executable, cwd, env):
        self.messages = queue.Queue(maxsize=256)
        try:
            self.process = subprocess.Popen(
                [str(executable), "app-server", "--stdio"], cwd=cwd, env=env,
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                text=True, encoding="utf-8")
        except OSError:
            raise ProbeError("PROBE_PROCESS_START") from None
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
            try:
                self.process.stdout.close()
            except OSError:
                pass

    def send(self, message):
        try:
            self.process.stdin.write(json.dumps(message) + "\n")
            self.process.stdin.flush()
        except (OSError, ValueError):
            raise ProbeError("PROBE_PIPE_WRITE") from None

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
        try:
            try:
                self.process.stdin.close()
            except OSError:
                pass
            try:
                self.process.wait(timeout=8)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait(timeout=8)
        finally:
            self.thread.join(timeout=2)
            # Closing a pipe held by a blocked reader can itself block.
            if not self.thread.is_alive():
                self.process.stdout.close()


def fixture_environment(root):
    home, codex, repo = (root / name for name in ("home", "codex", "repo"))
    for path in (home, codex, repo):
        path.mkdir()
    env = {key: os.environ[key] for key in
           ("PATH", "SystemRoot", "SYSTEMROOT", "COMSPEC", "PATHEXT", "TEMP", "TMP")
           if key in os.environ}
    env.update(HOME=str(home), USERPROFILE=str(home), CODEX_HOME=str(codex),
               LOCALAPPDATA=str(home), APPDATA=str(home), CODEX_DISABLE_TELEMETRY="1",
               GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
    git = shutil.which("git")
    require(git is not None, "PROBE_GIT")
    subprocess.run([git, "init", "-q", str(repo)], env=env, check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30)
    return home, codex, repo, env


def probe_executable(executable):
    executable = pathlib.Path(executable)
    require(executable.is_absolute() and executable.is_file()
            and (os.name != "nt" or executable.suffix.lower() == ".exe"), "PROBE_EXECUTABLE")
    return executable


def probe_user_scope(executable):
    """Observe two disposable user locations without touching the owner profile."""
    executable = probe_executable(executable)
    with disposable_directory() as root:
        home, codex, repo, env = fixture_environment(root)
        agents, control = {}, {}

        def add(index):
            a, c = "tessera-probe-agents-" + index, "tessera-probe-codex-" + index
            agents[a] = synthetic_skill(home, a)
            control[c] = synthetic_at(codex / "skills", c)

        def observe(server, options):
            response = server.request(2, "skills/list", options)
            a, c = observed_user_scope(response, agents), observed_user_scope(response, control)
            require(c == "PASS", "PROBE_USER_CONTROL")
            return {"agents": a, "codex_home": c}

        add("first")
        server = Server(executable, repo, env)
        try:
            server.initialize()
            initial = observe(server, {"cwds": [str(repo)]})
            add("second")
            # Use a distinct request ID after the initial observation.
            response = server.request(3, "skills/list", {"cwds": [str(repo)], "forceReload": True})
            reload = {"agents": observed_user_scope(response, agents),
                      "codex_home": observed_user_scope(response, control)}
            require(reload["codex_home"] == "PASS", "PROBE_USER_CONTROL")
        finally:
            server.close()
        server = Server(executable, repo, env)
        try:
            server.initialize()
            fresh = observe(server, {"cwds": [str(repo)]})
        finally:
            server.close()
    return {"status": "OBSERVED", "scope": "DISPOSABLE_USER_SCOPE_APP_SERVER",
            "initial": initial, "force_reload": reload, "fresh_process": fresh,
            "desktop_discovery": "NOT_VERIFIED", "owner_user_scope": "NOT_VERIFIED",
            "production_apply": False, "exclusive_access": "NOT_VERIFIED"}


def probe(executable, *, self_test=False, catalog_self_test=False):
    require(not (self_test and catalog_self_test), "PROBE_MODE")
    executable = probe_executable(executable)
    with disposable_directory() as root:
        home, codex, repo, env = fixture_environment(root)
        first = {"tessera-probe-first": synthetic_skill(repo, "tessera-probe-first")}
        source_digest = None
        catalog_digest, catalog_count = None, 0
        if self_test:
            path, source_digest = tessera_skill(repo)
            first["repository-workflow"] = path
        if catalog_self_test:
            paths, catalog_digest = catalog_skills(repo)
            catalog_count = len(paths)
            first.update(paths)
        server = Server(executable, repo, env)
        try:
            server.initialize()
            initial_options = {"cwds": [str(repo)]}
            reload_options = {**initial_options, "forceReload": True}
            collision = observed(server.request(2, "skills/list", initial_options), first)
            second = {**first, "tessera-probe-second": synthetic_skill(repo, "tessera-probe-second")}
            collision |= observed(server.request(3, "skills/list", reload_options), second)
        finally:
            server.close()
        server = Server(executable, repo, env)
        try:
            server.initialize()
            collision |= observed(server.request(2, "skills/list", initial_options), second)
        finally:
            server.close()
    return {"status": "PASS", "scope": "DISPOSABLE_REPO_APP_SERVER",
            "initial": "PASS", "force_reload": "PASS", "fresh_process": "PASS",
            "tessera_self_test": "PASS" if self_test else "NOT_RUN",
            "source_skill_sha256": source_digest,
            "catalog_self_test": "PASS" if catalog_self_test else "NOT_RUN",
            "catalog_count": catalog_count, "catalog_skill_digest": catalog_digest,
            "same_name_other_scope": collision,
            "user_scope": "NOT_VERIFIED", "desktop_discovery": "NOT_VERIFIED",
            "exclusive_access": "NOT_VERIFIED", "production_apply": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--codex", required=True, type=pathlib.Path,
                        help="Absolute path to the trusted native Codex CLI executable")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--tessera-self-test", action="store_true",
                        help="Also discover the repository-workflow source in the disposable repo")
    mode.add_argument("--catalog-self-test", action="store_true",
                      help="Discover all catalog entry points in the disposable repo")
    mode.add_argument("--user-scope-self-test", action="store_true",
                      help="Compare disposable .agents and CODEX_HOME user skill locations")
    args = parser.parse_args()
    try:
        result = (probe_user_scope(args.codex) if args.user_scope_self_test else
                  probe(args.codex, self_test=args.tessera_self_test,
                        catalog_self_test=args.catalog_self_test))
        print(json.dumps(result, sort_keys=True))
    except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError) as exc:
        code = str(exc) if isinstance(exc, ProbeError) else "PROBE_RUNTIME"
        print("BLOCKED: " + code, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
