"""Bound a history shard to exact observed Git refs and frozen object roots.

Candidate for TESSERA #165/#176. The caller supplies the existing trusted Git
runner, require function and blob metadata validator. No scanner, network or
persistent lock. This is a local checkout witness, not remote atomicity.
"""
from __future__ import annotations

import hashlib
import json
import argparse
import pathlib
import subprocess
import sys
import tempfile


MAX_REF_BYTES = 8 * 1024 * 1024
MAX_SNAPSHOT_BYTES = 65536


def observe(repo, env, *, git, require, oid, max_objects):
    worktrees = git(repo, env, "worktree", "list", "--porcelain", "-z")
    require(len(worktrees) <= MAX_REF_BYTES and
            sum(row.startswith(b"worktree ") for row in worktrees.split(b"\0")) == 1,
            "HISTORY_REF_WORKTREE_SCOPE")
    head = git(repo, env, "rev-parse", "--verify", "HEAD").strip().decode("ascii")
    require(oid.fullmatch(head) is not None, "HISTORY_SHARD_HEAD")
    raw = git(repo, env, "for-each-ref", "--sort=refname",
              "--format=%(refname)%00%(objectname)%00%(symref)")
    require(len(raw) <= MAX_REF_BYTES and (not raw or raw.endswith(b"\n")),
            "HISTORY_REF_FORMAT")
    rows = raw[:-1].split(b"\n") if raw else []
    require(len(rows) <= max_objects, "HISTORY_REF_LIMIT")
    names, roots = set(), {head}
    for row in rows:
        fields = row.split(b"\0")
        require(len(fields) == 3, "HISTORY_REF_FORMAT")
        name, raw_oid, symref = fields
        object_id = raw_oid.decode("ascii")
        require(name.startswith(b"refs/") and name not in names and
                (not symref or symref.startswith(b"refs/")) and
                len(object_id) == len(head) and oid.fullmatch(object_id) is not None,
                "HISTORY_REF_FORMAT")
        names.add(name)
        roots.add(object_id)
    # Hash only; names and raw refs never enter reports. Bind names, raw tag OIDs,
    # symbolic ref targets and HEAD, even when reachable blobs are unchanged.
    digest = hashlib.sha256(b"tessera-history-refs-v1\0" + head.encode("ascii") +
                            b"\0" + b"\n".join(sorted(rows))).hexdigest()
    return head, tuple(sorted(roots)), digest


def capture(repo, env, *, git, require, oid, max_objects, max_blobs, blob_metadata):
    require(git(repo, env, "rev-parse", "--is-shallow-repository").strip() == b"false",
            "HISTORY_SHALLOW_REPOSITORY")
    kwargs = dict(git=git, require=require, oid=oid, max_objects=max_objects)
    before = observe(repo, env, **kwargs)

    def ids(raw):
        result = raw.decode("ascii").splitlines()
        require(0 < len(result) <= max_objects and len(set(result)) == len(result) and
                all(oid.fullmatch(x) and len(x) == len(before[0]) for x in result),
                "HISTORY_OBJECT_INVENTORY_INVALID")
        return set(result)

    frozen = ids(git(repo, env, "rev-list", "--objects", "--no-object-names", "--stdin",
                     data=("\n".join(before[1]) + "\n").encode("ascii")))
    live = ids(git(repo, env, "rev-list", "--objects", "--all", "--no-object-names", "HEAD"))
    require(frozen == live, "HISTORY_REF_OBJECT_PARITY")
    raw = git(repo, env, "cat-file", "--batch-check=%(objectname) %(objecttype) %(objectsize)",
              data=("\n".join(sorted(frozen)) + "\n").encode("ascii"))
    blobs = blob_metadata(raw, frozen, max_blobs=max_blobs)
    require(observe(repo, env, **kwargs) == before, "HISTORY_REFS_CHANGED")
    return before[0], blobs, before[2]


