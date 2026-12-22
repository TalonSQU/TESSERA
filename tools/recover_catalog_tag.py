#!/usr/bin/env python3
"""Recover the one reviewed catalog tag skipped by the main-head guard.

This is deliberately not a general historical tag publisher. The pinned run
validated the exact main commit; only its tagging step failed after main moved.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

from publish_skill_tags import (TagError, git, local_object, remote_refs, require,
                                require_single_remote, SHA, verify_tag)

REPO = "TalonSQU/TESSERA"
VERSION = "0.1.93"
SOURCE = "3b50209972952858421c571b62c790ed428e51fa"
RUN = 50784142291
TAG_JOB = "Создать аннотированный тег проверенной версии"
TAG_STEP = "Создать тег с понятным русским описанием"
SUCCESS_JOBS = {"catalog_checks", "history_shard_0", "history_shard_1",
                "history_checks", "source_secret_checks", "windows_skill_checks", "validate"}


def api(path):
    require(bool(os.environ.get("GH_TOKEN")), "CATALOG_RECOVERY_TOKEN_MISSING")
    try:
        proc = subprocess.run(["gh", "api", "--hostname", "github.com", path],
                              stdin=subprocess.DEVNULL, capture_output=True, timeout=45, check=False)
    except (OSError, subprocess.TimeoutExpired):
        raise TagError("CATALOG_RECOVERY_API_UNAVAILABLE") from None
    require(proc.returncode == 0 and len(proc.stdout) <= 2 * 1024 * 1024,
            "CATALOG_RECOVERY_API_FAILED")
    try:
        return json.loads(proc.stdout)
    except (ValueError, UnicodeError):
        raise TagError("CATALOG_RECOVERY_API_FORMAT") from None


def verify_evidence(run, jobs):
    require(isinstance(run, dict) and run.get("id") == RUN
            and run.get("head_sha") == SOURCE and run.get("head_branch") == "main"
            and run.get("event") == "push" and run.get("status") == "completed"
            and run.get("conclusion") == "failure"
            and run.get("repository", {}).get("full_name") == REPO
            and run.get("head_repository", {}).get("full_name") == REPO
            and run.get("path") in {".github/workflows/validate.yml",
                                     ".github/workflows/validate.yml@refs/heads/main"},
            "CATALOG_RECOVERY_RUN_MISMATCH")
    require(isinstance(jobs, dict) and jobs.get("total_count") == len(SUCCESS_JOBS) + 1
            and isinstance(jobs.get("jobs"), list) and len(jobs["jobs"]) == len(SUCCESS_JOBS) + 1,
            "CATALOG_RECOVERY_JOBS_INCOMPLETE")
    by_name = {}
    for job in jobs["jobs"]:
        require(isinstance(job, dict) and job.get("name") not in by_name
                and job.get("status") == "completed", "CATALOG_RECOVERY_JOB_INVALID")
        by_name[job["name"]] = job
    if set(by_name) != SUCCESS_JOBS | {TAG_JOB}:
        missing = sorted((SUCCESS_JOBS | {TAG_JOB}) - set(by_name))
        print("CATALOG_RECOVERY_MISSING_JOBS:" + ",".join(missing), file=sys.stderr)
        print("CATALOG_RECOVERY_UNKNOWN_JOB_COUNT:" + str(len(set(by_name) - SUCCESS_JOBS - {TAG_JOB})),
              file=sys.stderr)
    for name in sorted(SUCCESS_JOBS | {TAG_JOB}):
        if name in by_name and by_name[name].get("conclusion") != ("failure" if name == TAG_JOB else "success"):
            print("CATALOG_RECOVERY_UNEXPECTED_RESULT:" + name, file=sys.stderr)
    require(set(by_name) == SUCCESS_JOBS | {TAG_JOB}
            and all(by_name[name].get("conclusion") == "success" for name in SUCCESS_JOBS)
            and by_name[TAG_JOB].get("conclusion") == "failure",
            "CATALOG_RECOVERY_JOB_RESULT")
    failed = [step.get("name") for step in by_name[TAG_JOB].get("steps", [])
              if isinstance(step, dict) and step.get("conclusion") == "failure"]
    require(failed == [TAG_STEP], "CATALOG_RECOVERY_TAG_STEP")


def recover(root, expected, *, publish=False, get_api=api):
    require(isinstance(expected, str) and SHA.fullmatch(expected), "CATALOG_RECOVERY_HEAD_INVALID")
    require(git(root, "rev-parse", "HEAD") == expected
            and not git(root, "status", "--porcelain=v1", "--untracked-files=all")
            and git(root, "rev-parse", "--is-shallow-repository") == "false",
            "CATALOG_RECOVERY_CHECKOUT")
    require_single_remote(root)
    origin = git(root, "remote", "get-url", "origin").lower().removesuffix(".git")
    require(origin == "https://github.com/talonsqu/tessera", "CATALOG_RECOVERY_ORIGIN")
    refs = remote_refs(root)
    require(refs.get("refs/heads/main") == expected, "CATALOG_RECOVERY_MAIN_CHANGED")
    history = git(root, "rev-list", "--first-parent", expected).splitlines()
    require(SOURCE in history and git(root, "show", SOURCE + ":VERSION").strip() == VERSION,
            "CATALOG_RECOVERY_SOURCE")
    tag = "v" + VERSION
    ref = "refs/tags/" + tag
    obj = local_object(root, tag)
    if ref in refs:
        require(obj == refs[ref], "CATALOG_RECOVERY_REMOTE_CONFLICT")
        verify_tag(root, tag, SOURCE, obj)
        return "ALREADY_VERIFIED"
    require(obj is None, "CATALOG_RECOVERY_LOCAL_CONFLICT")
    prefix = f"repos/{REPO}/actions/runs/{RUN}"
    verify_evidence(get_api(prefix), get_api(prefix + "/jobs?per_page=100&filter=latest"))
    if not publish:
        return "READY_FOR_REVIEW"
    require(remote_refs(root) == refs and git(root, "rev-parse", "HEAD") == expected,
            "CATALOG_RECOVERY_REFS_CHANGED")
    git(root, "-c", "user.name=github-actions[bot]", "-c",
        "user.email=41898282+github-actions[bot]@users.noreply.github.com",
        "tag", "--no-sign", "-a", tag, SOURCE, "-m",
        "Версия 0.1.93 — восстановлен пропущенный тег проверенного каталога")
    obj = local_object(root, tag)
    verify_tag(root, tag, SOURCE, obj)
    require(remote_refs(root) == refs and git(root, "rev-parse", "HEAD") == expected,
            "CATALOG_RECOVERY_REFS_CHANGED")
    git(root, "push", "--no-follow-tags", "--no-signed", "origin", ref)
    after = remote_refs(root)
    require(after.get(ref) == obj and after.get("refs/heads/main") == expected,
            "CATALOG_RECOVERY_REMOTE_VERIFY")
    return "PUBLISHED_VERIFIED"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--expected-commit", required=True)
    parser.add_argument("--publish", action="store_true")
    args = parser.parse_args()
    try:
        result = recover(args.repo.resolve(), args.expected_commit, publish=args.publish)
    except (TagError, OSError, ValueError, TypeError, KeyError) as exc:
        print(str(exc) if isinstance(exc, TagError) else "CATALOG_RECOVERY_INPUT_INVALID",
              file=sys.stderr)
        return 1
    print("CATALOG_RECOVERY_" + result)
    return 0


if __name__ == "__main__":
    sys.exit(main())
