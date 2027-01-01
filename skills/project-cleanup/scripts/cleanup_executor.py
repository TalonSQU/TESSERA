#!/usr/bin/env python3
"""Stage one reviewed regular file in-root and restore it without overwrite."""
from __future__ import annotations

import argparse
import errno
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import uuid

from cleanup_plan import PlanError, cross_identity, identity, identity_record, path_parts, read_record, root_marker, review_category
from inventory import InventoryError, ordinary_root, reparse

STORE = ".cleanup-quarantine"
PAYLOAD = "payload"
MANIFEST = "manifest.json"
MAX_PLAN_BYTES = 2 * 1024 * 1024
MAX_MANIFEST_BYTES = 16 * 1024
OPERATION_ID = re.compile(r"[0-9a-f]{32}\Z")


class ExecutionError(ValueError):
    def __init__(self, code, failure_kind=None):
        super().__init__(code)
        self.failure_kind = failure_kind


def failure_kind(error):
    # OS errors do not establish that an execution policy caused the denial.
    if not isinstance(error, OSError):
        return None
    if getattr(error, "winerror", None) in (32, 33):
        return "SHARING_OR_LOCK_VIOLATION"
    if isinstance(error, PermissionError) or error.errno in (errno.EACCES, errno.EPERM):
        return "ACCESS_DENIED"
    if error.errno in (errno.ENOTSUP, errno.EXDEV):
        return "FILESYSTEM_OPERATION_UNSUPPORTED"
    return "OS_ERROR"


def require(ok, code):
    if not ok:
        raise ExecutionError(code)


def same_planned_identity(actual, expected):
    return identity_record(actual) == expected


def same_moved_object(actual, expected):
    current = identity_record(actual)
    fields = ("device", "inode", "size", "mtime_ns", "type", "links", "birthtime_ns")
    return all(current.get(name) == expected.get(name) for name in fields)


def same_linked_object(actual, expected):
    current = identity_record(actual)
    fields = ("device", "inode", "size", "mtime_ns", "type", "birthtime_ns")
    return all(current.get(name) == expected.get(name) for name in fields)


def hash_open_file(path, expected=None, allowed_links=(1,), max_bytes=None):
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and not reparse(before) and before.st_nlink in allowed_links,
            "OBJECT_NOT_ORDINARY")
    if expected is not None:
        require(same_planned_identity(before, expected), "OBJECT_CHANGED")
    flags = (os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
             | getattr(os, "O_NONBLOCK", 0))
    fd = os.open(path, flags)
    try:
        opened = os.fstat(fd)
        require(stat.S_ISREG(opened.st_mode) and not reparse(opened) and opened.st_nlink in allowed_links,
                "OBJECT_CHANGED")
        require(cross_identity(opened) == cross_identity(before), "OBJECT_CHANGED")
        digest = hashlib.sha256()
        total = 0
        with os.fdopen(fd, "rb", closefd=False) as stream:
            while True:
                block = stream.read(1024 * 1024)
                if not block:
                    break
                total += len(block)
                require(max_bytes is None or total <= max_bytes, "OBJECT_TOO_LARGE")
                digest.update(block)
        after_fd, after_path = os.fstat(fd), path.lstat()
        require(identity(after_fd) == identity(opened) and identity(after_path) == identity(before),
                "OBJECT_CHANGED")
        return digest.hexdigest(), before
    finally:
        os.close(fd)


def root_and_parents(root, parts):
    base = root.lstat()
    require(stat.S_ISDIR(base.st_mode) and not reparse(base) and base.st_ino,
            "ROOT_CHANGED")
    current = root
    parents = []
    for part in parts[:-1]:
        current = current / part
        info = current.lstat()
        require(stat.S_ISDIR(info.st_mode) and not reparse(info)
                and info.st_dev == base.st_dev and info.st_ino, "PARENT_NOT_ORDINARY")
        try:
            (current / ".git").lstat()
        except FileNotFoundError:
            pass
        else:
            raise ExecutionError("NESTED_GIT_REFUSED")
        parents.append((current, identity(info)))
    target = current / parts[-1]
    info = target.lstat()
    require(stat.S_ISREG(info.st_mode) and not reparse(info) and info.st_nlink == 1
            and info.st_dev == base.st_dev and info.st_ino, "OBJECT_NOT_ORDINARY")
    return target, info, parents


