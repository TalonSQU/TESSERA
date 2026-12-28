#!/usr/bin/env python3
"""Protected-main release preparation and explicitly authorized local owner operator."""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import posixpath
from pathlib import Path
import re
import subprocess
import sys
import tarfile
import tempfile
import time
import zipfile
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_catalog_package import package_bytes
from verify_catalog_package import verify
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core.release_ci import CIEvidenceError, catalog_job_profile, review_current_ci, validate_ci_evidence
from core.release_milestone import required_milestone

REPO = "TalonSQU/TESSERA"
REPO_ID = 1469133234
OWNER_ID = 230237372
OWNER_CLI = None
OWNER_GIT = None
CI = ".github/workflows/validate.yml"
SIGNER = ".github/workflows/build-attested-catalog.yml"
PREPARER = ".github/workflows/release-automation.yml"
PREPARE_JOBS = {"gate", "sign", "prepare"}
INTENT = ".github/release-intent.json"
JOBS = {"catalog_checks", "history_checks", "source_secret_checks",
        "windows_skill_checks", "validate", "Создать аннотированный тег проверенной версии"}
SHA = re.compile(r"[0-9a-f]{40}\Z")
VERSION = re.compile(r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]?)\.(0|[1-9][0-9]*)\Z")
MAX_RESPONSE = 8 * 1024 * 1024
MAX_ARCHIVE = 64 * 1024 * 1024


class Blocked(RuntimeError):
    pass


def require(condition, reason):
    if not condition:
        raise Blocked(reason)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def api(path, *, method="GET", body=None, token=None):
    require(path.startswith("repos/" + REPO + "/"), "API_SCOPE")
    token = token if token is not None else os.environ.get("GH_TOKEN", "")
    require(bool(token), "TOKEN_MISSING")
    req = Request("https://api.github.com/" + path,
                  data=json.dumps(body).encode() if body is not None else None,
                  method=method, headers={"Authorization": "Bearer " + token,
                  "Accept": "application/vnd.github+json",
                  "X-GitHub-Api-Version": "2026-03-10",
                  "Content-Type": "application/json", "User-Agent": "TESSERA-release"})
    try:
        with build_opener(NoRedirect()).open(req, timeout=30) as response:
            data = response.read(MAX_RESPONSE + 1)
            require(len(data) <= MAX_RESPONSE, "API_SIZE")
            return json.loads(data)
    except HTTPError as exc:
        raise Blocked("API_HTTP_" + str(exc.code)) from None
    except (URLError, OSError, ValueError):
        raise Blocked("API_TRANSPORT") from None


def repo_api(suffix, **kwargs):
    if OWNER_CLI is not None:
        require(not kwargs, "OWNER_API_GET_ONLY")
        return json.loads(gh(OWNER_CLI, "api", "--hostname", "github.com", "--method", "GET",
                             "-H", "X-GitHub-Api-Version: 2026-03-10", "repos/" + REPO + "/" + suffix))
    return api("repos/" + REPO + "/" + suffix, **kwargs)


def child_env():
    env = {k: v for k, v in os.environ.items()
           if k.upper() not in {"RELEASE_SETTINGS_READ_TOKEN", "GH_DEBUG"}}
    if OWNER_CLI is not None:
        # Use the owner's already-authenticated gh credential store, not
        # injected job/agent tokens. Never retrieve or print credentials.
        env = {k: v for k, v in env.items()
               if k.upper() not in {"GH_TOKEN", "GITHUB_TOKEN", "GH_ENTERPRISE_TOKEN", "GITHUB_ENTERPRISE_TOKEN"}}
        env.update(GH_HOST="github.com", GH_PROMPT_DISABLED="1", GH_NO_UPDATE_NOTIFIER="1")
    return env


def git_command(*args):
    if OWNER_CLI is not None:
        require(OWNER_GIT is not None, "OWNER_GIT_REQUIRED")
        return [str(OWNER_GIT), "--no-pager", "--no-replace-objects", *args]
    return ["git", *args]


def git(*args):
    result = subprocess.run(git_command(*args), capture_output=True, check=True, timeout=60, env=child_env())
    require(len(result.stdout) <= MAX_ARCHIVE, "GIT_OUTPUT_LIMIT")
    return result.stdout


def git_text(*args):
    return git(*args).decode("utf-8").strip()


