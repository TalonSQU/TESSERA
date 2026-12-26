#!/usr/bin/env python3
"""Export and restore verified collage snapshots in new local directories."""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import hashlib
import json
import math
import os
from pathlib import Path
import re
import stat
import sys

import collage
import color_management
import validate_template as templates
import verify_collage as verifier
from source_inventory import inspect_sources

ID = re.compile(r'[a-z][a-z0-9-]{0,47}\Z')
HASH = re.compile(r'[0-9a-f]{64}\Z')
FORMATS = {'png', 'jpg', 'tiff'}


def regular(path):
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or getattr(info, 'st_file_attributes', 0) & 0x400:
        raise ValueError('FILE_LINK_OR_TYPE')
    return path


@contextmanager
def open_regular(path):
    before = regular(path).lstat()
    flags = (os.O_RDONLY | getattr(os, 'O_BINARY', 0) | getattr(os, 'O_NOFOLLOW', 0) |
             getattr(os, 'O_NONBLOCK', 0))
    fd = os.open(path, flags)
    with os.fdopen(fd, 'rb') as stream:
        opened = os.fstat(stream.fileno())
        if (not stat.S_ISREG(opened.st_mode) or
                verifier.identity(before) != verifier.identity(opened) or
                verifier.identity(regular(path).lstat()) != verifier.identity(opened)):
            raise ValueError('FILE_CHANGED')
        yield stream


def document(path):
    with open_regular(path) as stream:
        raw = stream.read(templates.MAX_BYTES + 1)
    return raw, templates.load(raw)


def relative_file(base, value):
    if not isinstance(value, str) or len(value) > 240:
        raise ValueError('LAYOUT_PATH')
    parts = value.split('/')
    if any(not re.fullmatch(r'[A-Za-z0-9_-][A-Za-z0-9._-]*', p) or p.endswith('.') or
           templates.DEVICE.fullmatch(p) for p in parts):
        raise ValueError('LAYOUT_PATH')
    path = base
    for part in parts:
        path /= part
        info = path.lstat()
        if stat.S_ISLNK(info.st_mode) or getattr(info, 'st_file_attributes', 0) & 0x400:
            raise ValueError('LAYOUT_LINK')
    return regular(path)


def preflight(spec, base, *, allow_crop=False):
    if (not isinstance(spec, dict) or set(spec) - {'size_mm', 'dpi', 'frames', 'background', 'background_color',
                                                  'overwrite', 'allow_reuse', 'color_management'} or
            spec.get('overwrite') or spec.get('allow_reuse')):
        raise ValueError('LAYOUT_OPTIONS')
    size, dpi, frames = spec.get('size_mm'), spec.get('dpi', 300), spec.get('frames')
    if (not isinstance(size, list) or len(size) != 2 or
            any(type(v) not in (int, float) or not 10 <= v <= 2000 for v in size) or
            type(dpi) is not int or not 72 <= dpi <= 1200 or
            not isinstance(frames, list) or not 2 <= len(frames) <= 20):
        raise ValueError('LAYOUT_FIELDS')
    width, height = (round(v / 25.4 * dpi) for v in size)
    if width * height > verifier.MAX_OUTPUT_PIXELS:
        raise ValueError('LAYOUT_PIXEL_LIMIT')
    paths, rectangles, physical = [], [], []
    for frame in frames:
        if (not isinstance(frame, dict) or set(frame) - {'image', 'rect_mm', 'fit', 'matte'} or
                not isinstance(frame.get('image'), str) or not frame['image'] or
                frame.get('fit', 'contain') not in ('contain', 'cover')):
            raise ValueError('FRAME_FIELDS')
        if frame.get('fit') == 'cover' and allow_crop is not True:
            raise ValueError('CROP_CONSENT_REQUIRED')
        rect = frame.get('rect_mm')
        if (not isinstance(rect, list) or len(rect) != 4 or
                any(type(v) not in (int, float) or not -2000 <= v <= 2000 or not math.isfinite(v) for v in rect)):
            raise ValueError('FRAME_RECT')
        x, y, w, h = rect
        if x < 0 or y < 0 or w <= 0 or h <= 0 or x + w > size[0] or y + h > size[1]:
            raise ValueError('FRAME_BOUNDS')
        if any(x < a + c and a < x + w and y < b + d and b < y + h for a, b, c, d in physical):
            raise ValueError('FRAME_OVERLAP')
        physical.append((x, y, w, h))
        px, py, pw, ph = (round(v / 25.4 * dpi) for v in rect)
        if pw <= 0 or ph <= 0 or px + pw > width or py + ph > height:
            raise ValueError('FRAME_PIXELS')
        if any(px < a + c and a < px + pw and py < b + d and b < py + ph for a, b, c, d in rectangles):
            raise ValueError('FRAME_OVERLAP')
        rectangles.append((px, py, pw, ph))
        paths.append(relative_file(base, frame['image']))
    inventory = inspect_sources(paths)
    if inventory['status'] != 'PASS':
        raise ValueError('SOURCE_INVENTORY')
    background_hash = None
    if spec.get('background'):
        background = inspect_sources([relative_file(base, spec['background'])])
        if background['status'] != 'PASS':
            raise ValueError('BACKGROUND_INVENTORY')
        background_hash = background['sources'][0]['sha256']
    target_hash = None
    if 'color_management' in spec:
        options = spec['color_management']
        if not isinstance(options, dict) or 'target_icc' not in options:
            raise ValueError('ICC_OPTIONS')
        relative_file(base, options['target_icc'])
        target_hash = color_management.load_config(options, base)['record']['target_sha256']
    return [row['sha256'] for row in inventory['sources']], background_hash, target_hash