def recheck_parents(parents):
    for path, expected in reversed(parents):
        try:
            require(identity(path.lstat()) == expected, "PARENT_CHANGED")
        except OSError:
            raise ExecutionError("PARENT_CHANGED") from None


def safe_store(root):
    store = root / STORE
    try:
        store.mkdir(mode=0o700)
    except FileExistsError:
        pass
    base = root.lstat()
    info = store.lstat()
    require(stat.S_ISDIR(info.st_mode) and not reparse(info) and info.st_dev == base.st_dev
            and info.st_ino, "QUARANTINE_STORE_INVALID")
    return store


def atomic_manifest(operation_dir, data):
    target = operation_dir / MANIFEST
    temp = operation_dir / (MANIFEST + ".tmp")
    payload = (json.dumps(data, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")
    require(len(payload) <= MAX_MANIFEST_BYTES, "MANIFEST_LIMIT")
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0)
    fd = os.open(temp, flags, 0o600)
    try:
        with os.fdopen(fd, "wb", closefd=False) as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(fd)
    finally:
        os.close(fd)
    os.replace(temp, target)


def verify_git_untracked(root, relative):
    from workspace_target import git_read_context
    try:
        command, env = git_read_context(root, user_excludes=True)
        command.insert(1, '--literal-pathspecs')
        result = subprocess.run(command + ['ls-files', '--others', '--exclude-standard', '-z', '--', relative],
                                env=env, capture_output=True, timeout=10)
    except (OSError, ValueError, subprocess.SubprocessError):
        raise ExecutionError('UNTRACKED_GIT_CHECK_FAILED') from None
    require(result.returncode == 0 and result.stdout == relative.encode('utf-8') + b'\0',
            'UNTRACKED_NOT_VERIFIED')


def verify_git_ignored(root, relative):
    from workspace_target import git_read_context
    try:
        command, env = git_read_context(root, user_excludes=True)
        result = subprocess.run(command + ['check-ignore', '--stdin', '-z'],
                                input=relative.encode('utf-8') + b'\0', env=env,
                                capture_output=True, timeout=10)
    except (OSError, ValueError, subprocess.SubprocessError):
        raise ExecutionError('IGNORED_GIT_CHECK_FAILED') from None
    require(result.returncode == 0 and result.stdout == relative.encode('utf-8') + b'\0',
            'IGNORED_NOT_VERIFIED')


def verify_source_state(root, relative, state):
    if state == 'UNTRACKED':
        verify_git_untracked(root, relative)
    else:
        verify_git_ignored(root, relative)


def load_manifest(root, operation_id):
    require(OPERATION_ID.fullmatch(operation_id) is not None, "OPERATION_ID_INVALID")
    op = root / STORE / operation_id
    store = (root / STORE).lstat()
    info = op.lstat()
    require(stat.S_ISDIR(store.st_mode) and not reparse(store)
            and stat.S_ISDIR(info.st_mode) and not reparse(info)
            and info.st_dev == store.st_dev, "OPERATION_DIR_INVALID")
    path = op / MANIFEST
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and not reparse(before) and before.st_nlink == 1
            and before.st_size <= MAX_MANIFEST_BYTES, "MANIFEST_INVALID")
    flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(path, flags)
    try:
        opened = os.fstat(fd)
        require(stat.S_ISREG(opened.st_mode) and not reparse(opened) and opened.st_nlink == 1
                and cross_identity(opened) == cross_identity(before), "MANIFEST_CHANGED")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            data = stream.read(MAX_MANIFEST_BYTES + 1)
        after_fd, after_path = os.fstat(fd), path.lstat()
        require(identity(after_fd) == identity(opened) and identity(after_path) == identity(before),
                "MANIFEST_CHANGED")
    finally:
        os.close(fd)
    after = path.lstat()
    require(identity(before) == identity(after) and len(data) == before.st_size, "MANIFEST_CHANGED")
    try:
        manifest = json.loads(data)
    except (UnicodeError, json.JSONDecodeError):
        raise ExecutionError("MANIFEST_INVALID") from None
    require(isinstance(manifest, dict) and manifest.get("schema_version") == 1
            and manifest.get("operation_id") == operation_id
            and manifest.get("state") in ("prepared", "staged", "restored"), "MANIFEST_INVALID")
    return op, manifest