def parse_intent(raw):
    require(isinstance(raw, dict), "INTENT_TYPE")
    mode = raw.get("mode")
    fields = {"schema_version", "mode", "version", "prepare"}
    if mode in ("existing-tag", "manual-existing-tag"):
        fields |= {"commit", "tag_object", "ci_run_id"}
    require(mode in ("existing-tag", "current", "manual-existing-tag") and set(raw) == fields
            and type(raw["schema_version"]) is int
            and raw["schema_version"] == (3 if mode == "manual-existing-tag" else 2)
            and raw["prepare"] is True
            and isinstance(raw["version"], str) and VERSION.fullmatch(raw["version"]),
            "INTENT_SCHEMA")
    if mode in ("existing-tag", "manual-existing-tag"):
        require(all(isinstance(raw[k], str) and SHA.fullmatch(raw[k])
                    for k in ("commit", "tag_object"))
                and type(raw["ci_run_id"]) is int and raw["ci_run_id"] > 0,
                "INTENT_BINDING")
    return raw


def check_run(run, sha, path, branch, event):
    require(run.get("head_sha") == sha and run.get("path") == path
            and run.get("head_branch") == branch and run.get("event") == event
            and run.get("repository", {}).get("full_name") == REPO
            and run.get("head_repository", {}).get("full_name") == REPO
            and run.get("repository", {}).get("id") == REPO_ID
            and run.get("head_repository", {}).get("id") == REPO_ID,
            "RUN_IDENTITY")


def check_jobs(payload):
    rows = payload.get("jobs", [])
    require(payload.get("total_count") == len(rows) == len(JOBS)
            and {x.get("name") for x in rows} == JOBS
            and all(x.get("status") == "completed" and x.get("conclusion") == "success"
                    for x in rows), "CI_REQUIRED_JOBS")


def successful_ci(run_id, sha):
    require(type(run_id) is int and run_id > 0 and isinstance(sha, str)
            and SHA.fullmatch(sha), "CI_EXPECTATION")
    route = f"actions/runs/{run_id}"
    run = repo_api(route)
    check_run(run, sha, CI, "main", "push")
    require(run.get("id") == run_id, "CI_RUN_ID")
    require(run.get("status") == "completed" and run.get("conclusion") == "success",
            "CI_NOT_SUCCESS")
    # Select policy from the exact trusted target, never from returned job names.
    try:
        profile = catalog_job_profile(git_text("show", sha + ":VERSION"))
    except CIEvidenceError:
        raise Blocked("CI_PROFILE_UNSUPPORTED") from None
    require(profile in {"current", "sharded", "sharded_snapshot"}, "CI_PROFILE_UNSUPPORTED")
    jobs = repo_api(route + "/jobs?filter=latest&per_page=100")
    if profile in {"sharded", "sharded_snapshot"}:
        after = repo_api(route)
        expected = {"repository": REPO, "repository_id": REPO_ID, "run_id": run_id,
                    "commit_sha": sha, "branch": "main", "event": "push",
                    "pr_id": None, "pr_number": None, "base_sha": None}
        review = review_current_ci(expected, run, jobs, after, job_profile=profile)
        require(review["status"] == "CI_EVIDENCE_MATCH", "CI_REQUIRED_JOBS")
    else:
        # Keep the controller's existing exact six-job historical policy.
        check_jobs(jobs)
        verified = validate_ci_evidence(run, jobs, repository=REPO, run_id=run_id,
                                        commit_sha=sha, job_profile=profile)
        require(verified["ci_status"] == "PASS", "CI_REQUIRED_JOBS")
    return run


def control_context():
    require(os.environ.get("GITHUB_REPOSITORY") == REPO
            and os.environ.get("GITHUB_REF") == "refs/heads/main"
            and os.environ.get("GITHUB_EVENT_NAME") == "push"
            and os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted",
            "CONTROLLER_CONTEXT")
    sha = os.environ.get("GITHUB_SHA", "")
    require(SHA.fullmatch(sha) and git_text("rev-parse", "HEAD") == sha,
            "CONTROLLER_SHA")
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
    before = event.get("before", "")
    require(SHA.fullmatch(before) and event.get("after") == sha
            and event.get("ref") == "refs/heads/main"
            and event.get("repository", {}).get("full_name") == REPO
            and INTENT in git_text("diff", "--name-only", before, sha, "--", INTENT).splitlines(),
            "INTENT_NOT_CHANGED")
    require(repo_api("git/ref/heads/main")["object"]["sha"] == sha, "MAIN_MOVED")
    raw = json.loads(git_text("show", sha + ":" + INTENT))
    return sha, parse_intent(raw)