def save_manifest(destination, value, overwrite):
    payload = (json.dumps(value, indent=2, sort_keys=True) + '\n').encode('utf-8')
    collage.publish_file(destination / 'manifest.json', lambda p: p.write_bytes(payload), overwrite)


def build(plan_path, destination, *, allow_crop=False):
    plan_path, destination = Path(plan_path), Path(destination)
    _, plan = document(plan_path)
    if (not isinstance(plan, dict) or set(plan) != {'schema_version', 'jobs'} or
            type(plan['schema_version']) is not int or plan['schema_version'] != 1):
        raise ValueError('BATCH_PLAN')
    jobs = plan['jobs']
    if not isinstance(jobs, list) or not 1 <= len(jobs) <= 20:
        raise ValueError('BATCH_JOBS')
    names = set()
    for job in jobs:
        if (not isinstance(job, dict) or set(job) != {'id', 'layout', 'format'} or
                not isinstance(job['id'], str) or not ID.fullmatch(job['id']) or templates.DEVICE.fullmatch(job['id']) or
                job['id'] in names or not isinstance(job['format'], str) or job['format'] not in FORMATS or
                not isinstance(job['layout'], str)):
            raise ValueError('BATCH_JOB')
        names.add(job['id'])
    destination.mkdir(exist_ok=False)
    manifest = {'schema_version': 1, 'status': 'RUNNING', 'visual_qa': 'NOT_VERIFIED', 'jobs': []}
    save_manifest(destination, manifest, False)
    for job in jobs:
        row = {'id': job['id'], 'format': job['format'], 'status': 'REVIEW'}
        manifest['jobs'].append(row)
        try:
            layout_path = relative_file(plan_path.parent, job['layout'])
            raw, spec = document(layout_path)
            row['layout_sha256'] = hashlib.sha256(raw).hexdigest()
            source_hashes, background_hash, target_hash = preflight(spec, layout_path.parent, allow_crop=allow_crop)
            image = destination / (job['id'] + '.' + job['format'])
            report = destination / (job['id'] + '.report.json')
            collage.compose(spec, layout_path.parent, image, report)
            report_raw, report_value = document(report)
            if ([entry.get('sha256') for entry in report_value['sources']] != source_hashes or
                    report_value.get('background_sha256') != background_hash or
                    (report_value.get('color_management') or {}).get('target_sha256') != target_hash):
                raise ValueError('SOURCE_CHANGED')
            result = verifier.verify(spec, report_value, layout_path.parent, image,
                                     expected_count=len(spec['frames']))
            row['verification'] = result['status']
            if result['status'] == 'PASS':
                image_hash = verifier.file_hash(image, verifier.MAX_OUTPUT_BYTES)
                report_hash = verifier.file_hash(report, templates.MAX_BYTES)
                if (image_hash != report_value.get('output_sha256') or
                        report_hash != hashlib.sha256(report_raw).hexdigest()):
                    raise ValueError('ARTIFACT_CHANGED')
                row['artifacts'] = {image.name: image_hash, report.name: report_hash}
                row['status'] = 'PASS'
        except (OSError, ValueError, RuntimeError, ImportError, KeyError, TypeError):
            row['error'] = 'JOB_FAILED'
        save_manifest(destination, manifest, True)
    manifest['status'] = 'COMPLETE' if all(row['status'] == 'PASS' for row in manifest['jobs']) else 'REVIEW'
    save_manifest(destination, manifest, True)
    return manifest


