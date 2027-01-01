#!/usr/bin/env python3
"""Run an explicitly supplied check in a disposable checkout of an exact commit."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile


def git(repo, *args):
    return subprocess.check_output(['git', '-C', str(repo), *args], stderr=subprocess.DEVNULL)


def check(repo, revision, command):
    if not re.fullmatch(r'[0-9a-f]{40}', revision) or not command:
        return {'status': 'BLOCKED', 'reason': 'EXACT_COMMIT_AND_COMMAND_REQUIRED'}, 2
    try:
        repo = Path(repo).resolve(strict=True)
        if git(repo, 'rev-parse', '--verify', revision + '^{commit}').decode().strip() != revision:
            return {'status': 'BLOCKED', 'reason': 'COMMIT_MISMATCH'}, 2
        if git(repo, 'status', '--porcelain=v1', '--untracked-files=all'):
            return {'status': 'BLOCKED', 'reason': 'SOURCE_DIRTY'}, 2
        with tempfile.TemporaryDirectory(prefix='tessera-clean-checkout-') as tmp:
            dest = Path(tmp) / 'checkout'
            subprocess.run(['git', 'clone', '--no-local', '--no-checkout', '--', str(repo), str(dest)],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
            git(dest, 'checkout', '--detach', revision)
            if git(dest, 'rev-parse', 'HEAD').decode().strip() != revision or git(dest, 'status', '--porcelain=v1'):
                return {'status': 'BLOCKED', 'reason': 'CHECKOUT_MISMATCH'}, 2
            result = subprocess.run(command, cwd=dest, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return {'status': 'PASS' if result.returncode == 0 else 'CHECK_FAILED',
                    'revision': revision, 'command_exit': result.returncode,
                    'scope': 'DISPOSABLE_CHECKOUT'}, 0 if result.returncode == 0 else 1
    except (OSError, subprocess.SubprocessError, UnicodeError):
        return {'status': 'BLOCKED', 'reason': 'CHECKOUT_OR_COMMAND_UNAVAILABLE'}, 2


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', required=True, type=Path)
    parser.add_argument('--revision', required=True)
    parser.add_argument('command', nargs=argparse.REMAINDER)
    args = parser.parse_args()
    command = args.command[1:] if args.command[:1] == ['--'] else args.command
    result, code = check(args.repo, args.revision, command)
    print(json.dumps(result, sort_keys=True))
    return code


if __name__ == '__main__':
    sys.exit(main())
