#!/usr/bin/env python3
"""Read-only GitHub preflight for an explicitly trusted HTTPS checkout."""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path

REPO = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9_.-]{1,100}\Z")
BRANCH = re.compile(r"[A-Za-z0-9][A-Za-z0-9_./-]{0,199}\Z")
OID = re.compile(r"[0-9a-f]{40}\Z")
REDIRECT = {"GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_INDEX_FILE",
            "GIT_NAMESPACE", "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES"}
PROXY_KEYS = {"HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY"}
TRANSIENT = re.compile(r"(?:could not resolve host|connection reset|connection timed out|"
                       r"i/o timeout|temporary failure in name resolution|"
                       r"http(?:/\S+)?\s+50[234]\b)", re.I)
# Fixed GET routes and projections; never output untrusted issue bodies or raw stderr.
COLLECTIONS = {
    "branches": ("branches", "", "map({name, sha: .commit.sha})", "name"),
    "tags": ("tags", "", "map({name, sha: .commit.sha})", "name"),
    "issues": ("issues", "state=open&", "map({number, state, is_pr: has(\"pull_request\")})", "number"),
    "pulls": ("pulls", "state=open&", "map({number, state, sha: .head.sha})", "number"),
    "runs": ("actions/runs", "", ".workflow_runs | map({id, status, conclusion, sha: .head_sha})", "id"),
}


# Explicit adapter contract: a trusted script with Mode and CommandArgs.
# Constant PowerShell code; all variable data is passed as JSON on stdin.
POWERSHELL_DRIVER = r'''
$ErrorActionPreference = 'Stop'
[Console]::InputEncoding = [System.Text.UTF8Encoding]::new($false)
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
try {
    $req = ConvertFrom-Json -AsHashtable -InputObject ([Console]::In.ReadToEnd())
    if ($req.mode -notin @('Git','Gh')) { throw 'HELPER_MODE_INVALID' }
    $helper = [string]$req.helper
    $command = Get-Command -Name $helper -CommandType ExternalScript -ErrorAction Stop
    if (-not $command.Parameters.ContainsKey('Mode') -or -not $command.Parameters.ContainsKey('CommandArgs')) {
        throw 'HELPER_INTERFACE_INVALID'
    }
    $bound = @{Mode=[string]$req.mode; CommandArgs=[string[]]@($req.argv)}
    $global:LASTEXITCODE = $null
    # Capture streams by record type, not by stripping arbitrary text lines.
    $records = @(& $helper @bound 3>&1 4>&1 5>&1 6>&1)
    $invoked = $?
    $code = $LASTEXITCODE
    if ($null -eq $code -or (-not $invoked -and $code -eq 0)) { throw 'HELPER_EXIT_UNKNOWN' }
    $diagnosticCount = 0
    foreach ($record in $records) {
        if ($record -is [System.Management.Automation.InformationRecord] -or
            $record -is [System.Management.Automation.WarningRecord] -or
            $record -is [System.Management.Automation.VerboseRecord] -or
            $record -is [System.Management.Automation.DebugRecord]) {
            $diagnosticCount++
        } elseif ($record -is [string]) {
            [Console]::Out.WriteLine([string]$record)
        } else { throw 'HELPER_OUTPUT_TYPE_INVALID' }
    }
    if ($diagnosticCount -gt 0) {
        [Console]::Error.WriteLine('HELPER_DIAGNOSTIC_RECORDS=' + $diagnosticCount)
    }
    exit ([int]$code)
} catch {
    [Console]::Error.WriteLine('HELPER_BINDING_OR_OUTPUT_FAILED')
    exit 125
}
'''


@dataclass(frozen=True)
class Result:
    code: int | None
    out: str = ""
    reason: str = ""
    attempts: int = 1

    @property
    def ok(self):
        return self.code == 0 and not self.reason

    def public(self):
        return {"status": "PASS" if self.ok else "BLOCKED", "exit_code": self.code,
                "reason": self.reason or None, "attempts": self.attempts}


