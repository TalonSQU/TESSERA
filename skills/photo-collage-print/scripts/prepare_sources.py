#!/usr/bin/env python3
"""Prepare a local snapshot of explicitly supplied photo sources."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys

from batch_export import document, open_regular, save_manifest
from source_inventory import MAX_BYTES, MAX_FILES, inspect_sources
from verify_collage import hash_stream, identity

MAX_TOTAL_BYTES = 1024 * 1024 * 1024
EXTENSIONS = {'JPEG': 'jpg', 'PNG': 'png', 'TIFF': 'tiff', 'WEBP': 'webp'}


def check_no_links(path):
    path = Path(path).absolute()
    for part in (*reversed(path.parents), path):
        info = part.lstat()
        if stat.S_ISLNK(info.st_mode) or getattr(info, 'st_file_attributes', 0) & 0x400:
            raise ValueError('SOURCE_LINK')
    return path, info


def check_path(path):
    path, info = check_no_links(path)
    if not stat.S_ISREG(info.st_mode) or not 0 < info.st_size <= MAX_BYTES:
        raise ValueError('SOURCE_TYPE_OR_SIZE')
    return path, info.st_size


def safe_open(path):
    check_path(path)
    return open_regular(path)


def prepare(paths, destination, expected_count):
    paths = list(paths)
    if (type(expected_count) is not int or not 1 <= expected_count <= MAX_FILES or
            len(paths) != expected_count):
        raise ValueError('SOURCE_COUNT')
    checked = [check_path(path) for path in paths]
    paths = [path for path, _ in checked]
    if len(set(paths)) != len(paths) or sum(size for _, size in checked) > MAX_TOTAL_BYTES:
        raise ValueError('SOURCE_DUPLICATE_OR_LIMIT')
    inventory = inspect_sources(paths, expected_count=expected_count, opener=safe_open)
    if inventory['status'] != 'PASS':
        raise ValueError('SOURCE_INVENTORY')
    destination = Path(destination)
    _, info = check_no_links(destination.parent)
    if not stat.S_ISDIR(info.st_mode):
        raise ValueError('DESTINATION_PARENT')
    destination.mkdir(mode=0o700, exist_ok=False)
    manifest = {'schema_version': 1, 'status': 'RUNNING', 'sources': []}
    save_manifest(destination, manifest, False)
    try:
        total = 0
        for path, row in zip(paths, inventory['sources']):
            check_path(path)
            name = f"photo-{row['index']:03d}.{EXTENSIONS[row['format']]}"
            digest, size = hashlib.sha256(), 0
            with open_regular(path) as src, (destination / name).open('xb') as dst:
                before = identity(os.fstat(src.fileno()))
                while chunk := src.read(1024 * 1024):
                    size += len(chunk)
                    total += len(chunk)
                    if size > MAX_BYTES or total > MAX_TOTAL_BYTES:
                        raise ValueError('SOURCE_SIZE')
                    digest.update(chunk)
                    dst.write(chunk)
                if before != identity(os.fstat(src.fileno())) or before != identity(path.lstat()):
                    raise ValueError('SOURCE_CHANGED')
            if digest.hexdigest() != row['sha256']:
                raise ValueError('SOURCE_CHANGED')
            manifest['sources'].append({
                'file': name, 'bytes': size,
                **{key: row[key] for key in ('index', 'sha256', 'format', 'source_px',
                                             'oriented_px', 'exif_orientation', 'icc_sha256')}})
            save_manifest(destination, manifest, True)
    except (OSError, ValueError, KeyError):
        manifest['status'] = 'REVIEW'
        save_manifest(destination, manifest, True)
        return manifest
    if _verify(destination, running=True)['status'] != 'PASS':
        manifest['status'] = 'REVIEW'
        save_manifest(destination, manifest, True)
        return manifest
    manifest['status'] = 'COMPLETE'
    save_manifest(destination, manifest, True)
    return manifest


def _verify(destination, *, running=False):
    destination = Path(destination)
    try:
        _, info = check_no_links(destination)
        if not stat.S_ISDIR(info.st_mode):
            raise ValueError('SNAPSHOT_DIRECTORY')
        _, manifest = document(destination / 'manifest.json')
        if (not isinstance(manifest, dict) or type(manifest.get('schema_version')) is not int or
                manifest['schema_version'] != 1 or
                manifest.get('status') != ('RUNNING' if running else 'COMPLETE') or
                not isinstance(manifest.get('sources'), list) or not 1 <= len(manifest['sources']) <= MAX_FILES):
            raise ValueError('SNAPSHOT_MANIFEST')
        expected, hashes, total = {'manifest.json'}, set(), 0
        paths = []
        for index, row in enumerate(manifest['sources'], 1):
            if (not isinstance(row, dict) or type(row.get('index')) is not int or row['index'] != index or
                    row.get('format') not in EXTENSIONS or not isinstance(row.get('sha256'), str) or
                    not re.fullmatch(r'[0-9a-f]{64}', row['sha256']) or
                    row['sha256'] in hashes or type(row.get('bytes')) is not int or
                    not 0 < row['bytes'] <= MAX_BYTES):
                raise ValueError('SNAPSHOT_SOURCE')
            hashes.add(row['sha256'])
            total += row['bytes']
            if total > MAX_TOTAL_BYTES:
                raise ValueError('SNAPSHOT_SIZE')
            name = f"photo-{index:03d}.{EXTENSIONS[row['format']]}"
            if row.get('file') != name:
                raise ValueError('SNAPSHOT_PATH')
            expected.add(name)
            path, size = check_path(destination / name)
            paths.append(path)
            if size != row['bytes']:
                raise ValueError('SNAPSHOT_SIZE')
            with open_regular(path) as stream:
                if hash_stream(stream, MAX_BYTES) != row['sha256']:
                    raise ValueError('SNAPSHOT_HASH')
        with os.scandir(destination) as entries:
            found = set()
            for entry in entries:
                found.add(entry.name)
                if len(found) > len(expected):
                    raise ValueError('SNAPSHOT_EXTRA')
        if found != expected:
            raise ValueError('SNAPSHOT_ENTRIES')
        inventory = inspect_sources(paths, expected_count=len(paths), opener=safe_open)
        fields = ('index', 'sha256', 'format', 'source_px', 'oriented_px', 'exif_orientation', 'icc_sha256')
        if (inventory['status'] != 'PASS' or any(
                any(actual.get(key) != recorded.get(key) for key in fields)
                for actual, recorded in zip(inventory['sources'], manifest['sources']))):
            raise ValueError('SNAPSHOT_METADATA')
    except (OSError, ValueError, TypeError, KeyError):
        return {'status': 'REVIEW'}
    return {'status': 'PASS', 'sources': len(manifest['sources'])}


def verify(destination):
    return _verify(destination)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    create = commands.add_parser('prepare')
    create.add_argument('--destination', required=True, type=Path)
    create.add_argument('--expected-count', required=True, type=int)
    create.add_argument('photos', nargs='+', type=Path)
    check = commands.add_parser('verify')
    check.add_argument('destination', type=Path)
    args = parser.parse_args()
    try:
        result = (prepare(args.photos, args.destination, args.expected_count) if args.command == 'prepare'
                  else verify(args.destination))
    except (OSError, ValueError, ImportError):
        print('SOURCE_PREPARATION_REJECTED', file=sys.stderr)
        return 1
    print(json.dumps({'status': result['status']}))
    return 0 if result['status'] in ('COMPLETE', 'PASS') else 1


if __name__ == '__main__':
    sys.exit(main())