def stage(root, plan_path, relative_path, confirmation):
    require(confirmation == relative_path, "EXPLICIT_PATH_CONFIRMATION_REQUIRED")
    root = ordinary_root(root)
    plan_info = plan_path.lstat()
    require(stat.S_ISREG(plan_info.st_mode) and not reparse(plan_info)
            and plan_info.st_nlink == 1 and plan_info.st_size <= MAX_PLAN_BYTES,
            "PLAN_FILE_INVALID")
    plan_data = plan_path.read_bytes()
    require(len(plan_data) == plan_info.st_size and identity(plan_path.lstat()) == identity(plan_info),
            "PLAN_FILE_CHANGED")
    try:
        report = json.loads(plan_data)
    except (UnicodeError, json.JSONDecodeError):
        raise ExecutionError("PLAN_INVALID") from None
    require(isinstance(report, dict) and report.get("status") == "OBSERVED"
            and report.get("private_details_complete") is True
            and isinstance(report.get("capture_sha256"), str), "PLAN_NOT_ACTIONABLE")
    parts, canonical = path_parts(relative_path.encode("utf-8"))
    require(canonical.split("/")[0] != STORE, "PATH_PROTECTED")
    matches = [item for item in report.get("private_review", [])
               if item.get("relative_path") == "/".join(parts)]
    require(len(matches) == 1 and isinstance(matches[0].get("identity"), dict), "PLAN_TARGET_MISSING")
    entry = matches[0]
    require(entry.get("category") == review_category(parts, canonical)
            and entry.get("category", "").startswith("review_"), "PATH_PROTECTED")
    source_state = entry.get("source_state", "IGNORED")
    require(source_state in ("IGNORED", "UNTRACKED"), "PLAN_SOURCE_INVALID")
    if source_state == "UNTRACKED":
        require(report.get("untracked_review_enabled") is True, "UNTRACKED_REVIEW_REQUIRED")
    target, info, parents = root_and_parents(root, parts)
    verify_source_state(root, relative_path, source_state)
    expected = entry["identity"]
    require(same_planned_identity(info, expected), "OBJECT_CHANGED")
    digest, _ = hash_open_file(target, expected)
    store = safe_store(root)
    operation_id = uuid.uuid4().hex
    operation_dir = store / operation_id
    operation_dir.mkdir(mode=0o700)
    payload = operation_dir / PAYLOAD
    manifest = {"schema_version": 1, "operation_id": operation_id, "state": "prepared",
                "relative_path": "/".join(parts), "identity": expected, "sha256": digest,
                "plan_capture_sha256": report["capture_sha256"]}
    atomic_manifest(operation_dir, manifest)
    marker = tuple(map(identity, root_marker(root)))
    recheck_parents(parents)
    current = target.lstat()
    require(same_planned_identity(current, expected), "OBJECT_CHANGED")
    require(not payload.exists(), "QUARANTINE_TARGET_EXISTS")
    try:
        # A hard link is a no-replace destination primitive on supported local
        # filesystems. If interrupted before unlinking the source, restore()
        # recognizes the two-link prepared state and can finish recovery.
        os.link(target, payload, follow_symlinks=False)
    except OSError as exc:
        raise ExecutionError("STAGE_FAILED", failure_kind(exc)) from None
    try:
        moved = payload.lstat()
        require(stat.S_ISREG(moved.st_mode) and not reparse(moved) and moved.st_nlink == 2
                and same_linked_object(moved, expected), "STAGED_OBJECT_CHANGED")
        source = target.lstat()
        require(stat.S_ISREG(source.st_mode) and not reparse(source) and source.st_nlink == 2
                and identity(source) == identity(moved), "SOURCE_CHANGED")
        actual_digest, _ = hash_open_file(payload, allowed_links=(2,))
        require(actual_digest == digest, "STAGED_CONTENT_CHANGED")
        require(tuple(map(identity, root_marker(root))) == marker, "ROOT_CHANGED")
        verify_source_state(root, relative_path, source_state)
        target.unlink()
        moved = payload.lstat()
        require(moved.st_nlink == 1 and same_moved_object(moved, expected), "STAGED_OBJECT_CHANGED")
        require(not target.exists(), "SOURCE_REAPPEARED")
        manifest["state"] = "staged"
        atomic_manifest(operation_dir, manifest)
    except (OSError, ExecutionError) as exc:
        # Leave the payload and prepared manifest in place for explicit recovery.
        raise ExecutionError("STAGE_NEEDS_RECOVERY", failure_kind(exc)) from None
    return {"status": "STAGED", "operation_id": operation_id, "logical_bytes": moved.st_size,
            "file_sha256": digest, "deletion_authorized": False,
            "physical_reclaimable_bytes": None}


