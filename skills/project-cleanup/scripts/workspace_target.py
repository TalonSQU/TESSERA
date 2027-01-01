"""Read-only preflight for a proposed temporary workspace."""
import argparse
import json
from pathlib import Path
import os
import re
import stat
import sys
import unicodedata

from inventory import InventoryError, category, ordinary_root, reparse

NAME = re.compile(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,63}\Z')
DEVICE = re.compile(r'(?:CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\..*)?\Z', re.IGNORECASE)
PROFILE_MARKERS = ('SingletonLock', 'SingletonCookie', 'Local State', 'Preferences')
MAX_ENTRIES = 4096


def present(path):
    try:
        return path.lstat()
    except FileNotFoundError:
        return None


def directory_identity(info):
    return info.st_dev, info.st_ino, stat.S_IFMT(info.st_mode)


def key(name):
    return unicodedata.normalize('NFKC', name).casefold()


def has_profile_marker(path):
    return any(present(path / marker) is not None for marker in PROFILE_MARKERS)


def existing_reason(path, info):
    if reparse(info):
        return 'WORKSPACE_REDIRECTED'
    if not stat.S_ISDIR(info.st_mode):
        return 'WORKSPACE_EXISTS'
    if has_profile_marker(path):
        return 'BROWSER_PROFILE_PROTECTED'
    marker = present(path / '.git')
    if marker is not None:
        return 'WORKTREE_PROTECTED' if stat.S_ISREG(marker.st_mode) else 'REPOSITORY_PROTECTED'
    return 'WORKSPACE_EXISTS'


def reported_git_status(raw):
    """Classify an explicit porcelain v1 -z capture without asserting its origin."""
    from cleanup_plan import path_parts, rows
    try:
        records = iter(rows(raw))
        dirty = False
        for record in records:
            if len(record) < 4 or record[2:3] != b' ':
                return 'UNKNOWN'
            xy = record[:2]
            if xy != b'??' and (xy == b'  ' or any(c not in b' MTADRCU' for c in xy)):
                return 'UNKNOWN'
            path_parts(record[3:])
            if b'R' in xy or b'C' in xy:
                path_parts(next(records))
            dirty = True
        return 'DIRTY_REPORTED' if dirty else 'CLEAN_REPORTED'
    except (ValueError, StopIteration, TypeError):
        return 'UNKNOWN'


def inspect_target(project, name, external_root=None, *, local_directory='.tessera-local'):
    """Return an unused target after a bounded check. This grants no creation authority."""
    if not isinstance(name, str) or not NAME.fullmatch(name) or name.endswith('.') or DEVICE.fullmatch(name):
        raise InventoryError('WORKSPACE_NAME_INVALID')
    if (not isinstance(local_directory, str) or not local_directory.startswith('.')
            or not NAME.fullmatch(local_directory[1:]) or local_directory.endswith('.')
            or local_directory.casefold() == '.git' or DEVICE.fullmatch(local_directory[1:])
            or category((local_directory,)) == 'protected_hint'):
        raise InventoryError('WORKSPACE_LOCAL_DIRECTORY_INVALID')
    if external_root is not None and local_directory != '.tessera-local':
        raise InventoryError('WORKSPACE_ROOT_CONFLICT')
    try:
        project = ordinary_root(project)
        if external_root is None:
            parent = ordinary_root(project / local_directory)
        else:
            external_root = Path(external_root)
            if not external_root.is_absolute():
                raise InventoryError('EXTERNAL_ROOT_INVALID')
            parent = ordinary_root(external_root)
            if parent == project or project in parent.parents or parent in project.parents:
                raise InventoryError('EXTERNAL_ROOT_OVERLAP')
        before = parent.lstat()
        if not before.st_ino:
            raise InventoryError('WORKSPACE_IDENTITY_UNKNOWN')
        if external_root is None and before.st_dev != project.lstat().st_dev:
            raise InventoryError('WORKSPACE_VOLUME_CHANGED')
        for ancestor in (parent, *parent.parents):
            if has_profile_marker(ancestor):
                raise InventoryError('BROWSER_PROFILE_PROTECTED')
            if ancestor == project and external_root is None:
                continue
            if present(ancestor / '.git') is not None:
                raise InventoryError('WORKSPACE_PARENT_REPOSITORY')
        with os.scandir(parent) as entries:
            for index, entry in enumerate(entries):
                if index >= MAX_ENTRIES:
                    raise InventoryError('WORKSPACE_SCAN_LIMIT')
                if key(entry.name) == key(name):
                    path = parent / entry.name
                    info = path.lstat()
                    raise InventoryError(existing_reason(path, info))
        after = parent.lstat()
        if directory_identity(after) != directory_identity(before) or reparse(after):
            raise InventoryError('WORKSPACE_PARENT_CHANGED')
        return parent / name
    except OSError:
        raise InventoryError('WORKSPACE_METADATA_UNAVAILABLE') from None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--project', type=Path, required=True)
    parser.add_argument('--name', required=True)
    roots = parser.add_mutually_exclusive_group()
    roots.add_argument('--external-root', type=Path, help='Explicitly approved external parent')
    roots.add_argument('--local-directory', default='.tessera-local', help='Existing ignored project directory')
    parser.add_argument('--status-capture', type=Path, help='Explicit git status --porcelain=v1 -z capture')
    args = parser.parse_args()
    try:
        inspect_target(args.project, args.name, args.external_root, local_directory=args.local_directory)
    except (InventoryError, OSError) as exc:
        reason = str(exc) if isinstance(exc, InventoryError) else 'WORKSPACE_METADATA_UNAVAILABLE'
        result = {'status': 'BLOCKED', 'reason': reason, 'creation_authorized': False}
        if args.status_capture and reason in ('WORKTREE_PROTECTED', 'REPOSITORY_PROTECTED'):
            from cleanup_plan import read_record
            try:
                ordinary_root(args.status_capture.parent)
                raw, _ = read_record(args.status_capture)
                result['reported_git_status'] = reported_git_status(raw)
            except (ValueError, OSError):
                result['reported_git_status'] = 'UNKNOWN'
            result['capture_binding'] = 'NOT_VERIFIED'
        print(json.dumps(result))
        return 1
    if args.status_capture:
        print(json.dumps({'status': 'BLOCKED', 'reason': 'STATUS_WITHOUT_REPOSITORY',
                          'creation_authorized': False}))
        return 1
    print(json.dumps({'status': 'AVAILABLE', 'scope': 'EXTERNAL' if args.external_root else 'PROJECT',
                      'creation_authorized': False, 'atomic': False, 'ignore_status': 'NOT_VERIFIED'}))
    return 0


if __name__ == '__main__':
    sys.exit(main())