def find_current_ci(sha, *, wait):
    deadline = time.monotonic() + (35 * 60 if wait else 0)
    while True:
        response = repo_api("actions/workflows/validate.yml/runs?event=push&branch=main&head_sha=" + sha + "&per_page=100")
        rows = response.get("workflow_runs", [])
        require(response.get("total_count") == len(rows) and len(rows) <= 1, "CI_RUN_AMBIGUOUS")
        if rows:
            run = rows[0]
            check_run(run, sha, CI, "main", "push")
            if run.get("status") == "completed":
                successful_ci(run["id"], sha)
                return run["id"]
        require(time.monotonic() < deadline, "CI_WAIT_EXPIRED")
        time.sleep(20)


def verify_tag(tag, commit, expected_object=None):
    ref = repo_api("git/ref/tags/" + tag)
    obj = ref["object"]
    require(ref.get("ref") == "refs/tags/" + tag and obj.get("type") == "tag"
            and SHA.fullmatch(obj.get("sha", "")), "TAG_NOT_ANNOTATED")
    if expected_object is not None:
        require(obj["sha"] == expected_object, "TAG_OBJECT_MOVED")
    annotation = repo_api("git/tags/" + obj["sha"])
    require(annotation.get("tag") == tag and annotation.get("sha") == obj["sha"]
            and annotation.get("object", {}).get("type") == "commit"
            and annotation["object"].get("sha") == commit
            and bool(annotation.get("message", "").strip()), "TAG_TARGET")
    require(git_text("rev-parse", "refs/tags/" + tag) == obj["sha"]
            and git_text("rev-parse", "refs/tags/" + tag + "^{commit}") == commit,
            "LOCAL_TAG_MISMATCH")
    return obj["sha"]


def verify_milestone(version, target_commit, *, fetch=False):
    tag = required_milestone(version)
    require(tag is not None, "RELEASE_BEFORE_99")
    ref = repo_api("git/ref/tags/" + tag)
    obj = ref.get("object", {})
    require(ref.get("ref") == "refs/tags/" + tag and obj.get("type") == "tag"
            and isinstance(obj.get("sha"), str) and SHA.fullmatch(obj["sha"]), "MILESTONE_TAG")
    annotation = repo_api("git/tags/" + obj["sha"])
    commit = annotation.get("object", {}).get("sha")
    require(annotation.get("object", {}).get("type") == "commit"
            and isinstance(commit, str) and SHA.fullmatch(commit), "MILESTONE_TAG")
    if fetch:
        subprocess.run(git_command("fetch", "--no-tags", "origin", "refs/tags/" + tag + ":refs/tags/" + tag),
                       check=True, capture_output=True, timeout=60, env=child_env())
    verify_tag(tag, commit, obj["sha"])
    require(git_text("show", commit + ":VERSION") == tag[1:], "MILESTONE_VERSION")
    ancestor = subprocess.run(git_command("merge-base", "--is-ancestor", commit, target_commit),
                              capture_output=True, timeout=30, env=child_env())
    require(ancestor.returncode == 0, "MILESTONE_NOT_ANCESTOR")
    return {"tag": tag, "commit": commit, "tag_object": obj["sha"]}


def target(*, wait=False):
    controller, intent = control_context()
    manual = intent["mode"] == "manual-existing-tag"
    require(manual or required_milestone(intent["version"]) is not None, "RELEASE_BEFORE_99")
    control_run = find_current_ci(controller, wait=wait)
    commit = intent.get("commit", controller)
    run_id = intent.get("ci_run_id", control_run)
    successful_ci(run_id, commit)
    subprocess.run(["git", "merge-base", "--is-ancestor", commit, controller],
                   check=True, capture_output=True, timeout=30, env=child_env())
    version = intent["version"]
    if not manual:
        verify_milestone(version, commit, fetch=True)
    tag = "v" + version
    require(git_text("show", commit + ":VERSION") == version, "VERSION_MISMATCH")
    # New tags can be created after initial checkout. Fetch without credentials
    # from the ordinary public origin; never force-update an existing tag.
    subprocess.run(["git", "fetch", "--no-tags", "origin",
                    "refs/tags/" + tag + ":refs/tags/" + tag],
                   check=True, capture_output=True, timeout=60, env=child_env())
    tag_object = verify_tag(tag, commit, intent.get("tag_object"))
    return {"controller": controller, "control_ci": control_run, "version": version,
            "tag": tag, "commit": commit, "ci": run_id, "tag_object": tag_object}