def restore(root, operation_id):
    root = ordinary_root(root)
    op, manifest = load_manifest(root, operation_id)
    relative = manifest.get("relative_path")
    require(isinstance(relative, str), "MANIFEST_INVALID")
    parts, _ = path_parts(relative.encode("utf-8"))
    exists = target_exists(root, parts)
    if exists:
        parents = parents_for(root, parts)
        target = root.joinpath(*parts)
        target_info = target.lstat()
        if target_info.st_nlink != 2:
            target, _, parents = root_and_parents(root, parts)
        else:
            base = root.lstat()
            require(stat.S_ISREG(target_info.st_mode) and not reparse(target_info)
                    and target_info.st_dev == base.st_dev, "RESTORE_TARGET_CONFLICT")
    else:
        parents = parents_for(root, parts)
        target = root.joinpath(*parts)
    payload = op / PAYLOAD
    if exists and manifest.get("state") in ("prepared", "staged", "restored"):
        digest, info = hash_open_file(target, allowed_links=(1, 2))
        interrupted_link = payload_exists(op) and info.st_nlink == 2
        object_matches = (same_linked_object(info, manifest["identity"])
                          if interrupted_link else same_moved_object(info, manifest["identity"]))
        if digest == manifest.get("sha256") and object_matches:
            if manifest.get("state") != "restored":
                # A crash after no-clobber link creation can leave both names
                # pointing at the same file. Finish that interrupted restore.
                if interrupted_link:
                    payload_info = payload.lstat()
                    require(identity(payload_info) == identity(info)
                            and payload_info.st_nlink == 2 and info.st_nlink == 2,
                            "RESTORE_TARGET_CONFLICT")
                    payload.unlink()
                else:
                    require(info.st_nlink == 1, "RESTORE_TARGET_CONFLICT")
                manifest["state"] = "restored"
                atomic_manifest(op, manifest)
            return {"status": "RESTORED", "operation_id": operation_id, "already_restored": True}
        raise ExecutionError("RESTORE_TARGET_CONFLICT")
    require(not exists, "RESTORE_TARGET_EXISTS")
    info = payload.lstat()
    expected = manifest.get("identity")
    require(stat.S_ISREG(info.st_mode) and not reparse(info) and info.st_nlink == 1
            and isinstance(expected, dict) and same_moved_object(info, expected), "QUARANTINE_OBJECT_CHANGED")
    digest, _ = hash_open_file(payload)
    require(digest == manifest.get("sha256"), "QUARANTINE_CONTENT_CHANGED")
    marker = tuple(map(identity, root_marker(root)))
    recheck_parents(parents)
    try:
        # os.rename may replace a concurrently created destination on POSIX.
        # Creating a hard link is atomic and fails if target already exists.
        os.link(payload, target, follow_symlinks=False)
    except OSError as exc:
        raise ExecutionError("RESTORE_FAILED", failure_kind(exc)) from None
    try:
        digest_after, restored = hash_open_file(target, allowed_links=(2,))
        require(digest_after == digest and same_linked_object(restored, expected)
                and restored.st_nlink == 2, "RESTORE_VERIFY_FAILED")
        payload.unlink()
        restored = target.lstat()
        require(restored.st_nlink == 1 and same_moved_object(restored, expected),
                "RESTORE_VERIFY_FAILED")
        require(tuple(map(identity, root_marker(root))) == marker, "ROOT_CHANGED")
        manifest["state"] = "restored"
        atomic_manifest(op, manifest)
    except (OSError, ExecutionError) as exc:
        raise ExecutionError("RESTORE_NEEDS_RECOVERY", failure_kind(exc)) from None
    return {"status": "RESTORED", "operation_id": operation_id, "logical_bytes": restored.st_size}


