#!/usr/bin/env python3
"""Observe metadata and one commit for an explicitly named public repository."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from http.client import HTTPException
import json
import re
import sys
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import HTTPRedirectHandler, Request, build_opener

MAX_BYTES = 1024 * 1024
REPO = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9_.-]{1,100}\Z")
REF = re.compile(r"[A-Za-z0-9][A-Za-z0-9_./-]{0,254}\Z")
SHA = re.compile(r"[0-9a-f]{40}\Z")


class ObservationError(ValueError):
    def __init__(self, code, **details):
        super().__init__(code)
        self.code = code
        self.details = details


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def require(condition, code):
    if not condition:
        raise ObservationError(code)


def valid_ref(value):
    return (type(value) is str and bool(REF.fullmatch(value)) and ".." not in value
            and not value.endswith(("/", ".", ".lock"))
            and all(part and not part.startswith(".") and not part.endswith(".lock")
                    for part in value.split("/")))


def error_details(headers):
    result = {}
    for header, key in (("X-RateLimit-Reset", "reset_epoch"), ("Retry-After", "retry_after_seconds")):
        value = headers.get(header, "") if headers else ""
        if isinstance(value, str) and re.fullmatch(r"[0-9]{1,12}", value):
            result[key] = int(value)
    return result


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "RESPONSE_INVALID")
        result[key] = value
    return result


def fetch(opener, path):
    request = Request("https://api.github.com/repos/" + path, headers={
        "Accept": "application/vnd.github+json", "User-Agent": "TESSERA-Capability-Discovery",
        "X-GitHub-Api-Version": "2022-11-28",
    }, method="GET")
    try:
        with opener.open(request, timeout=10) as response:
            raw = response.read(MAX_BYTES + 1)
    except HTTPError as exc:
        headers = exc.headers
        limited = exc.code == 429 or (exc.code == 403 and headers and
                  (headers.get("X-RateLimit-Remaining") == "0" or headers.get("Retry-After")))
        code = ("RATE_LIMIT_REPORTED" if limited else "ACCESS_OR_LIMIT" if exc.code == 403
                else "NOT_FOUND_OR_PRIVATE" if exc.code == 404 else
                "MOVED_OR_REDIRECTED" if 300 <= exc.code < 400 else "HTTP_FAILED")
        raise ObservationError(code, **(error_details(headers) if limited else {})) from None
    except (URLError, TimeoutError, OSError, HTTPException):
        raise ObservationError("NETWORK_UNAVAILABLE") from None
    require(len(raw) <= MAX_BYTES, "RESPONSE_LIMIT")
    try:
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=unique)
    except (ValueError, UnicodeError, RecursionError):
        raise ObservationError("RESPONSE_INVALID") from None
    require(type(value) is dict, "RESPONSE_INVALID")
    return value


def observe(repo, ref=None, *, opener=None, now=None):
    require(type(repo) is str and bool(REPO.fullmatch(repo))
            and repo.split("/")[1] not in (".", ".."), "REPO_INVALID")
    require(ref is None or valid_ref(ref), "REF_INVALID")
    opener = opener or build_opener(NoRedirect())
    meta = fetch(opener, repo)
    require(meta.get("private") is False and meta.get("visibility") == "public"
            and type(meta.get("id")) is int and meta["id"] > 0
            and type(meta.get("full_name")) is str and meta["full_name"].lower() == repo.lower(),
            "PUBLIC_REPO_NOT_CONFIRMED")
    selected = ref if ref is not None else meta.get("default_branch")
    require(valid_ref(selected), "REF_INVALID")
    commit = fetch(opener, repo + "/commits/" + quote(selected, safe=""))
    sha = commit.get("sha")
    tree = (commit.get("commit") or {}).get("tree") if type(commit.get("commit")) is dict else None
    tree_sha = tree.get("sha") if type(tree) is dict else None
    require(type(sha) is str and SHA.fullmatch(sha) and type(tree_sha) is str
            and SHA.fullmatch(tree_sha), "COMMIT_INVALID")
    require(not SHA.fullmatch(selected) or selected == sha, "COMMIT_MISMATCH")
    stamp = now or datetime.now(timezone.utc)
    return {"status": "OBSERVED", "route": "ANONYMOUS_PUBLIC_GET",
            "repository": meta["full_name"], "repository_id": meta["id"],
            "requested_ref": selected, "commit": sha, "tree": tree_sha,
            "observed_at": stamp.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "coverage": "METADATA_AND_COMMIT_ONLY", "license_review": "NOT_VERIFIED",
            "source_authenticity": "NOT_VERIFIED", "authorization_granted": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True, help="Explicit owner/repository")
    parser.add_argument("--ref", help="Optional branch, tag or full commit SHA")
    args = parser.parse_args()
    try:
        result, code = observe(args.repo, args.ref), 0
    except ObservationError as exc:
        result, code = {"status": "NOT_VERIFIED", "reason": exc.code, **exc.details}, 2
    print(json.dumps(result, sort_keys=True))
    return code


if __name__ == "__main__":
    sys.exit(main())