class Runner:
    """Use only fixed Git/gh commands in caller-approved, trusted context."""
    def __init__(self, root, env=None, execute=subprocess.run, locate=shutil.which, sleep=time.sleep, network_helper=None):
        self.root = root
        self.env = dict(os.environ if env is None else env)
        self.env.update(GIT_TERMINAL_PROMPT="0", GH_PROMPT_DISABLED="1",
                        GH_NO_UPDATE_NOTIFIER="1", GH_NO_EXTENSION_UPDATE_NOTIFIER="1")
        self.execute, self.locate, self.sleep = execute, locate, sleep
        self.network_helper = network_helper

    def call(self, tool, args, retry=False):
        # Tracing may disclose auth data outside this process's captured output.
        if any(v and (k.upper().startswith("GIT_TRACE") or k.upper() == "GH_DEBUG")
               for k, v in self.env.items()):
            return Result(None, reason="TRACE_CONTEXT_PRESENT", attempts=0)
        # Only the explicitly selected network operations use the trusted
        # PowerShell helper. Local Git probes still use native Git.
        via_helper = self.network_helper is not None and (tool == "gh" or args[0] == "ls-remote")
        native_tool = "pwsh" if via_helper else tool
        # Windows batch scripts may be shell-parsed even with shell=False.
        executable = self.locate(native_tool + (".exe" if os.name == "nt" else ""),
                                 path=self.env.get("PATH", os.defpath))
        if not executable or not Path(executable).is_absolute():
            return Result(None, reason="TOOL_UNAVAILABLE", attempts=0)
        try:
            if Path(executable).resolve().is_relative_to(Path(self.root).resolve()):
                return Result(None, reason="TOOL_IN_CHECKOUT", attempts=0)
        except (OSError, ValueError, RuntimeError):
            return Result(None, reason="TOOL_PATH_INVALID", attempts=0)
        command = [executable, *args]
        stdin_options = {"stdin": subprocess.DEVNULL}
        if via_helper:
            helper = trusted_helper(self.network_helper, self.root)
            if helper is None:
                return Result(None, reason="NETWORK_HELPER_INVALID", attempts=0)
            # Named array binding is required: -File positional arguments cannot
            # reliably bind a PowerShell array. No input is interpolated into code.
            command = [executable, "-NoProfile", "-NonInteractive", "-Command", POWERSHELL_DRIVER]
            stdin_options = {"input": json.dumps({"helper": str(helper),
                "mode": "Git" if tool == "git" else "Gh", "argv": args},
                ensure_ascii=True).encode("utf-8")}
        for attempt in range(1, (2 if retry else 1) + 1):
            try:
                p = self.execute(command, cwd=self.root, env=self.env,
                                 capture_output=True, timeout=20, shell=False, **stdin_options)
                if p.returncode == 0:
                    if len(p.stdout) > 1024 * 1024:
                        return Result(0, reason="OUTPUT_LIMIT", attempts=attempt)
                    try:
                        return Result(0, p.stdout.decode("utf-8"), attempts=attempt)
                    except UnicodeError:
                        return Result(0, reason="INVALID_UTF8", attempts=attempt)
                transient = bool(TRANSIENT.search(p.stderr[:65536].decode("utf-8", "replace")))
                result = Result(p.returncode, reason="TRANSIENT_NETWORK" if transient else "COMMAND_FAILED",
                                attempts=attempt)
            except subprocess.TimeoutExpired:
                result = Result(None, reason="TIMEOUT", attempts=attempt)
            except OSError:
                return Result(None, reason="EXECUTION_FAILED", attempts=attempt)
            if not retry or attempt == 2 or result.reason not in {"TRANSIENT_NETWORK", "TIMEOUT"}:
                return result
            self.sleep(1)
        raise AssertionError("unreachable")


def trusted_helper(value, root):
    try:
        path = Path(value)
        if not path.is_absolute() or path.suffix.casefold() != ".ps1" or path.is_symlink():
            return None
        path = path.resolve(strict=True)
        if path.suffix.casefold() != ".ps1" or not path.is_file() or path.is_relative_to(Path(root).resolve()):
            return None
        return path
    except (OSError, ValueError, RuntimeError):
        return None


def valid_repo(repo):
    return bool(REPO.fullmatch(repo)) and repo.split("/")[1] not in {".", ".."}


def valid_branch(branch):
    return bool(BRANCH.fullmatch(branch)) and ".." not in branch and not branch.endswith(".") and all(
        part and not part.startswith(".") and not part.endswith(".lock") for part in branch.split("/"))