def releases(tag):
    matches = []
    for page in range(1, 11):
        rows = repo_api(f"releases?per_page=100&page={page}")
        require(isinstance(rows, list) and len(rows) <= 100, "RELEASE_LIST")
        matches.extend(row for row in rows if row.get("tag_name") == tag)
        if len(rows) < 100:
            require(len(matches) <= 1, "RELEASE_COLLISION")
            return matches[0] if matches else None
    raise Blocked("RELEASE_LIST_LIMIT")


def check_signing(run, t):
    check_run(run, t["commit"], SIGNER, t["tag"], "workflow_dispatch")
    require(run.get("status") == "completed" and run.get("conclusion") == "success",
            "SIGNING_NOT_SUCCESS")


def sign(t):
    existing = releases(t["tag"])
    if existing is not None:
        # Never dispatch/build again for an already released or partial draft tag.
        require(existing.get("draft") is False and existing.get("immutable") is True
                and existing.get("prerelease") is False, "RELEASE_COLLISION")
        return 0
    previous = repo_api("actions/workflows/build-attested-catalog.yml/runs?event=workflow_dispatch&head_sha=" + t["commit"] + "&per_page=100")
    rows = previous.get("workflow_runs", [])
    require(previous.get("total_count") == len(rows), "SIGNING_RUN_LIST")
    exact = [row for row in rows if row.get("head_branch") == t["tag"]]
    require(len(exact) <= 1, "SIGNING_RUN_AMBIGUOUS")
    if exact:
        check_run(exact[0], t["commit"], SIGNER, t["tag"], "workflow_dispatch")
        run_id = exact[0]["id"]
    else:
        data = repo_api("actions/workflows/build-attested-catalog.yml/dispatches",
                        method="POST", body={"ref": t["tag"]})
        run_id = data.get("workflow_run_id")
    require(type(run_id) is int and run_id > 0, "DISPATCH_NO_RUN_ID")
    print("SIGNING_RUN_ID:", run_id, flush=True)
    deadline = time.monotonic() + 20 * 60
    while True:
        run = repo_api(f"actions/runs/{run_id}")
        check_run(run, t["commit"], SIGNER, t["tag"], "workflow_dispatch")
        require(run.get("id") == run_id, "SIGNING_RUN_ID")
        if run.get("status") == "completed":
            check_signing(run, t)
            return run_id
        require(time.monotonic() < deadline, "SIGNING_TIMEOUT")
        time.sleep(15)


def gh(cli, *args):
    result = subprocess.run([str(cli), *args], stdin=subprocess.DEVNULL,
                            capture_output=True, timeout=180,
                            env=child_env())
    require(result.returncode == 0, "GH_" + "_".join(args[:2]).upper().replace("-", "_") + "_FAILED")
    return result.stdout


def immutable_settings():
    # Called only by the explicit owner transaction, through existing gh auth.
    try:
        settings = repo_api("immutable-releases")
    except Blocked:
        raise Blocked("IMMUTABILITY_SETTINGS_UNVERIFIED") from None
    require(isinstance(settings, dict) and settings.get("enabled") is True, "IMMUTABILITY_NOT_ENABLED")


def asset_metadata(row, name, size, digest, *, draft):
    require(row.get("draft") is draft and row.get("prerelease") is False
            and type(row.get("id")) is int and row["id"] > 0
            and (draft or row.get("immutable") is True), "RELEASE_STATE")
    assets = row.get("assets", [])
    require(len(assets) == 1 and assets[0].get("name") == name
            and type(assets[0].get("id")) is int and assets[0]["id"] > 0
            and assets[0].get("state") == "uploaded" and assets[0].get("size") == size
            and assets[0].get("digest") == "sha256:" + digest,
            "RELEASE_ASSET_METADATA")
    return assets[0]


def attestation(cli, path, t):
    gh(cli, "attestation", "verify", str(path), "--repo", REPO,
       "--source-ref", "refs/tags/" + t["tag"], "--source-digest", t["commit"],
       "--signer-workflow", REPO + "/" + SIGNER, "--deny-self-hosted-runners")