def restore(source, destination):
    source, destination = Path(source), Path(destination)
    raw, manifest = document(source / 'manifest.json')
    if (not isinstance(manifest, dict) or type(manifest.get('schema_version')) is not int or manifest['schema_version'] != 1 or
            manifest.get('status') != 'COMPLETE' or not isinstance(manifest.get('jobs'), list) or
            not 1 <= len(manifest['jobs']) <= 20):
        raise ValueError('SNAPSHOT_INCOMPLETE')
    artifacts, names = {}, set()
    for job in manifest['jobs']:
        if (not isinstance(job, dict) or job.get('status') != 'PASS' or
                job.get('verification') != 'PASS' or not isinstance(job.get('id'), str) or
                not ID.fullmatch(job['id']) or templates.DEVICE.fullmatch(job['id']) or job['id'] in names or
                not isinstance(job.get('format'), str) or job['format'] not in FORMATS or
                not isinstance(job.get('layout_sha256'), str) or not HASH.fullmatch(job['layout_sha256'])):
            raise ValueError('SNAPSHOT_JOB')
        names.add(job['id'])
        expected = {job['id'] + '.' + job['format'], job['id'] + '.report.json'}
        recorded = job.get('artifacts')
        if not isinstance(recorded, dict) or set(recorded) != expected:
            raise ValueError('SNAPSHOT_ARTIFACTS')
        for name, digest in recorded.items():
            if not isinstance(digest, str) or not HASH.fullmatch(digest):
                raise ValueError('SNAPSHOT_HASH')
            path = regular(source / name)
            limit = templates.MAX_BYTES if name.endswith('.report.json') else verifier.MAX_OUTPUT_BYTES
            with open_regular(path) as stream:
                if verifier.hash_stream(stream, limit) != digest:
                    raise ValueError('SNAPSHOT_HASH')
            artifacts[name] = (digest, limit)
    destination.mkdir(exist_ok=False)
    for name, (expected, limit) in artifacts.items():
        digest, size = hashlib.sha256(), 0
        with open_regular(source / name) as src, (destination / name).open('xb') as dst:
            while chunk := src.read(1024 * 1024):
                size += len(chunk)
                if size > limit:
                    raise ValueError('SNAPSHOT_SIZE')
                digest.update(chunk)
                dst.write(chunk)
        if digest.hexdigest() != expected:
            raise ValueError('SNAPSHOT_CHANGED')
    with (destination / 'manifest.json').open('xb') as stream:
        stream.write(raw)
    return {'status': 'RESTORED', 'jobs': len(manifest['jobs']), 'visual_qa': 'NOT_VERIFIED'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    create = commands.add_parser('build')
    create.add_argument('plan', type=Path)
    create.add_argument('destination', type=Path)
    create.add_argument('--allow-crop', action='store_true')
    recover = commands.add_parser('restore')
    recover.add_argument('source', type=Path)
    recover.add_argument('destination', type=Path)
    args = parser.parse_args()
    try:
        result = (build(args.plan, args.destination, allow_crop=args.allow_crop) if args.command == 'build'
                  else restore(args.source, args.destination))
    except (OSError, ValueError, RuntimeError, ImportError, KeyError, TypeError):
        print('BATCH_INVALID_OR_DESTINATION_UNAVAILABLE', file=sys.stderr)
        return 1
    print(json.dumps({'status': result['status']}, indent=2))
    return 0 if result['status'] in ('COMPLETE', 'RESTORED') else 1


if __name__ == '__main__':
    sys.exit(main())
