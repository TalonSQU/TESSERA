#!/usr/bin/env python3
"""Opt-in hosted Windows gh install to Codex app-server discovery probe.

No prompts, model requests, owner profile changes or publication are performed.
Only the hosted runner is an isolation boundary. Environment redirection alone
does not establish that boundary on a developer machine.
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import os
import pathlib
import re
import stat
import subprocess
import sys
import tarfile
import time
import zipfile

from catalog_index import REPO, gh_transport, resolve
from catalog_raw import prepare
from check_codex_discovery_pilot import (Server, disposable_directory, fixture_environment, observed_user_scope,
                                         synthetic_at)
from check_official_catalog_pins import (QUALITY_CATALOG, QUALITY_CATALOG_COMMIT,
                                        QUALITY_CATALOG_TAG, UPDATED, encoded, quality_pin,
                                        verify_lock, windows_fixture_env, windows_runner_temp)
from check_official_local_install import VERSION, run_command
from gh_stage import verify
from profile_plan import ordinary_root

CODEX_VERSION = "0.180.0-alpha.5.1"
CODEX_ARCHIVE_SHA256 = "11bf48eac730f1aea1b4d6f32834492ea61cd7d05c4d0be763fa844d8e573c03"
GH_ARCHIVE_SHA256 = "13a7ffb0aee8d0a172a6749916dd6d7b6b5013d4c3b08ef0533c6be769f61425"
MAX_ARCHIVE = 1024 * 1024 * 1024
MAX_EXECUTABLE = 512 * 1024 * 1024
MAX_PACKAGE = 1024 * 1024 * 1024
RESERVED = re.compile(r"^(con|prn|aux|nul|com[1-9]|lpt[1-9])(?:\.|$)", re.IGNORECASE)
FOUR_SKILLS = ("microversion-release", "project-audit", "project-cleanup", "repository-workflow")


class HostedProbeError(ValueError):
    pass


FAILURE_CODES = frozenset({
    "HOSTED_ARCHIVE", "HOSTED_ARCHIVE_HASH", "HOSTED_ARCHIVE_LIMIT", "HOSTED_ARCHIVE_MEMBER",
    "HOSTED_READ_TOKEN", "HOSTED_ENV", "HOSTED_GH_VERSION", "HOSTED_CODEX_VERSION",
    "HOSTED_CATALOG", "HOSTED_RAW", "HOSTED_GH_INSTALL", "HOSTED_LOCK", "HOSTED_TREE",
    "HOSTED_DISCOVERY", "HOSTED_CONTROL", "HOSTED_INSTALL_CHANGED",
    "HOSTED_RUNNER", "HOSTED_TEMP", "HOSTED_CLEANUP", "HOSTED_CODEX_ARCHIVE",
    "HOSTED_GH_ARCHIVE", "HOSTED_FIXTURE", "HOSTED_GH_VERSION_TIMEOUT",
    "HOSTED_CODEX_VERSION_TIMEOUT", "HOSTED_GH_INSTALL_TIMEOUT",
})


def require(condition, code):
    if not condition:
        raise HostedProbeError(code)


def checked(code, function, *args, **kwargs):
    try:
        return function(*args, **kwargs)
    except Exception as exc:
        if isinstance(exc, HostedProbeError) and str(exc) in FAILURE_CODES:
            raise
        if (code in ("HOSTED_GH_VERSION", "HOSTED_CODEX_VERSION", "HOSTED_GH_INSTALL")
                and (isinstance(exc, subprocess.TimeoutExpired)
                     or isinstance(exc.__cause__, subprocess.TimeoutExpired))):
            raise HostedProbeError(code + "_TIMEOUT") from None
        raise HostedProbeError(code) from None


@contextlib.contextmanager
def hosted_directory(parent):
    """Keep the original probe failure if cleanup also fails."""
    failure = None
    entered = False
    try:
        with disposable_directory(prefix="tessera-hosted-discovery-", parent=parent) as root:
            entered = True
            try:
                yield root
            except Exception as exc:
                failure = exc
                raise
    except Exception:
        if failure is not None:
            raise failure from None
        raise HostedProbeError("HOSTED_CLEANUP" if entered else "HOSTED_TEMP") from None


def verify_archive(archive, expected_sha):
    require(archive.is_file() and not archive.is_symlink()
            and 0 < archive.stat().st_size <= MAX_ARCHIVE, "HOSTED_ARCHIVE")
    digest = hashlib.sha256()
    with archive.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    require(digest.hexdigest() == expected_sha, "HOSTED_ARCHIVE_HASH")


def extract_codex(archive, destination, expected_sha=CODEX_ARCHIVE_SHA256):
    """Verify and safely restore the official package layout in a new directory."""
    verify_archive(archive, expected_sha)
    with tarfile.open(archive, "r:gz") as tar:
        entries, names, size = [], set(), 0
        for count, item in enumerate(tar, 1):
            require(count <= 10000, "HOSTED_ARCHIVE_LIMIT")
            parts = item.name.split("/")
            require(all(re.fullmatch(r"[A-Za-z0-9._-]+", p) and p not in (".", "..")
                        and not p.endswith(".") and not RESERVED.match(p) for p in parts)
                    and (item.isfile() or item.isdir()) and 0 <= item.size <= MAX_EXECUTABLE,
                    "HOSTED_ARCHIVE_MEMBER")
            name = "/".join(parts).casefold()
            require(name not in names, "HOSTED_ARCHIVE_MEMBER")
            names.add(name)
            size += item.size
            require(size <= MAX_PACKAGE, "HOSTED_ARCHIVE_LIMIT")
            entries.append((item, parts))
        require(any(item.isfile() and parts == ["bin", "codex.exe"] and item.size > 0
                    for item, parts in entries), "HOSTED_ARCHIVE_MEMBER")
        destination.mkdir()
        for item, parts in entries:
            target = destination.joinpath(*parts)
            if item.isdir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            source = tar.extractfile(item)
            require(source is not None, "HOSTED_ARCHIVE_MEMBER")
            with source, target.open("xb") as output:
                remaining = item.size
                while remaining:
                    chunk = source.read(min(1024 * 1024, remaining))
                    require(bool(chunk), "HOSTED_ARCHIVE_MEMBER")
                    output.write(chunk)
                    remaining -= len(chunk)
    return destination / "bin" / "codex.exe"


def extract_gh(archive, destination, expected_sha=GH_ARCHIVE_SHA256):
    verify_archive(archive, expected_sha)
    with zipfile.ZipFile(archive) as zip_file:
        entries = zip_file.infolist()
        require(len(entries) <= 10000, "HOSTED_ARCHIVE_LIMIT")
        matches = [entry for entry in entries if
                   pathlib.PurePosixPath(entry.filename).parts[-2:] == ("bin", "gh.exe")]
        require(len(matches) == 1, "HOSTED_ARCHIVE_MEMBER")
        entry = matches[0]
        parts = pathlib.PurePosixPath(entry.filename).parts
        require(not entry.filename.startswith("/") and ".." not in parts
                and "\\" not in entry.filename and ":" not in entry.filename
                and not entry.is_dir() and not stat.S_ISLNK(entry.external_attr >> 16)
                and 0 < entry.file_size <= MAX_EXECUTABLE, "HOSTED_ARCHIVE_MEMBER")
        with zip_file.open(entry) as source, destination.open("xb") as output:
            remaining = entry.file_size
            while remaining:
                chunk = source.read(min(1024 * 1024, remaining))
                require(bool(chunk), "HOSTED_ARCHIVE_MEMBER")
                output.write(chunk)
                remaining -= len(chunk)
    return destination


def discovery_evidence(response, name, expected_path):
    """Return only fixed categories for matching names, never paths or raw server text."""
    require(isinstance(response, dict) and isinstance(response.get("data"), list)
            and len(response["data"]) == 1 and isinstance(response["data"][0], dict),
            "HOSTED_DISCOVERY")
    rows = response["data"][0].get("skills")
    require(isinstance(rows, list) and all(isinstance(row, dict) for row in rows), "HOSTED_DISCOVERY")
    evidence = set()
    for row in rows:
        if row.get("name") != name:
            continue
        scope = row.get("scope")
        scope = scope.upper() if scope in ("user", "repo", "system", "admin") else "OTHER"
        path = row.get("path")
        relation = "UNKNOWN"
        if isinstance(path, str) and os.path.isabs(path):
            relation = ("EXPECTED" if os.path.normcase(os.path.abspath(path)) ==
                        os.path.normcase(os.path.abspath(expected_path)) else "OTHER")
        enabled = row.get("enabled")
        state = "ENABLED" if enabled is True else "DISABLED" if enabled is False else "UNKNOWN"
        evidence.add(f"{scope}:{relation}:{state}")
    return sorted(evidence)


def observe_install(executable, repo, env, skill_path, control_path):
    skill = {UPDATED: skill_path}
    control = {"tessera-hosted-control": control_path}

    def observe(server, request_id, reload=False):
        options = {"cwds": [str(repo)]}
        if reload:
            options["forceReload"] = True
        response = server.request(request_id, "skills/list", options)
        status = observed_user_scope(response, skill)
        require(observed_user_scope(response, control) == "PASS", "HOSTED_CONTROL")
        return status, discovery_evidence(response, UPDATED, skill_path)

    results = {}
    for fresh in (False, True):
        server = Server(executable, repo, env)
        try:
            server.initialize()
            if fresh:
                results["fresh_process"] = observe(server, 2)
            else:
                results["initial"] = observe(server, 2)
                results["force_reload"] = observe(server, 3, True)
        except BaseException:
            try:
                server.close()
            except Exception:
                pass  # Preserve the original observation failure.
            raise
        else:
            server.close()
    return results


def observe_four(executable, repo, env, expected, control_path):
    """Observe every selected exact user path across reload and a fresh process."""
    require(bool(expected) and "tessera-hosted-control" not in expected, "HOSTED_CONTROL")
    control = {"tessera-hosted-control": control_path}

    def observe(server, request_id, reload=False):
        options = {"cwds": [str(repo)]}
        if reload:
            options["forceReload"] = True
        response = server.request(request_id, "skills/list", options)
        require(observed_user_scope(response, control) == "PASS", "HOSTED_CONTROL")
        status = observed_user_scope(response, expected)
        return {"status": status, "skills": {
            name: discovery_evidence(response, name, path) for name, path in expected.items()}}

    results = {}
    for fresh in (False, True):
        server = Server(executable, repo, env)
        try:
            server.initialize()
            if fresh:
                results["fresh_process"] = observe(server, 2)
            else:
                results["initial"] = observe(server, 2)
                results["force_reload"] = observe(server, 3, True)
        except BaseException:
            try:
                server.close()
            except Exception:
                pass
            raise
        else:
            server.close()
    return results


def probe_four(codex, gh, home, codex_home, repo, codex_env, gh_env, raw, resolution):
    """Install exact selected pins only in a hosted disposable fixture."""
    parent = windows_runner_temp()
    home, codex_home, repo, raw = map(ordinary_root, (home, codex_home, repo, raw))
    fixture = ordinary_root(home.parent)
    hosted = ordinary_root(fixture.parent)
    require(hosted.parent == parent and hosted.name.startswith("tessera-hosted-discovery-")
            and all(p.parent == fixture for p in (codex_home, repo, raw))
            and (home.name, codex_home.name, repo.name, raw.name) == ("home", "codex", "repo", "raw")
            and pathlib.Path(codex).resolve().is_relative_to(hosted)
            and pathlib.Path(gh).resolve().is_relative_to(hosted)
            and codex_env.get("CODEX_HOME") == str(codex_home)
            and codex_env.get("USERPROFILE") == gh_env.get("USERPROFILE") == str(home)
            and not any(k in codex_env for k in ("GH_TOKEN", "GITHUB_TOKEN")), "HOSTED_ENV")
    rows = resolution["skills"]
    require(resolution["catalog_ref"] == "refs/tags/v" + QUALITY_CATALOG
            and resolution["catalog_commit"] == QUALITY_CATALOG_COMMIT
            and resolution["catalog_tag_object"] == QUALITY_CATALOG_TAG
            and resolution["selection"] == "EXPLICIT"
            and len(rows) == len(FOUR_SKILLS)
            and {r["id"] for r in rows} == set(FOUR_SKILLS)
            and all(r["path"] == "skills/" + r["id"]
                    and r["ref"] == "refs/tags/" + r["id"] + "/v" + r["version"]
                    for r in rows), "HOSTED_CATALOG")
    stage = codex_home / "skills"
    metrics = {}
    start = time.perf_counter_ns()
    for row in rows:
        result = checked("HOSTED_GH_INSTALL", run_command, subprocess.run,
                         [str(gh), "skill", "install", REPO, row["path"], "--pin", row["ref"],
                          "--dir", str(stage)], cwd=home, env=gh_env)
        require(result.returncode == 0, "HOSTED_GH_INSTALL")
    metrics["install_ms"] = (time.perf_counter_ns() - start) // 1_000_000
    lock = home / ".agents" / ".skill-lock.json"
    checked("HOSTED_LOCK", verify_lock, lock, resolution)
    before_lock = checked("HOSTED_LOCK", lock.read_bytes)
    before = checked("HOSTED_TREE", verify, raw, stage, encoded(resolution), require_repo_id=True)
    control = checked("HOSTED_CONTROL", synthetic_at, stage, "tessera-hosted-control")
    expected = {r["id"]: stage / r["id"] / "SKILL.md" for r in rows}
    observations = timed(metrics, "discovery_ms", checked, "HOSTED_DISCOVERY", observe_four,
                         codex, repo, codex_env, expected, control)
    require(set(observations) == {"initial", "force_reload", "fresh_process"}, "HOSTED_DISCOVERY")
    require(checked("HOSTED_TREE", verify, raw, stage, encoded(resolution), require_repo_id=True) == before
            and checked("HOSTED_LOCK", lock.read_bytes) == before_lock, "HOSTED_INSTALL_CHANGED")
    checked("HOSTED_LOCK", verify_lock, lock, resolution)
    return {"status": "PASS" if all(r["status"] == "PASS" for r in observations.values()) else "PARTIAL",
            "observations": observations, "metrics": metrics,
            "catalog": {"ref": resolution["catalog_ref"], "commit": resolution["catalog_commit"],
                        "tag_object": resolution["catalog_tag_object"]},
            "pins": [{k: row[k] for k in ("id", "version", "ref", "commit", "tree", "tag_object")}
                     for row in rows],
            "gh_install_invocations": len(rows), "github_http_requests": "NOT_MEASURED",
            "desktop_discovery": "NOT_VERIFIED", "production_apply": False}


def timed(metrics, name, function, *args, **kwargs):
    """Measure elapsed wall time without recording arguments or raw output."""
    start = time.perf_counter_ns()
    result = function(*args, **kwargs)
    metrics[name] = (time.perf_counter_ns() - start) // 1_000_000
    return result


def probe_arm(codex, gh, home, codex_home, repo, codex_env, gh_env, raw, resolution, row, *, placement):
    """Install and verify one placement in its own disposable home."""
    require(placement in ("DEFAULT", "CODEX_HOME"), "HOSTED_ENV")
    start = time.perf_counter_ns()
    metrics = {}
    stage = home / ".agents" / "skills" if placement == "DEFAULT" else codex_home / "skills"
    result = timed(metrics, "install_ms", checked, "HOSTED_GH_INSTALL", run_command, subprocess.run,
                   [str(gh), "skill", "install", REPO, row["path"], "--pin", row["ref"],
                    "--dir", str(stage)], cwd=home, env=gh_env)
    require(result.returncode == 0, "HOSTED_GH_INSTALL")
    # gh v2.106.1 records the lock under os.UserHomeDir() even with --dir.
    lock = home / ".agents" / ".skill-lock.json"
    verify_start = time.perf_counter_ns()
    checked("HOSTED_LOCK", verify_lock, lock, resolution)
    before = checked("HOSTED_TREE", verify, raw, stage, encoded(resolution), require_repo_id=True)
    lock_bytes = checked("HOSTED_LOCK", lock.read_bytes)
    control = checked("HOSTED_CONTROL", synthetic_at, codex_home / "skills", "tessera-hosted-control")
    metrics["prepare_check_ms"] = (time.perf_counter_ns() - verify_start) // 1_000_000
    observations = timed(metrics, "discovery_ms", checked, "HOSTED_DISCOVERY", observe_install,
                         codex, repo, codex_env, stage / UPDATED / "SKILL.md", control)
    verify_start = time.perf_counter_ns()
    require(checked("HOSTED_TREE", verify, raw, stage, encoded(resolution), require_repo_id=True) == before
            and checked("HOSTED_LOCK", lock.read_bytes) == lock_bytes, "HOSTED_INSTALL_CHANGED")
    checked("HOSTED_LOCK", verify_lock, lock, resolution)
    metrics["final_check_ms"] = (time.perf_counter_ns() - verify_start) // 1_000_000
    metrics["total_ms"] = (time.perf_counter_ns() - start) // 1_000_000
    # These are process/protocol counts, not GitHub HTTP request counts.
    metrics["gh_install_invocations"] = 1
    metrics["skills_list_requests"] = len(observations)
    metrics["github_http_requests"] = "NOT_MEASURED"
    return {"observations": observations, "metrics": metrics}


def arm_report(arm):
    observations = arm["observations"]
    return {"observations": {phase: result[0] for phase, result in observations.items()},
            "discovery_evidence": {phase: result[1] for phase, result in observations.items()},
            "metrics": arm["metrics"]}


def source_request_metrics(resolution, raw_proof):
    """Count our gh API invocations, excluding native gh install traffic."""
    counts = (resolution.get("api_calls"), raw_proof.get("download_api_calls"))
    require(all(type(n) is int and n > 0 for n in counts), "HOSTED_SOURCE_COUNTS")
    return {"resolver_gh_api_invocations": counts[0],
            "raw_gh_api_invocations": counts[1],
            "total_gh_api_invocations": sum(counts),
            "native_install_http_requests": "NOT_MEASURED"}


def run(archive, gh_archive, token, *, four_skills=False):
    parent = checked("HOSTED_RUNNER", windows_runner_temp)
    require(isinstance(token, str) and bool(token.strip()), "HOSTED_READ_TOKEN")
    with hosted_directory(parent) as root:
        codex = checked("HOSTED_CODEX_ARCHIVE", extract_codex, archive, root / "codex-package")
        gh = checked("HOSTED_GH_ARCHIVE", extract_gh, gh_archive, root / "gh.exe")
        home, _, repo, codex_env = checked("HOSTED_FIXTURE", fixture_environment, root)
        checked("HOSTED_FIXTURE", windows_fixture_env, codex_env, home)
        config = root / "gh-config"
        checked("HOSTED_FIXTURE", config.mkdir)
        gh_env = dict(codex_env, GH_CONFIG_DIR=str(config), GH_TOKEN=token,
                      GH_PROMPT_DISABLED="1", GH_NO_UPDATE_NOTIFIER="1", GH_TELEMETRY="off",
                      GIT_TERMINAL_PROMPT="0", NO_COLOR="1")
        require(not any(k in codex_env for k in ("GH_TOKEN", "GITHUB_TOKEN")), "HOSTED_ENV")
        version = checked("HOSTED_GH_VERSION", run_command, subprocess.run,
                          [str(gh), "version"], cwd=home, env=gh_env)
        require(version.returncode == 0 and bool(re.match(
            r"^gh version " + re.escape(VERSION) + r" \(", version.stdout)), "HOSTED_GH_VERSION")
        codex_version = checked("HOSTED_CODEX_VERSION", run_command, subprocess.run,
                               [str(codex), "--version"], cwd=repo, env=codex_env)
        require(codex_version.returncode == 0 and codex_version.stdout.strip() ==
                "codex-cli " + CODEX_VERSION, "HOSTED_CODEX_VERSION")
        get = checked("HOSTED_CATALOG", gh_transport, gh, env=gh_env, cwd=home)
        resolution = checked("HOSTED_CATALOG", resolve, get, QUALITY_CATALOG,
                             skills=(UPDATED,), operation="install")
        row = checked("HOSTED_CATALOG", quality_pin, resolution)
        raw = root / "raw"
        raw_proof = checked("HOSTED_RAW", prepare, get, resolution, raw)
        source_metrics = source_request_metrics(resolution, raw_proof)
        observations = probe_arm(codex, gh, home, pathlib.Path(codex_env["CODEX_HOME"]), repo,
                                 codex_env, gh_env, raw, resolution, row, placement="DEFAULT")
        explicit_root = root / "explicit"
        checked("HOSTED_FIXTURE", explicit_root.mkdir)
        home2, codex2, repo2, env2 = checked("HOSTED_FIXTURE", fixture_environment, explicit_root)
        checked("HOSTED_FIXTURE", windows_fixture_env, env2, home2)
        config2 = explicit_root / "gh-config"
        checked("HOSTED_FIXTURE", config2.mkdir)
        gh_env2 = dict(env2, GH_CONFIG_DIR=str(config2), GH_TOKEN=token,
                       GH_PROMPT_DISABLED="1", GH_NO_UPDATE_NOTIFIER="1", GH_TELEMETRY="off",
                       GIT_TERMINAL_PROMPT="0", NO_COLOR="1")
        require(not any(k in env2 for k in ("GH_TOKEN", "GITHUB_TOKEN")), "HOSTED_ENV")
        explicit = probe_arm(codex, gh, home2, codex2, repo2, env2, gh_env2, raw, resolution, row,
                             placement="CODEX_HOME")
        four = None
        if four_skills:
            four_root = root / "four"
            checked("HOSTED_FIXTURE", four_root.mkdir)
            home3, codex3, repo3, env3 = checked("HOSTED_FIXTURE", fixture_environment, four_root)
            checked("HOSTED_FIXTURE", windows_fixture_env, env3, home3)
            config3 = four_root / "gh-config"
            checked("HOSTED_FIXTURE", config3.mkdir)
            gh_env3 = dict(env3, GH_CONFIG_DIR=str(config3), GH_TOKEN=token,
                           GH_PROMPT_DISABLED="1", GH_NO_UPDATE_NOTIFIER="1", GH_TELEMETRY="off",
                           GIT_TERMINAL_PROMPT="0", NO_COLOR="1")
            require(not any(k in env3 for k in ("GH_TOKEN", "GITHUB_TOKEN")), "HOSTED_ENV")
            four_resolution = checked("HOSTED_CATALOG", resolve, get, QUALITY_CATALOG,
                                      skills=FOUR_SKILLS, operation="install")
            four_raw = four_root / "raw"
            four_raw_proof = checked("HOSTED_RAW", prepare, get, four_resolution, four_raw)
            four = checked("HOSTED_DISCOVERY", probe_four, codex, gh, home3, codex3, repo3,
                           env3, gh_env3, four_raw, four_resolution)
            four["source_metrics"] = source_request_metrics(four_resolution, four_raw_proof)
        return {"status": "OBSERVED", "scope": "HOSTED_DISPOSABLE_GH_TO_CODEX_APP_SERVER",
                "codex_version": CODEX_VERSION, "codex_archive_sha256": CODEX_ARCHIVE_SHA256,
                "gh_version": VERSION, "gh_archive_sha256": GH_ARCHIVE_SHA256,
                "skill": UPDATED, "skill_commit": row["commit"],
                "skill_tree": row["tree"], "shared_source_metrics": source_metrics,
                "default": arm_report(observations),
                "codex_home": arm_report(explicit),
                "four_skills": four,
                "desktop_discovery": "NOT_VERIFIED", "owner_user_scope": "NOT_VERIFIED",
                "activation": "NOT_VERIFIED", "production_apply": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--codex-archive", required=True, type=pathlib.Path)
    parser.add_argument("--gh-archive", required=True, type=pathlib.Path)
    parser.add_argument("--four-skills", action="store_true",
                        help="also observe four exact pins in a disposable hosted home")
    args = parser.parse_args()
    try:
        result = run(args.codex_archive, args.gh_archive, os.environ.get("GH_TOKEN", ""),
                     four_skills=args.four_skills)
    except Exception as exc:
        # Exceptions can contain private paths, server output or credentials.
        code = str(exc) if isinstance(exc, HostedProbeError) and str(exc) in FAILURE_CODES else "HOSTED_PROBE_FAILED"
        print(json.dumps({"status": "BLOCKED", "code": code}))
        return 1
    print(json.dumps(result, sort_keys=True))
    return 1 if result.get("four_skills") and result["four_skills"]["status"] != "PASS" else 0


if __name__ == "__main__":
    sys.exit(main())