def copy_fixture_bytes(reader, writer, size):
    require(isinstance(size, int) and 0 <= size <= 16 * 1024 * 1024, "OBJECT_TOO_LARGE")
    remaining = size
    while remaining:
        block = reader.read(min(1024 * 1024, remaining))
        require(bool(block), "SOURCE_CHANGED")
        writer.write(block)
        remaining -= len(block)
    require(not reader.read(1), "SOURCE_CHANGED")


def restore_untracked_fixture(root, capture_path, source_relative, destination_relative, expected_sha256, confirmation):
    """Restore content in a marked disposable fixture without removing the retained source."""
    require(confirmation == destination_relative, "EXPLICIT_PATH_CONFIRMATION_REQUIRED")
    require(isinstance(expected_sha256, str) and re.fullmatch(r"[0-9a-f]{64}", expected_sha256), "DIGEST_INVALID")
    root = ordinary_root(root)
    def root_identity():
        base, git_marker = root_marker(root)
        # Creating a root-level destination changes directory timestamps.
        return (base.st_dev, base.st_ino, stat.S_IFMT(base.st_mode)), identity(git_marker)
    try:
        marker = root_identity()
        fixture, _ = read_record(root / ".workspace-recovery-fixture")
    except OSError:
        raise ExecutionError("FIXTURE_MARKER_INVALID") from None
    require(fixture == b"TESSERA_DISPOSABLE_FIXTURE_V1\n", "FIXTURE_MARKER_INVALID")
    source_parts, _ = path_parts(source_relative.encode("utf-8"))
    dest_parts, dest_key = path_parts(destination_relative.encode("utf-8"))
    require(len(source_parts) == 3 and source_parts[:2] == (".tessera-local", "recovery"), "SOURCE_SCOPE_INVALID")
    require(review_category(dest_parts, dest_key) != "protected_hint" and dest_key.split("/")[0] != ".tessera-local", "DESTINATION_PROTECTED")
    ordinary_root(Path(capture_path).parent)
    capture, _ = read_record(Path(capture_path))
    from workspace_target import reported_git_status
    require(reported_git_status(capture) == "DIRTY_REPORTED"
            and b"?? " + destination_relative.encode("utf-8") in capture.split(b"\0"), "UNTRACKED_REPORT_REQUIRED")
    source, info, source_parents = root_and_parents(root, source_parts)
    require(info.st_size <= 16 * 1024 * 1024, "FIXTURE_SIZE_LIMIT")
    dest_parents = parents_for(root, dest_parts)
    dest = root.joinpath(*dest_parts)
    require(not target_exists(root, dest_parts), "RESTORE_TARGET_EXISTS")
    digest, _ = hash_open_file(source, max_bytes=16 * 1024 * 1024)
    require(digest == expected_sha256, "SOURCE_DIGEST_MISMATCH")
    recheck_parents(source_parents + dest_parents)
    def recheck_destination():
        # Creating the destination changes its parent directory's timestamps.
        for path, expected in dest_parents:
            current = path.lstat()
            require(stat.S_ISDIR(current.st_mode) and not reparse(current)
                    and (current.st_dev, current.st_ino) == expected[:2], "PARENT_CHANGED")
    require(root_identity() == marker and identity(source.lstat()) == identity(info),
            "ROOT_OR_SOURCE_CHANGED")
    flags = (os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
             | getattr(os, "O_NONBLOCK", 0))
    try:
        fd = os.open(source, flags)
        with os.fdopen(fd, "rb") as reader:
            opened = os.fstat(reader.fileno())
            require(cross_identity(opened) == cross_identity(info), "SOURCE_CHANGED")
            with dest.open("xb") as writer:
                copy_fixture_bytes(reader, writer, size=info.st_size)
            require(identity(os.fstat(reader.fileno())) == identity(opened), "SOURCE_CHANGED")
        recheck_parents(source_parents)
        recheck_destination()
        require(root_identity() == marker, "ROOT_CHANGED")
        source_digest, _ = hash_open_file(source, max_bytes=16 * 1024 * 1024)
        dest_digest, restored = hash_open_file(dest, max_bytes=16 * 1024 * 1024)
        require(identity(source.lstat()) == identity(info) and source_digest == dest_digest == expected_sha256,
                "RESTORE_VERIFY_FAILED")
    except (OSError, ExecutionError):
        # A partial destination is preserved for review. The source is never removed.
        raise ExecutionError("RESTORE_NEEDS_RECOVERY") from None
    return {"status": "RESTORED_FIXTURE", "logical_bytes": restored.st_size,
            "sha256": dest_digest, "source_preserved": True, "capture_binding": "NOT_VERIFIED",
            "metadata_restored": False, "deletion_authorized": False}