def blocked(reason):
    return {"status": "BLOCKED", "reason": reason}


def valid_oid(value):
    return isinstance(value, str) and bool(OID.fullmatch(value)) and value != "0" * 40


def parse_json(result):
    if not result.ok:
        return None
    try:
        return json.loads(result.out)
    except (ValueError, RecursionError):
        return None


def api(runner, endpoint, projection):
    return runner.call("gh", ["api", "--hostname", "github.com", "--method", "GET",
                               endpoint, "--jq", projection], retry=True)


def identity(runner, expected_name, expected_email):
    if not expected_name or not expected_email or any(c in expected_name + expected_email for c in "\r\n<>"):
        return blocked("EXPECTED_IDENTITY_REQUIRED")
    prefix = f"{expected_name} <{expected_email}> "
    result = {}
    for key in ("AUTHOR", "COMMITTER"):
        p = runner.call("git", ["var", f"GIT_{key}_IDENT"])
        matched = p.ok and p.out.startswith(prefix) and bool(re.fullmatch(r"\d+ [+-]\d{4}\r?\n?", p.out[len(prefix):]))
        result[key.lower()] = {**p.public(), "matches": matched}
    return {"status": "PASS" if all(x["matches"] for x in result.values()) else "BLOCKED",
            **result}


def same_root(value, root):
    try:
        return bool(value.strip()) and Path(value.strip()).resolve() == Path(root).resolve()
    except (OSError, ValueError, RuntimeError):
        return False


def origin_values(result, *, configured):
    """Parse only the fixed Git output formats; never export URL text."""
    if not result.ok:
        return None
    if configured:
        if not result.out.endswith("\0"):
            return None
        values = result.out[:-1].split("\0")
    else:
        text = result.out.replace("\r\n", "\n")
        if not text.endswith("\n"):
            return None
        values = text[:-1].split("\n")
    if not 1 <= len(values) <= 100 or any(
            not value or len(value) > 4096 or any(ord(c) < 33 or ord(c) == 127 for c in value)
            for value in values):
        return None
    return values


def origin_kind(values):
    if values is None:
        return "NOT_VERIFIED"
    if len(values) != 1:
        return "MULTIPLE"
    value = values[0]
    if value.lower().startswith("https://"):
        return "HTTPS"
    if value.lower().startswith("ssh://") or re.fullmatch(r"[^@:/]+@[^:/]+:.+", value):
        return "SSH"
    if value.lower().startswith("http://"):
        return "HTTP"
    return "UNSUPPORTED"


def observe_origin(runner, repo):
    configured = origin_values(runner.call("git", ["config", "--null", "--get-all", "remote.origin.url"]),
                               configured=True)
    effective = origin_values(runner.call("git", ["remote", "get-url", "--all", "origin"]),
                              configured=False)
    allowed = {f"https://github.com/{repo}".casefold(), f"https://github.com/{repo}.git".casefold()}
    canonical = lambda values: values is not None and len(values) == 1 and values[0].casefold() in allowed
    configured_ok, effective_ok = canonical(configured), canonical(effective)
    verified = configured_ok and effective_ok
    report = {
        "configured_kind": origin_kind(configured),
        "effective_kind": origin_kind(effective),
        "configured_count": len(configured) if configured is not None else None,
        "effective_count": len(effective) if effective is not None else None,
        "url_rewritten": configured != effective if configured is not None and effective is not None else None,
        "configured_matches_expected": configured_ok if configured is not None else None,
        "effective_matches_expected": effective_ok if effective is not None else None,
        "status": "PASS" if verified else "BLOCKED",
    }
    return configured, effective, report