def download_release(cli, directory, asset, name, expected):
    directory.mkdir()
    raw = gh(cli, "api", "--hostname", "github.com", "--method", "GET",
             "-H", "Accept: application/octet-stream",
             f"repos/{REPO}/releases/assets/{asset['id']}")
    require(raw == expected, "RELEASE_DOWNLOAD_BYTES")
    path = directory / name
    path.write_bytes(raw)
    return path


def verify_asset(cli, path, t, expected):
    require(path.read_bytes() == expected, "ARCHIVE_BYTES_MISMATCH")
    verify(path, version=t["version"], source_commit=t["commit"])
    attestation(cli, path, t)


def release_notes(source, t):
    stem = "RELEASE_NOTES_" + t["version"].replace(".", "_")
    parts = []
    for suffix in (".md", ".en.md"):
        path = source / "docs" / (stem + suffix)
        text = path.read_text(encoding="utf-8")
        require(bool(text.strip()), "RELEASE_NOTES")
        def absolute(match):
            target = match.group(2)
            if re.match(r"[a-zA-Z][a-zA-Z0-9+.-]*:", target) or target.startswith("#"):
                return match.group(0)
            relative = posixpath.normpath(posixpath.join("docs", target))
            require(not relative.startswith(("../", "/")) and (source / relative).is_file(),
                    "RELEASE_NOTES_LINK")
            return match.group(1) + "(https://github.com/" + REPO + "/blob/" + t["tag"] + "/" + relative + ")"
        parts.append(re.sub(r"(\[[^\]\n]+\])\(([^)\s]+)\)", absolute, text))
    return "\n---\n\n".join(parts)


def receipt_schema(raw):
    keys = {"schema_version", "repository", "version", "tag", "commit", "tag_object",
            "controller", "ci", "control_ci", "preparation_run", "signing_run", "artifact_id",
            "outer_sha256", "outer_bytes", "sha256", "bytes", "notes_sha256"}
    require(isinstance(raw, dict) and set(raw) == keys
            and type(raw["schema_version"]) is int and raw["schema_version"] == 1
            and raw["repository"] == REPO
            and isinstance(raw["version"], str) and VERSION.fullmatch(raw["version"])
            and raw["tag"] == "v" + raw["version"]
            and all(isinstance(raw[k], str) and SHA.fullmatch(raw[k])
                    for k in ("commit", "tag_object", "controller"))
            and all(type(raw[k]) is int and raw[k] > 0
                    for k in ("ci", "control_ci", "preparation_run", "signing_run", "artifact_id", "outer_bytes", "bytes"))
            and all(isinstance(raw[k], str) and re.fullmatch(r"[a-f0-9]{64}", raw[k])
                    for k in ("outer_sha256", "sha256", "notes_sha256"))
            and raw["bytes"] <= MAX_ARCHIVE and raw["outer_bytes"] <= MAX_ARCHIVE,
            "RECEIPT_SCHEMA")
    return raw


def check_preparation(receipt):
    run_id = receipt["preparation_run"]
    run = repo_api(f"actions/runs/{run_id}")
    check_run(run, receipt["controller"], PREPARER, "main", "push")
    require(run.get("id") == run_id and run.get("status") == "completed"
            and run.get("conclusion") == "success", "PREPARATION_NOT_SUCCESS")
    data = repo_api(f"actions/runs/{run_id}/jobs?filter=latest&per_page=100")
    jobs = data.get("jobs", [])
    require(data.get("total_count") == len(jobs) == len(PREPARE_JOBS)
            and {j.get("name") for j in jobs} == PREPARE_JOBS
            and all(j.get("status") == "completed" and j.get("conclusion") == "success" for j in jobs),
            "PREPARATION_JOBS")


def owner_git_environment():
    # Do not silently drop inherited Git policy or redirected repository data.
    require(not any(key.upper().startswith("GIT_") and key.upper() != "GIT_PAGER"
                    for key in os.environ), "OWNER_GIT_CONTEXT_UNSAFE")