def target_exists(root, parts):
    try:
        parents_for(root, parts)
        root.joinpath(*parts).lstat()
        return True
    except FileNotFoundError:
        return False


def payload_exists(operation_dir):
    try:
        info = (operation_dir / PAYLOAD).lstat()
        return stat.S_ISREG(info.st_mode) and not reparse(info)
    except FileNotFoundError:
        return False


def parents_for(root, parts):
    current = root
    parents = []
    base = root.lstat()
    for part in parts[:-1]:
        current = current / part
        info = current.lstat()
        require(stat.S_ISDIR(info.st_mode) and not reparse(info) and info.st_dev == base.st_dev,
                "PARENT_NOT_ORDINARY")
        try:
            (current / ".git").lstat()
        except FileNotFoundError:
            pass
        else:
            raise ExecutionError("NESTED_GIT_REFUSED")
        parents.append((current, identity(info)))
    return parents


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    stage_parser = sub.add_parser("stage")
    stage_parser.add_argument("--root", type=Path, required=True)
    stage_parser.add_argument("--plan", type=Path, required=True)
    stage_parser.add_argument("--relative-path", required=True)
    stage_parser.add_argument("--confirm", required=True)
    restore_parser = sub.add_parser("restore")
    restore_parser.add_argument("--root", type=Path, required=True)
    restore_parser.add_argument("--operation-id", required=True)
    fixture_parser = sub.add_parser("restore-untracked-fixture")
    fixture_parser.add_argument("--root", type=Path, required=True)
    fixture_parser.add_argument("--status-capture", type=Path, required=True)
    fixture_parser.add_argument("--source", required=True)
    fixture_parser.add_argument("--destination", required=True)
    fixture_parser.add_argument("--sha256", required=True)
    fixture_parser.add_argument("--confirm-fixture", required=True)
    args = parser.parse_args()
    try:
        if args.command == "stage":
            result = stage(args.root, args.plan, args.relative_path, args.confirm)
        elif args.command == "restore":
            result = restore(args.root, args.operation_id)
        else:
            result = restore_untracked_fixture(args.root, args.status_capture, args.source, args.destination,
                                               args.sha256, args.confirm_fixture)
    except (ExecutionError, PlanError, InventoryError) as exc:
        result = {"status": "BLOCKED", "reason": "EXECUTION_REFUSED", "deletion_authorized": False}
        if isinstance(exc, ExecutionError):
            if str(exc) in ("STAGE_NEEDS_RECOVERY", "RESTORE_NEEDS_RECOVERY"):
                result["recovery_required"] = True
            if exc.failure_kind is not None:
                result.update(failure_kind=exc.failure_kind, policy_cause="NOT_VERIFIED")
        print(json.dumps(result, sort_keys=True))
        return 2
    except OSError as exc:
        print(json.dumps({"status": "BLOCKED", "reason": "FILESYSTEM_REFUSED", "failure_kind": failure_kind(exc),
                          "policy_cause": "NOT_VERIFIED", "deletion_authorized": False}, sort_keys=True))
        return 2
    except (ValueError, RuntimeError):
        print(json.dumps({"status": "BLOCKED", "reason": "EXECUTION_INPUT_INVALID",
                          "deletion_authorized": False}, sort_keys=True))
        return 2
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
