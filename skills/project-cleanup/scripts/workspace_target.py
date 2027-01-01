"""Read-only preflight for a proposed temporary workspace."""
import argparse
import json
import os
from pathlib import Path
import re
import stat
import subprocess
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


def valid_local_directory(name):
    return (isinstance(name, str) and name.startswith('.') and NAME.fullmatch(name[1:])
            and not name.endswith('.') and name.casefold() != '.git' and not DEVICE.fullmatch(name[1:])
            and category((name,)) != 'protected_hint')


def ordinary_git_marker(path):
    marker = present(path / '.git')
    return (marker is not None and not reparse(marker)
            and (stat.S_ISDIR(marker.st_mode) or stat.S_ISREG(marker.st_mode) and marker.st_nlink == 1))


def git_read_context(project, *, user_excludes=False):
    """Return a bounded read-only Git command bound to the explicit root."""
    project = ordinary_root(project)
    if not ordinary_git_marker(project):
        raise InventoryError('WORKSPACE_GIT_ROOT_UNVERIFIED')
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith('GIT_')}
    env.update(GIT_CONFIG_NOSYSTEM='1', GIT_OPTIONAL_LOCKS='0', GIT_TERMINAL_PROMPT='0')
    command = ['git', '-C', str(project), '-c', 'core.fsmonitor=false',
               '-c', 'core.untrackedCache=false']
    if not user_excludes:
        env['GIT_CONFIG_GLOBAL'] = os.devnull
        command.extend(['-c', 'core.excludesFile=' + os.devnull])
    try:
        root = subprocess.run(command + ['rev-parse', '--show-toplevel'], env=env,
                              capture_output=True, timeout=10)
        if root.returncode or not os.path.samefile(os.fsdecode(root.stdout.rstrip(b'\r\n')), project):
            raise InventoryError('WORKSPACE_GIT_ROOT_UNVERIFIED')
    except (OSError, subprocess.SubprocessError):
        raise InventoryError('WORKSPACE_GIT_CHECK_FAILED') from None
    return command, env


def verify_ignored(project, local_directory):
    """Verify a project-local Git ignore rule without listing or changing files."""
    if not valid_local_directory(local_directory):
        raise InventoryError('WORKSPACE_LOCAL_DIRECTORY_INVALID')
    project = ordinary_root(project)
    ordinary_root(project / local_directory)
    command, env = git_read_context(project)
    try:
        tracked = subprocess.run(command + ['ls-files', '--error-unmatch', '--', local_directory],
                                 env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10)
        if tracked.returncode == 0:
            raise InventoryError('WORKSPACE_TRACKED_CONTENT')
        if tracked.returncode != 1:
            raise InventoryError('WORKSPACE_GIT_CHECK_FAILED')
        ignored = subprocess.run(command + ['check-ignore', '--quiet', '--', local_directory + '/'],
                                 env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10)
        if ignored.returncode == 1:
            raise InventoryError('WORKSPACE_NOT_IGNORED')
        if ignored.returncode != 0:
            raise InventoryError('WORKSPACE_GIT_CHECK_FAILED')
    except (OSError, subprocess.SubprocessError):
        raise InventoryError('WORKSPACE_GIT_CHECK_FAILED') from None
    return 'VERIFIED_IGNORED'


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
    if not valid_local_directory(local_directory):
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
        project_is_git_root = external_root is None and ordinary_git_marker(project)
        if external_root is None and present(project / '.git') is not None and not project_is_git_root:
            raise InventoryError('WORKSPACE_GIT_ROOT_UNVERIFIED')
        if project_is_git_root and any(present(p / '.git') is not None for p in project.parents):
            git_read_context(project)
        reached_project = False
        for ancestor in (parent, *parent.parents):
            if has_profile_marker(ancestor):
                raise InventoryError('BROWSER_PROFILE_PROTECTED')
            if ancestor == project and external_root is None:
                reached_project = True
                continue
            if present(ancestor / '.git') is not None and not (reached_project and project_is_git_root):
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
    parser.add_argument('--verify-ignore', action='store_true', help='Verify project-local Git ignore and tracked paths')
    args = parser.parse_args()
    try:
        inspect_target(args.project, args.name, args.external_root, local_directory=args.local_directory)
        if args.verify_ignore and args.external_root is not None:
            raise InventoryError('WORKSPACE_ROOT_CONFLICT')
        ignore_status = verify_ignored(args.project, args.local_directory) if args.verify_ignore else 'NOT_VERIFIED'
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
                      'creation_authorized': False, 'atomic': False, 'ignore_status': ignore_status}))
    return 0


if __name__ == '__main__':
    sys.exit(main())
