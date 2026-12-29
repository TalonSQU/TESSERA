"""Create and complete explicitly requested producer runs without cleanup."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import stat
import sys
import time
import uuid

from archive_verification import open_regular
from inventory import ordinary_root, reparse
from recovery_manifest import unique

LABEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}\Z")
RUN = re.compile(r"[0-9a-f]{32}\Z")


def labels(owner, producer):
    if not all(type(v) is str and LABEL.fullmatch(v) for v in (owner, producer)):
        raise ValueError("INVALID_LABEL")


def write_new(path, data):
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
    with os.fdopen(os.open(path, flags, 0o600), "wb") as stream:
        stream.write(data)


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")


def read_marker(path):
    with open_regular(path) as source:
        if os.fstat(source.fileno()).st_nlink != 1:
            raise ValueError("MARKER_LINKED")
        data = source.read(4097)
    if len(data) > 4096:
        raise ValueError("MARKER_LIMIT")
    return json.loads(data.decode("utf-8"), object_pairs_hook=unique)


def run_directory(root, run_id):
    if type(run_id) is not str or not RUN.fullmatch(run_id):
        raise ValueError("INVALID_RUN_ID")
    path = root / ("run-" + run_id)
    info = path.lstat()
    if not stat.S_ISDIR(info.st_mode) or reparse(info) or info.st_dev != root.lstat().st_dev:
        raise ValueError("RUN_DIRECTORY_INVALID")
    return path


def create(root, owner, producer, disposable=False, now=None):
    labels(owner, producer)
    if type(disposable) is not bool:
        raise ValueError("INVALID_DISPOSABLE")
    now = int(time.time()) if now is None else now
    if type(now) is not int or not 0 <= now <= 2**63 - 1:
        raise ValueError("INVALID_TIME")
    root = ordinary_root(root)
    run_id = uuid.uuid4().hex
    path = root / ("run-" + run_id)
    created = False
    try:
        path.mkdir(mode=0o700)
        created = True
        run_directory(root, run_id)
        marker = dict(schema_version=1, run_id=run_id, owner=owner, producer=producer,
                      disposable=disposable, created_at=now)
        write_new(path / "owner.json", encoded(marker))
        write_new(path / "stdout.log", b"")
        write_new(path / "stderr.log", b"")
    except (OSError, ValueError):
        return {"status": "BLOCKED", "run_id": run_id if created else None,
                "partial_artifacts_retained": created, "deletion_authorized": False}
    return {"status": "CREATED", "run_id": run_id, "directory": path.name,
            "stdout": "stdout.log", "stderr": "stderr.log", "deletion_authorized": False}


def complete(root, run_id, owner, producer, now=None):
    labels(owner, producer)
    now = int(time.time()) if now is None else now
    if type(now) is not int or not 0 <= now <= 2**63 - 1:
        raise ValueError("INVALID_TIME")
    path = run_directory(ordinary_root(root), run_id)
    marker = read_marker(path / "owner.json")
    if (type(marker) is not dict or set(marker) != {"schema_version", "run_id", "owner", "producer",
            "disposable", "created_at"} or type(marker["schema_version"]) is not int
            or marker["schema_version"] != 1 or marker["run_id"] != run_id or marker["owner"] != owner
            or marker["producer"] != producer or type(marker["disposable"]) is not bool
            or type(marker["created_at"]) is not int or not 0 <= marker["created_at"] <= now):
        raise ValueError("MARKER_MISMATCH")
    for name in ("stdout.log", "stderr.log"):
        with open_regular(path / name) as log:
            if os.fstat(log.fileno()).st_nlink != 1:
                raise ValueError("LOG_LINKED")
    # An existing or partially written completion marker is never overwritten.
    write_new(path / "completed.json", encoded(dict(schema_version=1, run_id=run_id,
                                                    owner=owner, producer=producer, completed_at=now)))
    return {"status": "COMPLETED_REPORTED", "run_id": run_id, "deletion_authorized": False,
            "process_inactive": "NOT_VERIFIED"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    for action in ("create", "complete"):
        command = sub.add_parser(action)
        for field in ("root", "owner", "producer"):
            command.add_argument("--" + field, required=True)
        if action == "create":
            command.add_argument("--disposable", action="store_true")
        else:
            command.add_argument("--run-id", required=True)
    args = parser.parse_args()
    try:
        result = (create(args.root, args.owner, args.producer, args.disposable) if args.action == "create"
                  else complete(args.root, args.run_id, args.owner, args.producer))
        code = 0 if result["status"] != "BLOCKED" else 2
    except (ValueError, OSError, UnicodeError, RecursionError):
        result, code = {"status": "BLOCKED", "deletion_authorized": False}, 2
    print(json.dumps(result, sort_keys=True))
    return code


if __name__ == "__main__":
    sys.exit(main())