def verify_owner_context(receipt):
    owner_git_environment()
    require(OWNER_CLI is not None and not os.environ.get("GITHUB_ACTIONS")
            and not os.environ.get("CI"), "OWNER_LOCAL_ONLY")
    row = json.loads(gh(OWNER_CLI, "api", "--hostname", "github.com", "--method", "GET", "user"))
    require(row.get("id") == OWNER_ID and row.get("login") == REPO.split("/")[0], "OWNER_IDENTITY")
    require(git_text("rev-parse", "HEAD") == receipt["controller"]
            and git_text("symbolic-ref", "--short", "HEAD") == "main"
            and not git_text("status", "--porcelain", "--untracked-files=all")
            and git_text("remote", "get-url", "origin") in
                ("https://github.com/" + REPO, "https://github.com/" + REPO + ".git",
                 "git@github.com:" + REPO + ".git")
            and repo_api("git/ref/heads/main")["object"]["sha"] == receipt["controller"],
            "OWNER_CHECKOUT")
    intent = parse_intent(json.loads(git_text("show", receipt["controller"] + ":" + INTENT)))
    require(intent["version"] == receipt["version"]
            and intent.get("commit", receipt["controller"]) == receipt["commit"]
            and intent.get("tag_object", receipt["tag_object"]) == receipt["tag_object"]
            and intent.get("ci_run_id", receipt["control_ci"]) == receipt["ci"]
            and git_text("show", receipt["commit"] + ":VERSION") == receipt["version"],
            "OWNER_INTENT")
    if intent["mode"] != "manual-existing-tag":
        verify_milestone(receipt["version"], receipt["commit"])
    require(find_current_ci(receipt["controller"], wait=False) == receipt["control_ci"],
            "OWNER_CONTROL_CI")
    successful_ci(receipt["ci"], receipt["commit"])
    check_preparation(receipt)
    subprocess.run(git_command("merge-base", "--is-ancestor", receipt["commit"], receipt["controller"]),
                   check=True, capture_output=True, timeout=30, env=child_env())
    verify_tag(receipt["tag"], receipt["commit"], receipt["tag_object"])


def signed_package(cli, root, t, signing_run, expected, name):
    run = repo_api(f"actions/runs/{signing_run}")
    check_signing(run, t)
    require(run.get("id") == signing_run, "SIGNING_RUN_ID")
    artifacts = repo_api(f"actions/runs/{signing_run}/artifacts?per_page=100")
    rows = artifacts.get("artifacts", [])
    require(artifacts.get("total_count") == len(rows) == 1, "SIGNING_ARTIFACT")
    row = rows[0]
    linked = row.get("workflow_run", {})
    require(row.get("name") == "tessera-catalog-" + t["tag"]
            and row.get("expired") is False
            and type(row.get("id")) is int and row["id"] > 0
            and type(row.get("size_in_bytes")) is int and 0 < row["size_in_bytes"] <= MAX_ARCHIVE
            and isinstance(row.get("digest"), str)
            and re.fullmatch(r"sha256:[a-f0-9]{64}", row["digest"])
            and linked.get("id") == signing_run and linked.get("head_sha") == t["commit"]
            and linked.get("head_branch") == t["tag"]
            and linked.get("repository_id") == linked.get("head_repository_id") == REPO_ID,
            "SIGNING_ARTIFACT")
    raw = gh(cli, "api", "--hostname", "github.com", "--method", "GET",
             "-H", "Accept: application/vnd.github+json",
             f"repos/{REPO}/actions/artifacts/{row['id']}/zip")
    require(len(raw) == row["size_in_bytes"]
            and hashlib.sha256(raw).hexdigest() == row["digest"][7:], "ARTIFACT_WRAPPER")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        entries = z.infolist()
        require(len(entries) == 1 and entries[0].filename == name
                and not entries[0].is_dir() and entries[0].file_size == len(expected),
                "ARTIFACT_CONTENTS")
        inner = z.read(entries[0])
    path = root / name
    path.write_bytes(inner)
    verify_asset(cli, path, t, expected)
    return path, {"artifact_id": row["id"], "outer_bytes": len(raw), "outer_sha256": row["digest"][7:]}


