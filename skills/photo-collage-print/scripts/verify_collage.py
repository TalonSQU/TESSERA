#!/usr/bin/env python3
"""Verify technical consistency of a rendered collage and its report."""
from __future__ import annotations

import argparse
import hashlib
import math
from numbers import Real
import os
from pathlib import Path
import stat
import sys
import warnings
import json

import validate_template as templates
import color_management
from source_inventory import inspect_sources

MAX_OUTPUT_BYTES = 512 * 1024 * 1024
MAX_OUTPUT_PIXELS = 50_000_000


def hash_stream(stream, limit):
    digest, size = hashlib.sha256(), 0
    while chunk := stream.read(1024 * 1024):
        size += len(chunk)
        if size > limit:
            raise ValueError('FILE_LIMIT')
        digest.update(chunk)
    return digest.hexdigest()


def file_hash(path, limit):
    if not path.is_file():
        raise OSError('FILE_NOT_REGULAR')
    with path.open('rb') as stream:
        return hash_stream(stream, limit)


def identity(info):
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns)


def verify(spec, report, base, image_path, *, expected_count=None):
    if not isinstance(spec, dict) or not isinstance(report, dict):
        raise ValueError('DOCUMENT_TYPE')
    size, dpi, frames = spec.get('size_mm'), spec.get('dpi', 300), spec.get('frames')
    if (not isinstance(size, list) or len(size) != 2 or
            any(type(v) not in (int, float) or not 10 <= v <= 2000 or not math.isfinite(v) for v in size)
            or type(dpi) is not int or not 72 <= dpi <= 1200 or
            not isinstance(frames, list) or not 2 <= len(frames) <= 20):
        raise ValueError('LAYOUT_FIELDS')
    if expected_count is not None and (type(expected_count) is not int or not 2 <= expected_count <= 20):
        raise ValueError('EXPECTED_COUNT')
    pixel = lambda v: round(v / 25.4 * dpi)
    width, height = map(pixel, size)
    if width * height > MAX_OUTPUT_PIXELS:
        raise ValueError('OUTPUT_PIXEL_LIMIT')
    issues, rects, physical_rects, paths = set(), [], [], []
    for frame in frames:
        if (not isinstance(frame, dict) or not {'image', 'rect_mm'} <= set(frame) or
                set(frame) - {'image', 'rect_mm', 'fit', 'matte'} or
                not isinstance(frame['image'], str) or not frame['image'] or
                frame.get('fit', 'contain') not in ('contain', 'cover')):
            raise ValueError('FRAME_FIELDS')
        rect = frame['rect_mm']
        if (not isinstance(rect, list) or len(rect) != 4 or
                any(type(v) not in (int, float) or abs(v) > 2000 or not math.isfinite(v) for v in rect)):
            raise ValueError('FRAME_RECT')
        x, y, w, h = map(pixel, rect)
        mx, my, mw, mh = rect
        if mx < 0 or my < 0 or mw <= 0 or mh <= 0 or mx + mw > size[0] or my + mh > size[1]:
            issues.add('SLOT_BOUNDS')
        if any(mx < a + c and a < mx + mw and my < b + d and b < my + mh
               for a, b, c, d in physical_rects):
            issues.add('SLOT_OVERLAP')
        physical_rects.append(rect)
        if x < 0 or y < 0 or w <= 0 or h <= 0 or x + w > width or y + h > height:
            issues.add('SLOT_BOUNDS')
        if any(x < a + c and a < x + w and y < b + d and b < y + h for a, b, c, d in rects):
            issues.add('SLOT_OVERLAP')
        rects.append((x, y, w, h))
        paths.append((Path(base) / frame['image']).resolve())
    if len(set(paths)) != len(paths):
        issues.add('DUPLICATE_SOURCE')
    if expected_count is not None and len(frames) != expected_count:
        issues.add('PHOTO_COUNT')
    inventory = inspect_sources(paths)
    if inventory['status'] != 'PASS':
        issues.add('SOURCE_INVENTORY')
    sources = report.get('sources')
    if not isinstance(sources, list) or len(sources) != len(frames):
        issues.add('REPORT_SOURCE_COUNT')
        sources = []
    if report.get('photos') != len(frames) or report.get('size_mm') != size or report.get('dpi') != dpi:
        issues.add('REPORT_LAYOUT')
    if report.get('status') != 'RENDERED_NOT_VISUALLY_VERIFIED':
        issues.add('REPORT_STATUS')
    if report.get('pixel_size') != [width, height]:
        issues.add('REPORT_DIMENSIONS')
    for frame, path, rect, source, recorded in zip(frames, paths, rects, inventory['sources'], sources):
        if not isinstance(recorded, dict):
            issues.add('REPORT_SOURCE')
            continue
        if source.get('sha256') != recorded.get('sha256'):
            issues.add('SOURCE_HASH')
        if source.get('oriented_px') != recorded.get('source_px'):
            issues.add('SOURCE_DIMENSIONS')
        if not isinstance(recorded.get('file'), str) or Path(recorded['file']).resolve() != path:
            issues.add('SOURCE_ORDER')
        fit = frame.get('fit', 'contain')
        if recorded.get('rect_px') != list(rect) or recorded.get('fit') != fit or recorded.get('cropped') != (fit == 'cover'):
            issues.add('REPORT_FRAME')
        dimensions = source.get('oriented_px')
        if dimensions:
            _, _, fw, fh = frame['rect_mm']
            scale = (min if fit == 'contain' else max)(fw / dimensions[0], fh / dimensions[1])
            if scale <= 0 or 25.4 / scale < dpi:
                issues.add('LOW_SOURCE_DPI')
    if spec.get('background'):
        try:
            bg_hash = file_hash(Path(base) / spec['background'], 64 * 1024 * 1024)
        except (OSError, ValueError, TypeError):
            bg_hash = None
            issues.add('BACKGROUND_SOURCE')
        if bg_hash != report.get('background_sha256'):
            issues.add('BACKGROUND_HASH')
    elif report.get('background_sha256') is not None:
        issues.add('BACKGROUND_HASH')
    image_path = Path(image_path)
    protected = list(paths)
    target = (color_management.load_config(spec['color_management'], base)
              if 'color_management' in spec else None)
    if target:
        protected.append(target['path'])
        if report.get('color_management') != target['record']:
            issues.add('ICC_REPORT')
    elif 'color_management' in report:
        issues.add('ICC_REPORT')
    if isinstance(spec.get('background'), str) and spec['background']:
        protected.append(Path(base) / spec['background'])
    for path in protected:
        try:
            if image_path.resolve() == path.resolve() or (image_path.exists() and path.exists() and image_path.samefile(path)):
                issues.add('OUTPUT_ALIASES_SOURCE')
        except OSError:
            issues.add('ALIAS_CHECK_UNAVAILABLE')
    from PIL import Image
    try:
        if not image_path.is_file():
            raise OSError('OUTPUT_NOT_REGULAR')
        with image_path.open('rb') as stream:
            before = os.fstat(stream.fileno())
            if not stat.S_ISREG(before.st_mode):
                raise OSError('OUTPUT_NOT_REGULAR')
            actual_hash = hash_stream(stream, MAX_OUTPUT_BYTES)
            if actual_hash != report.get('output_sha256'):
                issues.add('OUTPUT_HASH')
            stream.seek(0)
            try:
                with warnings.catch_warnings():
                    warnings.simplefilter('error', Image.DecompressionBombWarning)
                    with Image.open(stream, formats=('PNG', 'JPEG', 'TIFF')) as image:
                        if target and image.info.get('icc_profile') != target['raw']:
                            issues.add('OUTPUT_ICC')
                        if image.size != (width, height) or image.width * image.height > MAX_OUTPUT_PIXELS:
                            issues.add('OUTPUT_DIMENSIONS')
                        if getattr(image, 'n_frames', 1) != 1:
                            issues.add('OUTPUT_FRAMES')
                        density = image.info.get('dpi')
                        if (not isinstance(density, (tuple, list)) or len(density) != 2 or
                                any(not isinstance(v, Real) or not math.isfinite(v) or abs(v - dpi) > 1 for v in density)):
                            issues.add('OUTPUT_DPI')
                        if image.width * image.height <= MAX_OUTPUT_PIXELS:
                            image.load()
            finally:
                if identity(before) != identity(os.fstat(stream.fileno())) or identity(before) != identity(image_path.stat()):
                    issues.add('OUTPUT_CHANGED')
    except (OSError, ValueError, Image.DecompressionBombError, Image.DecompressionBombWarning):
        issues.add('OUTPUT_INVALID')
    return {'schema_version': 1, 'status': 'REVIEW' if issues else 'PASS', 'issues': sorted(issues),
            'visual_qa': 'NOT_VERIFIED', 'text_qa': 'NOT_VERIFIED', 'print_qa': 'NOT_VERIFIED'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--spec', type=Path, required=True)
    parser.add_argument('--report', type=Path, required=True)
    parser.add_argument('--image', type=Path, required=True)
    parser.add_argument('--expected-count', type=int)
    args = parser.parse_args()
    try:
        def read(path):
            with path.open('rb') as stream:
                return templates.load(stream.read(templates.MAX_BYTES + 1))
        result = verify(read(args.spec), read(args.report), args.spec.resolve().parent, args.image,
                        expected_count=args.expected_count)
    except (OSError, ValueError, UnicodeError, ImportError, RecursionError):
        print('VERIFICATION_INPUT_INVALID_OR_PILLOW_UNAVAILABLE', file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2))
    return 0 if result['status'] == 'PASS' else 1


if __name__ == '__main__':
    sys.exit(main())
