#!/usr/bin/env python3
"""Compare a pinned self-use observation with local Git objects, read-only."""
import argparse
import hashlib
import hmac
import json
from pathlib import Path
import re
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills/project-audit/scripts"))
from git_inspector import InspectError, executable, query
sys.path.insert(0, str(ROOT / "skills/project-cleanup/scripts"))
from inventory import InventoryError, ordinary_root, reparse
from self_use_review import core

MAX_BYTES = 1024 * 1024
TIME_BUDGET = 120
OID = re.compile(r"[0-9a-f]{40}\Z")
SHA256 = re.compile(r"[0-9a-f]{64}\Z")
SKILL_PATH = re.compile(r"skills/[a-z0-9]+(?:-[a-z0-9]+)*/[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*\Z")


class SourceError(ValueError):
    pass


def require(condition, reason):
    if not condition:
        raise SourceError(reason)


def verify(repo, observation, expected_sha256, expected_commit):
    require(isinstance(expected_sha256, str) and SHA256.fullmatch(expected_sha256), "SOURCE_PIN_INVALID")
    require(isinstance(expected_commit, str) and OID.fullmatch(expected_commit), "SOURCE_COMMIT_INVALID")
    info = observation.lstat()
    require(not reparse(info) and observation.is_file(), "SOURCE_OBSERVATION_INVALID")
    with observation.open("rb") as stream:
        raw = stream.read(MAX_BYTES + 1)
    require(len(raw) <= MAX_BYTES and hmac.compare_digest(hashlib.sha256(raw).hexdigest(), expected_sha256),
            "SOURCE_OBSERVATION_PIN_MISMATCH")
    data = json.loads(raw, object_pairs_hook=core.unique_pairs)
    require(isinstance(data, dict) and data.get("source_commit") == expected_commit, "SOURCE_COMMIT_MISMATCH")
    blobs = data.get("source_blobs")
    require(isinstance(blobs, dict) and 0 < len(blobs) <= 64, "SOURCE_BLOBS_INVALID")
    for path, oid in blobs.items():
        require(isinstance(path, str) and len(path) <= 240 and SKILL_PATH.fullmatch(path)
                and all(part not in (".", "..") for part in path.split("/"))
                and isinstance(oid, str) and OID.fullmatch(oid), "SOURCE_BLOBS_INVALID")
    repo = ordinary_root(repo)
    git = executable()
    deadline = time.monotonic() + TIME_BUDGET
    def read(*args):
        require(time.monotonic() < deadline, "SOURCE_TIMEOUT")
        value = query(repo, git, *args)
        require(time.monotonic() < deadline, "SOURCE_TIMEOUT")
        return value
    top = read("rev-parse", "--show-toplevel").decode("utf-8").strip()
    require(Path(top).resolve(strict=True) == repo.resolve(strict=True), "SOURCE_REPO_MISMATCH")
    require(read("cat-file", "-t", expected_commit).strip() == b"commit", "SOURCE_COMMIT_INVALID")
    for path, oid in sorted(blobs.items()):
        entry = read("ls-tree", "-z", expected_commit, "--", path)
        expected = path.encode("utf-8")
        records = entry.split(b"\0")
        require(len(records) == 2 and records[1] == b"" and b"\t" in records[0], "SOURCE_BLOB_MISMATCH")
        meta, name = records[0].split(b"\t", 1)
        require(name == expected and meta in (b"100644 blob " + oid.encode(), b"100755 blob " + oid.encode()),
                "SOURCE_BLOB_MISMATCH")
        size = read("cat-file", "-s", oid).strip()
        require(size.isdigit() and int(size) <= MAX_BYTES, "SOURCE_BLOB_SIZE")
        content = read("cat-file", "blob", oid)
        require(len(content) == int(size), "SOURCE_BLOB_MISMATCH")
        git_bytes = b"blob " + str(len(content)).encode("ascii") + b"\0" + content
        require(hashlib.sha1(git_bytes, usedforsecurity=False).hexdigest() == oid, "SOURCE_BLOB_MISMATCH")
    return {"status": "GIT_BLOBS_MATCH", "source_commit": expected_commit, "matched_blobs": len(blobs),
            "source_authenticity": "NOT_VERIFIED", "execution": "NOT_VERIFIED",
            "native_activation": "NOT_VERIFIED"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--observation", type=Path, required=True)
    parser.add_argument("--expected-sha256", required=True)
    parser.add_argument("--expected-commit", required=True)
    args = parser.parse_args()
    try:
        result = verify(args.repo, args.observation, args.expected_sha256, args.expected_commit)
    except (SourceError, InspectError, InventoryError, OSError, ValueError, TypeError, RecursionError) as exc:
        reason = str(exc) if isinstance(exc, SourceError) else "SOURCE_INPUT_UNVERIFIED"
        print(json.dumps({"status": "BLOCKED", "reason": reason}, sort_keys=True))
        return 1
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