def publish(cli, t, signing_run, *, preparation_run=0, owner_publish=False, approved=None):
    """Preparation is read-only by default; only the local owner may write."""
    if owner_publish:
        require(OWNER_CLI is not None and not os.environ.get("GITHUB_ACTIONS")
                and not os.environ.get("CI") and approved is not None, "OWNER_LOCAL_ONLY")
        receipt_schema(approved)
        verify_owner_context(approved)
    # Inspect the published state first. An existing immutable Release is
    # verified read-only; administration access is necessary only before writes.
    existing = releases(t["tag"])
    if existing is not None:
        require(existing.get("draft") is False and existing.get("immutable") is True
                and existing.get("prerelease") is False, "EXISTING_RELEASE_BLOCKED")
    else:
        require(signing_run > 0, "SIGNING_EVIDENCE_MISSING")
        if owner_publish:
            # Fail closed before any write, even draft creation.
            immutable_settings()
    name = "TESSERA-catalog-" + t["tag"] + ".zip"
    with tempfile.TemporaryDirectory(prefix="tessera-release-") as directory:
        root = Path(directory)
        source = root / "source"
        source.mkdir()
        # Read target tracked bytes only. Do not execute target scripts in a
        # publishing job. The builder/verifier are the reviewed controller.
        raw = git("-c", "core.autocrlf=false", "-c", "core.eol=lf",
                  "archive", "--format=tar", t["commit"])
        with tarfile.open(fileobj=io.BytesIO(raw), mode="r:") as archive:
            require(all(member.isfile() or member.isdir() for member in archive.getmembers()),
                    "SOURCE_ARCHIVE_TYPE")
            archive.extractall(source, filter="data")
        expected = package_bytes(source, t["version"], t["commit"])
        require(0 < len(expected) <= MAX_ARCHIVE, "ARCHIVE_SIZE")
        digest = hashlib.sha256(expected).hexdigest()
        notes = root / "notes.md"
        notes.write_bytes(release_notes(source, t).encode("utf-8"))
        common = {"schema_version": 1, "repository": REPO, **t,
                  "preparation_run": preparation_run,
                  "signing_run": signing_run, "sha256": digest, "bytes": len(expected),
                  "notes_sha256": hashlib.sha256(notes.read_bytes()).hexdigest()}
        if approved is not None:
            require(all(approved.get(k) == v for k, v in common.items()), "RECEIPT_TARGET_MISMATCH")
        if existing is None:
            path, artifact = signed_package(cli, root, t, signing_run, expected, name)
            receipt = receipt_schema({**common, **artifact})
            if approved is not None:
                require(receipt == approved, "RECEIPT_ARTIFACT_MISMATCH")
            if not owner_publish:
                print("RELEASE_PREPARED:", json.dumps(receipt, sort_keys=True))
                return
            require(releases(t["tag"]) is None, "RELEASE_COLLISION")
            verify_owner_context(approved)
            immutable_settings()
            gh(cli, "release", "create", t["tag"], str(path), "--repo", REPO,
               "--verify-tag", "--draft", "--title", "TESSERA " + t["version"],
               "--notes-file", str(notes))
            draft = releases(t["tag"])
            require(draft is not None, "DRAFT_MISSING")
            draft_asset = asset_metadata(draft, name, len(expected), digest, draft=True)
            require(draft.get("tag_name") == t["tag"] and draft.get("name") == "TESSERA " + t["version"]
                    and draft.get("body", "").strip() == notes.read_text(encoding="utf-8").strip(),
                    "DRAFT_NOTES_MISMATCH")
            saved = download_release(cli, root / "draft", draft_asset, name, expected)
            verify_asset(cli, saved, t, expected)
            verify_owner_context(approved)
            immutable_settings()
            observed = releases(t["tag"])
            require(observed is not None and observed.get("id") == draft.get("id"), "DRAFT_CHANGED")
            observed_asset = asset_metadata(observed, name, len(expected), digest, draft=True)
            require(observed.get("tag_name") == t["tag"] and observed_asset["id"] == draft_asset["id"]
                    and observed.get("name") == draft.get("name") and observed.get("body") == draft.get("body"),
                    "DRAFT_NOTES_CHANGED")
            # Edit by exact draft ID rather than an ambiguous tag lookup.
            require(type(draft.get("id")) is int and draft["id"] > 0, "DRAFT_ID")
            gh(cli, "api", "--hostname", "github.com", "--method", "PATCH",
               f"repos/{REPO}/releases/{draft['id']}", "-F", "draft=false")
        # No writes to an existing release. Verify public state and bytes.
        row = releases(t["tag"])
        require(row is not None and row.get("tag_name") == t["tag"], "PUBLISHED_MISSING")
        final_asset = asset_metadata(row, name, len(expected), digest, draft=False)
        if existing is not None:
            require(row.get("id") == existing.get("id"), "EXISTING_RELEASE_CHANGED")
        else:
            require(row["id"] == draft["id"] and final_asset["id"] == draft_asset["id"]
                    and row.get("name") == draft.get("name") and row.get("body") == draft.get("body"),
                    "PUBLISHED_DRAFT_MISMATCH")
        final = download_release(cli, root / "published", final_asset, name, expected)
        verify_asset(cli, final, t, expected)
        # Release attestation may appear after publication. Only read checks
        # are retried; never repeat an ambiguous publication write.
        for attempt in range(6):
            try:
                gh(cli, "release", "verify", t["tag"], "--repo", REPO)
                gh(cli, "release", "verify-asset", t["tag"], str(final), "--repo", REPO)
                break
            except Blocked:
                if attempt == 5:
                    raise
                time.sleep(10)
        verify_tag(t["tag"], t["commit"], t["tag_object"])
        print("RELEASE_VERIFIED:", json.dumps({"tag": t["tag"], "commit": t["commit"],
              "tag_object": t["tag_object"], "ci": t["ci"], "controller": t["controller"],
              "signing_run": signing_run, "release_id": row["id"], "asset_id": row["assets"][0]["id"],
              "sha256": digest, "bytes": len(expected), "immutable": True}, sort_keys=True))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("gate", "sign", "prepare", "owner"))
    parser.add_argument("--cli", type=Path)
    parser.add_argument("--signing-run", type=int, default=-1)
    parser.add_argument("--repo", type=Path)
    parser.add_argument("--git-executable", type=Path)
    parser.add_argument("--receipt", type=Path)
    parser.add_argument("--publish", action="store_true", help="Owner only: create draft and publish after rechecking")
    parser.add_argument("--confirm-tag", help="Exact tag approved by the owner")
    args = parser.parse_args()
    try:
        if args.phase == "owner":
            global OWNER_CLI, OWNER_GIT
            require(not os.environ.get("GITHUB_ACTIONS") and not os.environ.get("CI")
                    and args.cli is not None and args.cli.is_absolute() and args.cli.is_file()
                    and args.git_executable is not None and args.git_executable.is_absolute()
                    and args.git_executable.is_file()
                    and args.repo is not None and args.receipt is not None, "OWNER_ARGS")
            root = args.repo.resolve(strict=True)
            require(Path(__file__).resolve().parents[1] == root
                    and not args.cli.resolve(strict=True).is_relative_to(root)
                    and not args.git_executable.resolve(strict=True).is_relative_to(root)
                    and os.access(args.cli, os.X_OK) and os.access(args.git_executable, os.X_OK),
                    "OWNER_TRUSTED_PATH")
            require(args.receipt.is_file() and not args.receipt.is_symlink()
                    and args.receipt.stat().st_size <= 16384, "RECEIPT_FILE")
            receipt = receipt_schema(json.loads(args.receipt.read_text(encoding="utf-8-sig")))
            require(not args.publish or args.confirm_tag == receipt["tag"], "OWNER_CONFIRM_TAG")
            owner_git_environment()
            OWNER_CLI = args.cli.resolve(strict=True)
            OWNER_GIT = args.git_executable.resolve(strict=True)
            os.chdir(root)
            verify_owner_context(receipt)
            t = {k: receipt[k] for k in ("controller", "control_ci", "version", "tag", "commit", "ci", "tag_object")}
            publish(OWNER_CLI, t, receipt["signing_run"], preparation_run=receipt["preparation_run"],
                    owner_publish=args.publish, approved=receipt)
            return 0
        require(not args.publish and args.confirm_tag is None and args.repo is None
                and args.receipt is None and args.git_executable is None, "OWNER_FLAGS_FORBIDDEN")
        t = target(wait=args.phase == "gate")
        print("RELEASE_TARGET:", json.dumps(t, sort_keys=True), flush=True)
        if args.phase == "sign":
            run_id = sign(t)
            with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as out:
                out.write(f"run_id={run_id}\n")
        elif args.phase == "prepare":
            require(args.cli is not None and args.cli.is_absolute()
                    and args.cli.is_file() and args.signing_run >= 0, "PREPARE_ARGS")
            preparation_run = int(os.environ.get("GITHUB_RUN_ID", "0"))
            require(preparation_run > 0, "PREPARATION_RUN_ID")
            publish(args.cli, t, args.signing_run, preparation_run=preparation_run)
    except Blocked as exc:
        print("BLOCKED: " + str(exc), file=sys.stderr)
        return 1
    except (OSError, ValueError, KeyError, TypeError, RuntimeError,
            subprocess.SubprocessError, tarfile.TarError, zipfile.BadZipFile):
        print("BLOCKED: RELEASE_RUNTIME_OR_EVIDENCE_INVALID", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
