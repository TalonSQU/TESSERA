#!/usr/bin/env python3
"""Summarize an authorized local Nginx access log without exposing requests."""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys

MAX_BYTES = 128 * 1024 * 1024
MAX_LINE = 16 * 1024
LINE = re.compile(rb'^\S+ \S+ \S+ \[[^\]\r\n]+\] "([^"\r\n]*)" ([1-5][0-9]{2}) ([0-9]+|-)(?:\s|$)')
METHODS = {b'GET', b'HEAD', b'POST', b'PUT', b'PATCH', b'DELETE', b'OPTIONS', b'CONNECT', b'TRACE'}


def signature(info):
    return (info.st_dev, info.st_ino, info.st_mode, info.st_nlink, info.st_size, info.st_mtime_ns)


def redirected(info):
    return stat.S_ISLNK(info.st_mode) or bool(getattr(info, 'st_file_attributes', 0) & 0x400)


def directory_identities(path):
    identities = []
    for directory in reversed(path.parents):
        info = directory.lstat()
        if redirected(info) or not stat.S_ISDIR(info.st_mode):
            raise ValueError('redirected path')
        identities.append((info.st_dev, info.st_ino))
    return identities


def summarize(path):
    path = Path(path).absolute()
    parents = directory_identities(path)
    info = path.lstat()
    if redirected(info) or not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > MAX_BYTES:
        raise ValueError('invalid file')
    digest, status, methods = hashlib.sha256(), Counter(), Counter()
    total = malformed = size = response_bytes = unknown_bytes = 0
    flags = os.O_RDONLY | getattr(os, 'O_BINARY', 0) | getattr(os, 'O_NOFOLLOW', 0)
    flags |= getattr(os, 'O_NONBLOCK', 0)
    with os.fdopen(os.open(path, flags), 'rb') as stream:
        if signature(os.fstat(stream.fileno())) != signature(info):
            raise ValueError('file changed')
        while line := stream.readline(MAX_LINE + 1):
            size += len(line)
            if len(line) > MAX_LINE or size > MAX_BYTES:
                raise ValueError('input limit')
            digest.update(line)
            match = LINE.match(line)
            if not match:
                malformed += 1
                continue
            request, code, sent = match.groups()
            method = request.split(b' ', 1)[0]
            methods[method.decode('ascii') if method in METHODS else 'OTHER'] += 1
            status[code.decode('ascii')] += 1
            if sent != b'-':
                if len(sent) > 20:
                    raise ValueError('invalid byte count')
                response_bytes += int(sent)
            else:
                unknown_bytes += 1
            total += 1
        if signature(os.fstat(stream.fileno())) != signature(info) or size != info.st_size:
            raise ValueError('file changed')
    after = path.lstat()
    if redirected(after) or signature(after) != signature(info) or directory_identities(path) != parents:
        raise ValueError('file changed')
    return {'schema_version': 1, 'source_sha256': digest.hexdigest(), 'parsed': total,
            'malformed': malformed, 'status': dict(sorted(status.items())),
            'methods': dict(sorted(methods.items())), 'response_bytes': response_bytes,
            'responses_without_byte_count': unknown_bytes,
            'coverage': 'PARTIAL' if malformed or not total else 'PARSED_INPUT',
            'limitations': ['No time, route, client or latency analysis', 'Source authenticity not verified']}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', required=True, type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(summarize(args.input), sort_keys=True, indent=2))
        return 0
    except (OSError, ValueError, OverflowError):
        print('BLOCKED: INVALID_LOG_INPUT', file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
