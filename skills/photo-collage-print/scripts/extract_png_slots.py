#!/usr/bin/env python3
"""Extract exact opaque magenta markers from a bounded PNG for manual review."""
from __future__ import annotations

import argparse
import io
import json
import math
from pathlib import Path
import sys
import warnings

from extract_slots import slot

MAX_BYTES = 16 * 1024 * 1024
MAX_PIXELS = 1_000_000
MARKER = b'\xff\x00\xff\xff'


def extract(raw, size_mm):
    if not isinstance(raw, bytes) or not 0 < len(raw) <= MAX_BYTES:
        raise ValueError('SOURCE_SIZE')
    # Pillow may reduce 16-bit RGB/RGBA to 8-bit on decode. Exact markers
    # require the original PNG to be 8-bit truecolor.
    if (len(raw) < 33 or raw[:8] != b'\x89PNG\r\n\x1a\n' or raw[8:16] != b'\x00\x00\x00\rIHDR'
            or raw[24] != 8 or raw[25] not in (2, 6)):
        raise ValueError('PNG_DEPTH_OR_MODE')
    if (not isinstance(size_mm, (list, tuple)) or len(size_mm) != 2 or
            any(type(v) not in (int, float) or not math.isfinite(v) or not 10 <= v <= 2000
                for v in size_mm)):
        raise ValueError('PHYSICAL_SIZE')
    from PIL import Image

    try:
        with warnings.catch_warnings():
            warnings.simplefilter('error', Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(raw), formats=('PNG',)) as image:
                w, h = image.size
                if (w <= 0 or h <= 0 or w * h > MAX_PIXELS or
                        image.mode not in ('RGB', 'RGBA') or getattr(image, 'n_frames', 1) != 1):
                    raise ValueError('PNG_LIMIT_OR_MODE')
                image.verify()
            with Image.open(io.BytesIO(raw), formats=('PNG',)) as image:
                pixels = image.convert('RGBA').tobytes()
    except (OSError, SyntaxError, Image.DecompressionBombError, Image.DecompressionBombWarning):
        raise ValueError('PNG_INVALID') from None

    mask = bytearray(pixels[i:i + 4] == MARKER for i in range(0, len(pixels), 4))
    rows = []
    for start in range(w * h):
        if not mask[start]:
            continue
        if len(rows) >= 20:
            raise ValueError('MARKER_COUNT')
        mask[start] = 0
        pending = [start]
        left = right = start % w
        top = bottom = start // w
        count = 0
        while pending:
            i = pending.pop()
            x, y = i % w, i // w
            left, right = min(left, x), max(right, x)
            top, bottom = min(top, y), max(bottom, y)
            count += 1
            neighbors = []
            if x: neighbors.append(i - 1)
            if x + 1 < w: neighbors.append(i + 1)
            if y: neighbors.append(i - w)
            if y + 1 < h: neighbors.append(i + w)
            for neighbor in neighbors:
                if mask[neighbor]:
                    mask[neighbor] = 0
                    pending.append(neighbor)
        name = f'png-{len(rows) + 1:02d}'
        if count != (right - left + 1) * (bottom - top + 1):
            rows.append(slot(name, reason='IRREGULAR_MARKER'))
            continue
        sx, sy = size_mm[0] / w, size_mm[1] / h
        rect = [round(v, 6) for v in (left * sx, top * sy, (right - left + 1) * sx,
                                     (bottom - top + 1) * sy)]
        rows.append(slot(name, rect))
    return {'schema_version': 1, 'status': 'REVIEW_REQUIRED', 'source_format': 'png',
            'slots': rows, 'confidence_basis': 'EXACT_OPAQUE_MAGENTA_MARKER',
            'manual_review_required': True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('--size-mm', nargs=2, type=float, required=True, metavar=('WIDTH', 'HEIGHT'))
    args = parser.parse_args()
    try:
        with args.source.open('rb') as stream:
            result = extract(stream.read(MAX_BYTES + 1), args.size_mm)
    except (OSError, ValueError, ImportError):
        print('PNG_SLOT_SOURCE_INVALID_OR_PILLOW_UNAVAILABLE', file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2))
    return 0


if __name__ == '__main__':
    sys.exit(main())
