#!/usr/bin/env python3
"""Read-only inventory of explicitly supplied photo sources. Requires Pillow."""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import math
from pathlib import Path
import sys
import warnings

MAX_FILES = 100
MAX_BYTES = 64 * 1024 * 1024
MAX_PIXELS = 100_000_000
FORMATS = ('JPEG', 'PNG', 'TIFF', 'WEBP')


def inspect_sources(paths, *, target_mm=None, min_dpi=300, expected_count=None, opener=None):
    paths = list(paths)
    if not 1 <= len(paths) <= MAX_FILES:
        raise ValueError('source count outside supported range')
    if expected_count is not None and (type(expected_count) is not int or not 1 <= expected_count <= MAX_FILES):
        raise ValueError('expected count outside supported range')
    if type(min_dpi) not in (int, float) or not math.isfinite(min_dpi) or not 1 <= min_dpi <= 2400:
        raise ValueError('minimum dpi outside supported range')
    if target_mm is not None:
        if (len(target_mm) != 2 or any(type(v) not in (int, float) or not math.isfinite(v)
                                      or not 0 < v <= 2000 for v in target_mm)):
            raise ValueError('target size outside supported range')
    from PIL import Image, UnidentifiedImageError

    rows = []
    seen = {}
    review = expected_count is not None and len(paths) != expected_count
    for index, supplied in enumerate(paths, 1):
        path = Path(supplied)
        row = {'index': index}
        rows.append(row)
        try:
            if path.is_symlink() or not path.is_file():
                raise OSError('not a regular source')
            with (opener(path) if opener else path.open('rb')) as stream:
                raw = stream.read(MAX_BYTES + 1)
            if not raw or len(raw) > MAX_BYTES:
                raise OSError('source size outside supported range')
        except OSError:
            row['status'] = 'UNREADABLE'
            review = True
            continue
        sha = hashlib.sha256(raw).hexdigest()
        row['sha256'] = sha
        try:
            with warnings.catch_warnings():
                warnings.simplefilter('error', Image.DecompressionBombWarning)
                with Image.open(io.BytesIO(raw), formats=FORMATS) as image:
                    width, height = image.size
                    if width <= 0 or height <= 0 or width * height > MAX_PIXELS:
                        raise ValueError('pixel limit')
                    image.verify()
                with Image.open(io.BytesIO(raw), formats=FORMATS) as image:
                    if getattr(image, 'n_frames', 1) != 1:
                        raise ValueError('multiple frames are unsupported')
                    orientation = image.getexif().get(274)
                    if orientation is not None and orientation not in range(1, 9):
                        raise ValueError('invalid orientation')
                    icc = image.info.get('icc_profile')
                    if icc is not None and not isinstance(icc, bytes):
                        raise ValueError('invalid color profile')
                    image.load()
                    oriented = [height, width] if orientation in (5, 6, 7, 8) else [width, height]
                    row.update(status='PASS', format=image.format, source_px=[width, height],
                               oriented_px=oriented, exif_orientation=orientation,
                               icc_sha256=hashlib.sha256(icc).hexdigest() if icc else None)
        except (OSError, ValueError, SyntaxError, UnidentifiedImageError,
                Image.DecompressionBombError, Image.DecompressionBombWarning):
            row['status'] = 'INVALID_IMAGE'
            review = True
            continue
        if sha in seen:
            row['duplicate_of'] = seen[sha]
            review = True
        else:
            seen[sha] = index
        if target_mm is None:
            row['resolution'] = 'NOT_ASSESSED'
        else:
            dpi = [px * 25.4 / mm for px, mm in zip(oriented, target_mm)]
            row['effective_dpi'] = [round(value, 2) for value in dpi]
            row['resolution'] = 'PASS' if min(dpi) >= min_dpi else 'LOW_DPI'
            review |= row['resolution'] == 'LOW_DPI'
    return {'schema_version': 1, 'status': 'REVIEW' if review else 'PASS', 'sources': rows,
            'expected_count': expected_count, 'target_mm': list(target_mm) if target_mm is not None else None,
            'min_dpi': min_dpi}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('photos', nargs='+', type=Path)
    parser.add_argument('--target-mm', type=float, nargs=2, metavar=('WIDTH', 'HEIGHT'))
    parser.add_argument('--min-dpi', type=float, default=300)
    parser.add_argument('--expected-count', type=int)
    args = parser.parse_args()
    try:
        report = inspect_sources(args.photos, target_mm=args.target_mm, min_dpi=args.min_dpi,
                                 expected_count=args.expected_count)
    except (ValueError, ImportError) as exc:
        parser.error(str(exc))
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report['status'] == 'PASS' else 1


if __name__ == '__main__':
    sys.exit(main())
