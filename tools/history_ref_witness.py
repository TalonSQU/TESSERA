"""Bound a history shard to exact observed Git refs and frozen object roots.

Candidate for TESSERA #165/#176. The caller supplies the existing trusted Git
runner, require function and blob metadata validator. No scanner, network or
persistent lock. This is a local checkout witness, not remote atomicity.
"""
from __future__ import annotations

import hashlib


MAX_REF_BYTES = 8 * 1024 * 1024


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