def git_probe(runner, repo, branch, expected_name, expected_email):
    if REDIRECT.intersection(k.upper() for k in runner.env):
        return blocked("GIT_CONTEXT_REDIRECTED")
    root = runner.call("git", ["rev-parse", "--show-toplevel"])
    if not root.ok or not same_root(root.out, runner.root):
        return blocked("CHECKOUT_ROOT_NOT_VERIFIED")
    ident = identity(runner, expected_name, expected_email)
    configured, effective, origin = observe_origin(runner, repo)
    if origin["status"] != "PASS":
        return {**blocked("ORIGIN_NOT_VERIFIED"), "identity": ident, "origin": origin}
    ref = f"refs/heads/{branch}"
    track = f"refs/remotes/origin/{branch}"
    head = runner.call("git", ["rev-parse", "--verify", "HEAD"])
    local = runner.call("git", ["rev-parse", "--verify", track])
    live = runner.call("git", ["ls-remote", "--exit-code", "--refs", "origin", ref], retry=True)
    after_configured, after_effective, after_origin = observe_origin(runner, repo)
    expected = re.fullmatch(r"([0-9a-f]{40})\t" + re.escape(ref) + r"\r?\n?", live.out) if live.ok else None
    observed = expected[1] if expected and valid_oid(expected[1]) else None
    if live.ok and observed is None:
        live = Result(live.code, reason="REMOTE_REF_OUTPUT_INVALID", attempts=live.attempts)
    h = head.out.strip() if head.ok and valid_oid(head.out.strip()) else None
    l = local.out.strip() if local.ok and valid_oid(local.out.strip()) else None
    stable = after_origin["status"] == "PASS" and configured == after_configured and effective == after_effective
    origin["stable_during_probe"] = stable
    if not stable:
        observed = None
    freshness = "NOT_VERIFIED" if observed is None or l is None else ("MATCH" if l == observed else "STALE")
    return {"status": "PASS" if freshness == "MATCH" and h and ident["status"] == "PASS" else "BLOCKED",
            "identity": ident, "origin": origin, "remote_probe": live.public(), "tracking_freshness": freshness,
            "head": h, "tracking_sha": l, "remote_sha": observed,
            "head_matches_remote": h == observed if h and observed else None,
            "fetch_executed": False}


def gh_probe(runner, repo, branch):
    auth = runner.call("gh", ["auth", "status", "--hostname", "github.com"])
    p = api(runner, f"repos/{repo}", "{full_name, default_branch}")
    value = parse_json(p)
    verified = isinstance(value, dict) and isinstance(value.get("full_name"), str) and value["full_name"].casefold() == repo.casefold()
    default_branch = value.get("default_branch") if verified else None
    verified = verified and isinstance(default_branch, str) and valid_branch(default_branch)
    if p.ok and not verified:
        p = Result(p.code, reason="REPOSITORY_OUTPUT_INVALID", attempts=p.attempts)
    ref = api(runner, f"repos/{repo}/git/ref/heads/{branch}", "{ref, sha: .object.sha, type: .object.type}") if verified else None
    obj = parse_json(ref) if ref else None
    sha = obj.get("sha") if isinstance(obj, dict) and obj.get("ref") == f"refs/heads/{branch}" and obj.get("type") == "commit" else None
    sha = sha if valid_oid(sha) else None
    if ref and ref.ok and sha is None:
        ref = Result(ref.code, reason="REF_OUTPUT_INVALID", attempts=ref.attempts)
    return {"status": "PASS" if auth.ok and verified and sha else "BLOCKED", "auth": auth.public(),
            "rest": p.public(), "ref_probe": ref.public() if ref else None,
            "repository_verified": bool(verified), "remote_sha": sha,
            "default_branch": default_branch if verified else None, "graphql": "NOT_RUN"}


def valid_row(name, row):
    if not isinstance(row, dict):
        return False
    oid = valid_oid
    number = lambda v: type(v) is int and v > 0
    if name in {"branches", "tags"}:
        return set(row) == {"name", "sha"} and isinstance(row["name"], str) and 0 < len(row["name"]) <= 1024 and all(ord(c) >= 32 and ord(c) != 127 for c in row["name"]) and oid(row["sha"])
    if name == "issues":
        return set(row) == {"number", "state", "is_pr"} and number(row["number"]) and row["state"] == "open" and type(row["is_pr"]) is bool
    if name == "pulls":
        return set(row) == {"number", "state", "sha"} and number(row["number"]) and row["state"] == "open" and oid(row["sha"])
    return (set(row) == {"id", "status", "conclusion", "sha"} and number(row["id"]) and oid(row["sha"])
            and isinstance(row["status"], str) and bool(re.fullmatch(r"[a-z_]{1,40}", row["status"]))
            and (row["conclusion"] is None or isinstance(row["conclusion"], str) and bool(re.fullmatch(r"[a-z_]{1,40}", row["conclusion"]))))


