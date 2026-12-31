#!/usr/bin/env python3
"""Read explicitly allowed local files and verify their declared coverage bytes.

Use a trusted stable snapshot. Metadata rechecks detect observed changes but do
not provide an atomic filesystem snapshot or a sandbox.
"""
import argparse
import base64
import json
import os
from pathlib import Path
import re
import stat
import sys

from coverage_ledger import (LedgerError, MAX_BYTES, MAX_FILES, fields, path_valid,
                             reconcile, require, unique)
from inventory import DEFAULT_EXCLUDED, is_redirect
from verify_coverage_bytes import MAX_CONTENT_BYTES, MAX_FILE_BYTES, verify

RESERVED = re.compile(r"(?:con|prn|aux|nul|conin\$|conout\$|(?:com|lpt)[1-9¹²³])\Z", re.I)


def signature(info):
    return (info.st_dev, info.st_ino, info.st_mode, info.st_size, info.st_mtime_ns)


def safe_path(name):
    if not path_valid(name):
        return False
    return all(part.casefold() not in DEFAULT_EXCLUDED and not part.endswith((" ", "."))
               and not any(c in '<>"|?*' for c in part)
               and not RESERVED.fullmatch(part.split('.')[0].rstrip(' '))
               for part in name.split('/'))


def directories(root, relative):
    chain = [*reversed(root.parents), root]
    current = root
    for part in relative.split('/')[:-1]:
        current = current / part
        chain.append(current)
    result = []
    for directory in chain:
        info = directory.lstat()
        require(not is_redirect(info) and stat.S_ISDIR(info.st_mode), "LOCAL_DIRECTORY_INVALID")
        result.append((info.st_dev, info.st_ino))
    return result


def read_verify(root, ledger, allowed_paths):
    """Verify only the exact separately allowed set of declared review paths."""
    summary = reconcile(ledger)
    require(not summary['missing_declarations'] and summary['scoped_denominator'] is not None,
            "LOCAL_LEDGER_INCOMPLETE")
    expected = {r['path'] for r in ledger['reviews']
                if r['kind'] in ('CONTENT_REVIEW', 'BINARY_REVIEW')}
    require(type(allowed_paths) is list and len(allowed_paths) <= MAX_FILES
            and all(safe_path(p) for p in allowed_paths)
            and len(set(allowed_paths)) == len(allowed_paths)
            and len({p.casefold() for p in allowed_paths}) == len(allowed_paths)
            and set(allowed_paths) == expected, "LOCAL_SCOPE_MISMATCH")
    sizes = {r['path']: r for r in ledger['inventory']['files']}
    require(all(sizes[p]['bytes'] <= MAX_FILE_BYTES for p in expected)
            and sum(sizes[p]['bytes'] for p in expected) <= MAX_CONTENT_BYTES, "CONTENT_LIMIT")
    root = Path(os.path.abspath(root))
    require(not (os.name == 'nt' and str(root).startswith('\\\\')), "LOCAL_ROOT_INVALID")
    contents = []
    try:
        # Validate root even when the declared review set is empty.
        directories(root, 'placeholder')
        root_device = root.lstat().st_dev
        for name in sorted(expected):
            before_dirs = directories(root, name)
            path = root.joinpath(*name.split('/'))
            before = path.lstat()
            require(not is_redirect(before) and stat.S_ISREG(before.st_mode)
                    and before.st_nlink == 1 and before.st_dev == root_device
                    and before.st_size == sizes[name]['bytes']
                    and before.st_mtime_ns == sizes[name]['mtime_ns'], "LOCAL_FILE_CHANGED")
            flags = os.O_RDONLY | getattr(os, 'O_BINARY', 0) | getattr(os, 'O_NOFOLLOW', 0)
            flags |= getattr(os, 'O_NONBLOCK', 0)
            with os.fdopen(os.open(path, flags), 'rb') as stream:
                require(signature(os.fstat(stream.fileno())) == signature(before), "LOCAL_FILE_CHANGED")
                raw = stream.read(MAX_FILE_BYTES + 1)
                require(signature(os.fstat(stream.fileno())) == signature(before), "LOCAL_FILE_CHANGED")
            after = path.lstat()
            require(not is_redirect(after) and signature(after) == signature(before)
                    and directories(root, name) == before_dirs, "LOCAL_FILE_CHANGED")
            require(len(raw) <= MAX_FILE_BYTES, "CONTENT_LIMIT")
            contents.append({'path': name, 'base64': base64.b64encode(raw).decode('ascii')})
    except OSError:
        raise LedgerError("LOCAL_FILE_UNAVAILABLE") from None
    return {**verify({'ledger': ledger, 'contents': contents}),
            'local_read': 'DECLARED_PATHS_ONLY', 'atomic_snapshot': 'NOT_VERIFIED'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    args = parser.parse_args()
    try:
        raw = sys.stdin.buffer.read(MAX_BYTES + 1)
        require(len(raw) <= MAX_BYTES, 'INPUT_LIMIT')
        data = json.loads(raw.decode('utf-8'), object_pairs_hook=unique)
        fields(data, {'ledger', 'allowed_paths'})
        result = read_verify(args.root, data['ledger'], data['allowed_paths'])
        code = 0 if result['status'] == 'BYTES_MATCH' else 1
    except LedgerError as exc:
        result, code = {'status': 'BLOCKED', 'reason': str(exc)}, 2
    except (ValueError, UnicodeError, RecursionError, OSError, TypeError, KeyError):
        result, code = {'status': 'BLOCKED', 'reason': 'INPUT_INVALID'}, 2
    print(json.dumps(result, sort_keys=True))
    return code


if __name__ == '__main__':
    sys.exit(main())