def snapshot_digest(body):
    raw = json.dumps(body, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("ascii")
    return hashlib.sha256(raw).hexdigest()


def freeze(repo, env, *, git, require, oid, max_objects, max_blobs, blob_metadata):
    """Capture all observed roots after the existing live/frozen parity check."""
    kwargs = dict(git=git, require=require, oid=oid, max_objects=max_objects)
    head, _, digest = capture(repo, env, **kwargs, max_blobs=max_blobs, blob_metadata=blob_metadata)
    current, roots, observed_digest = observe(repo, env, **kwargs)
    require((current, observed_digest) == (head, digest), "HISTORY_REFS_CHANGED")
    body = {"schema_version": 1, "head": head, "roots": list(roots), "refs_sha256": digest}
    return {**body, "snapshot_sha256": snapshot_digest(body)}


def capture_frozen(repo, env, snapshot, *, git, require, oid, max_objects, max_blobs, blob_metadata):
    """Rebuild the immutable object inventory from a trusted same-run snapshot."""
    require(isinstance(snapshot, dict) and set(snapshot) ==
            {"schema_version", "head", "roots", "refs_sha256", "snapshot_sha256"}
            and type(snapshot["schema_version"]) is int and snapshot["schema_version"] == 1,
            "HISTORY_SNAPSHOT_FORMAT")
    body = {key: value for key, value in snapshot.items() if key != "snapshot_sha256"}
    require(snapshot_digest(body) == snapshot["snapshot_sha256"], "HISTORY_SNAPSHOT_DIGEST")
    head, roots, refs = snapshot["head"], snapshot["roots"], snapshot["refs_sha256"]
    require(isinstance(head, str) and oid.fullmatch(head) and isinstance(roots, list)
            and 0 < len(roots) <= max_objects and all(isinstance(x, str) and
            len(x) == len(head) and oid.fullmatch(x) for x in roots)
            and roots == sorted(set(roots)) and head in roots and isinstance(refs, str)
            and len(refs) == 64 and all(c in "0123456789abcdef" for c in refs),
            "HISTORY_SNAPSHOT_FORMAT")
    require(git(repo, env, "rev-parse", "--is-shallow-repository").strip() == b"false"
            and git(repo, env, "rev-parse", "--verify", "HEAD").strip().decode("ascii") == head,
            "HISTORY_SNAPSHOT_HEAD")
    worktrees = git(repo, env, "worktree", "list", "--porcelain", "-z")
    require(len(worktrees) <= MAX_REF_BYTES and
            sum(row.startswith(b"worktree ") for row in worktrees.split(b"\0")) == 1,
            "HISTORY_REF_WORKTREE_SCOPE")
    # A ref may disappear between independent CI checkouts. Never silently
    # drop its frozen root or substitute the current refs for the snapshot.
    root_input = ("\n".join(roots) + "\n").encode("ascii")
    checked = git(repo, env, "cat-file", "--batch-check=%(objectname) %(objecttype)",
                  data=root_input).decode("ascii").splitlines()
    require(len(checked) == len(roots), "HISTORY_SNAPSHOT_ROOT_FORMAT")
    for root, row in zip(roots, checked):
        fields = row.split()
        require(len(fields) == 2 and fields[0] == root, "HISTORY_SNAPSHOT_ROOT_FORMAT")
        require(fields[1] != "missing", "HISTORY_SNAPSHOT_ROOT_UNAVAILABLE")
        require(fields[1] in {"blob", "tree", "commit", "tag"}, "HISTORY_SNAPSHOT_ROOT_FORMAT")
    raw = git(repo, env, "rev-list", "--objects", "--no-object-names", "--stdin",
              data=root_input)
    ids = raw.decode("ascii").splitlines()
    require(0 < len(ids) <= max_objects and len(set(ids)) == len(ids)
            and all(len(x) == len(head) and oid.fullmatch(x) for x in ids)
            and set(roots) <= set(ids), "HISTORY_OBJECT_INVENTORY_INVALID")
    objects = set(ids)
    raw = git(repo, env, "cat-file", "--batch-check=%(objectname) %(objecttype) %(objectsize)",
              data=("\n".join(sorted(objects)) + "\n").encode("ascii"))
    # Bind every shard receipt to both the observed ref digest and the root list.
    return head, blob_metadata(raw, objects, max_blobs=max_blobs), snapshot["snapshot_sha256"]


def read_snapshot(path):
    with path.open("rb") as stream:
        raw = stream.read(MAX_SNAPSHOT_BYTES + 1)
    if len(raw) > MAX_SNAPSHOT_BYTES:
        raise ValueError("HISTORY_SNAPSHOT_LIMIT")

    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("HISTORY_SNAPSHOT_DUPLICATE")
            result[key] = value
        return result

    snapshot = json.loads(raw, object_pairs_hook=unique)
    if not isinstance(snapshot, dict):
        raise ValueError("HISTORY_SNAPSHOT_FORMAT")
    return snapshot


def main():
    # Import lazily because the history scanner also imports this module.
    import check_gitleaks_history as history

    parser = argparse.ArgumentParser(description="Freeze the observed local Git history roots")
    parser.add_argument("--repo", required=True, type=pathlib.Path)
    parser.add_argument("--expected-head", required=True)
    args = parser.parse_args()
    try:
        with tempfile.TemporaryDirectory(prefix="tessera-history-roots-") as tmp:
            env = history.fixture_env(pathlib.Path(tmp))
            env.update({"GIT_NO_LAZY_FETCH": "1", "CI": "true"})
            result = freeze(args.repo.resolve(strict=True), env, git=history.git,
                            require=history.require, oid=history.OID,
                            max_objects=history.MAX_OBJECTS, max_blobs=history.SHARDED_MAX_BLOBS,
                            blob_metadata=history.blob_metadata)
            history.require(result["head"] == args.expected_head, "HISTORY_SNAPSHOT_HEAD")
        raw = json.dumps(result, sort_keys=True, separators=(",", ":"), allow_nan=False)
        # CI passes the JSON as one environment value, below Linux's per-string limit.
        history.require(len(raw.encode("ascii")) <= MAX_SNAPSHOT_BYTES, "HISTORY_SNAPSHOT_LIMIT")
        print(raw)
    except history.InstallCheckError as exc:
        code = str(exc)
        allowed = {"HISTORY_BLOB_SIZE_LIMIT", "HISTORY_TOTAL_BYTES_LIMIT", "HISTORY_BLOB_COUNT_LIMIT"}
        print("BLOCKED: " + (code if code in allowed else "HISTORY_SNAPSHOT_FAILED"), file=sys.stderr)
        return 1
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError):
        print("BLOCKED: HISTORY_SNAPSHOT_FAILED", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