def inventory(runner, repo, max_pages):
    collections = {}
    for name, (route, query, projection, key) in COLLECTIONS.items():
        rows, seen = [], set()
        for page in range(1, max_pages + 1):
            # The entire endpoint is one argv item; ampersands are not shell operators.
            p = api(runner, f"repos/{repo}/{route}?{query}per_page=100&page={page}", projection)
            value = parse_json(p)
            if not isinstance(value, list) or len(value) > 100 or any(not valid_row(name, row) for row in value):
                if p.ok:
                    p = Result(p.code, reason="PAGE_OUTPUT_INVALID", attempts=p.attempts)
                collections[name] = {**blocked("PAGE_FAILED_OR_INVALID"), "pages_complete": page - 1,
                                     "observed_count": len(rows), "last_request": p.public()}
                break
            keys = [row[key] for row in value]
            if len(set(keys)) != len(keys) or seen.intersection(keys):
                collections[name] = {**blocked("PAGE_KEYS_INVALID_OR_REPEATED"), "pages_complete": page - 1,
                                     "observed_count": len(rows)}
                break
            seen.update(keys)
            rows.extend(value)
            if len(value) < 100:
                if name == "issues":
                    rows = [row for row in rows if not row["is_pr"]]
                collections[name] = {"status": "OBSERVED", "pages_complete": page, "count": len(rows),
                                     "items": rows, "atomic_snapshot": False}
                break
        else:
            collections[name] = {**blocked("PAGE_LIMIT"), "pages_complete": max_pages,
                                 "observed_count": len(rows)}
    return collections


def collect(runner, repo, branch, expected_name, expected_email, with_inventory=False, max_pages=3):
    git = git_probe(runner, repo, branch, expected_name, expected_email)
    gh = gh_probe(runner, repo, branch)
    routes_agree = git.get("remote_sha") == gh.get("remote_sha") if git.get("remote_sha") and gh.get("remote_sha") else None
    data = {"schema_version": 1, "git": git, "gh": gh, "write_authorized": False,
            "proxy_env_present": any(k.upper() in PROXY_KEYS and bool(v) for k, v in runner.env.items()),
            "remote_routes_agree": routes_agree, "network_route": "NOT_VERIFIED",
            "network_adapter": "POWERSHELL_HELPER" if runner.network_helper is not None else "NATIVE"}
    if with_inventory:
        data["inventory"] = inventory(runner, repo, max_pages) if gh["status"] == "PASS" else blocked("GH_PREFLIGHT_FAILED")
    inventory_ok = not with_inventory or all(isinstance(v, dict) and v.get("status") == "OBSERVED" for v in data["inventory"].values())
    if with_inventory:
        branches = data["inventory"].get("branches", {})
        branch_agrees = (any(row["name"] == branch and row["sha"] == gh.get("remote_sha") for row in branches["items"])
                         if branches.get("status") == "OBSERVED" else None)
        data["inventory_branch_agrees"] = branch_agrees
        inventory_ok = inventory_ok and branch_agrees is True
    data["status"] = "PASS" if git["status"] == gh["status"] == "PASS" and routes_agree is True and inventory_ok else "PARTIAL"
    return data


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--repo", required=True)
    parser.add_argument("--branch", required=True)
    parser.add_argument("--trusted-checkout", action="store_true")
    parser.add_argument("--inventory", action="store_true")
    parser.add_argument("--network-helper", type=Path, help="explicit trusted external PowerShell Git/Gh helper")
    parser.add_argument("--max-pages", type=int, default=3)
    args = parser.parse_args(argv)
    if not args.trusted_checkout or not valid_repo(args.repo) or not valid_branch(args.branch) or not 1 <= args.max_pages <= 10 or not args.root.is_dir():
        print(json.dumps(blocked("INPUT_OR_TRUST_REQUIRED")))
        return 2
    if args.network_helper is not None and trusted_helper(args.network_helper, args.root) is None:
        print(json.dumps(blocked("NETWORK_HELPER_INVALID")))
        return 2
    runner = Runner(args.root.resolve(), network_helper=args.network_helper)
    data = collect(runner, args.repo, args.branch, os.environ.get("TESSERA_GIT_NAME"),
                   os.environ.get("TESSERA_GIT_EMAIL"), args.inventory, args.max_pages)
    print(json.dumps(data, ensure_ascii=True))
    return 0 if data["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
