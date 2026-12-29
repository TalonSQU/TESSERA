#!/usr/bin/env python3
"""Extract a trim preview from an already supplied full-bleed raster."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from numbers import Real
from pathlib import Path
import sys

from batch_export import open_regular
from collage import publish_file
from color_management import rgb_profile
from verify_collage import MAX_OUTPUT_BYTES, MAX_OUTPUT_PIXELS, hash_stream


def density_matches(density, dpi):
    return (isinstance(density, (tuple, list)) and len(density) == 2 and
            all(isinstance(v, Real) and not isinstance(v, bool) and math.isfinite(v)
                and abs(v - dpi) <= 1 for v in density))


def trim_preview(source, destination, *, trim_mm, bleed_mm, dpi):
    """Crop only the declared bleed. Never synthesize artwork or overwrite files."""
    from PIL import Image

    source, destination = Path(source), Path(destination)
    if (not isinstance(trim_mm, (tuple, list)) or len(trim_mm) != 2 or
            any(type(v) not in (int, float) or not math.isfinite(v) or not 10 <= v <= 2000
                for v in trim_mm) or type(bleed_mm) not in (int, float) or
            not math.isfinite(bleed_mm) or not 0 < bleed_mm <= 20 or
            type(dpi) is not int or not 72 <= dpi <= 1200):
        raise ValueError('BLEED_GEOMETRY')
    formats = {'.png': 'PNG', '.tif': 'TIFF', '.tiff': 'TIFF'}
    if source.suffix.lower() not in formats or destination.suffix.lower() not in formats:
        raise ValueError('BLEED_FORMAT')
    if destination.exists() or destination.is_symlink():
        raise FileExistsError('BLEED_DESTINATION_EXISTS')
    width, height = (round(v / 25.4 * dpi) for v in trim_mm)
    border = round(bleed_mm / 25.4 * dpi)
    full_size = (width + 2 * border, height + 2 * border)
    if border < 1 or full_size[0] * full_size[1] > MAX_OUTPUT_PIXELS:
        raise ValueError('BLEED_PIXEL_LIMIT')
    box = (border, border, border + width, border + height)
    with open_regular(source) as stream:
        source_hash = hash_stream(stream, MAX_OUTPUT_BYTES)
        stream.seek(0)
        with Image.open(stream) as image:
            if (image.format != formats[source.suffix.lower()] or image.mode != 'RGB' or
                    getattr(image, 'n_frames', 1) != 1 or image.getexif().get(274, 1) != 1):
                raise ValueError('BLEED_IMAGE_FORMAT')
            if image.size != full_size:
                raise ValueError('BLEED_IMAGE_SIZE')
            density = image.info.get('dpi')
            if not density_matches(density, dpi):
                raise ValueError('BLEED_IMAGE_DPI')
            icc = image.info.get('icc_profile')
            if icc is not None:
                rgb_profile(icc)
            cropped = image.crop(box)
    try:
        with open_regular(source) as stream:
            if hash_stream(stream, MAX_OUTPUT_BYTES) != source_hash:
                raise ValueError('BLEED_SOURCE_CHANGED')
        pixels_hash = hashlib.sha256(cropped.tobytes()).digest()

        def write(path):
            options = {'format': formats[destination.suffix.lower()], 'dpi': (dpi, dpi)}
            if icc is not None:
                options['icc_profile'] = icc
            cropped.save(path, **options)
            with Image.open(path) as check:
                if check.size != (width, height) or check.mode != 'RGB':
                    raise ValueError('BLEED_OUTPUT_SIZE')
                if check.info.get('icc_profile') != icc:
                    raise ValueError('BLEED_OUTPUT_ICC')
                if hashlib.sha256(check.tobytes()).digest() != pixels_hash:
                    raise ValueError('BLEED_OUTPUT_CHANGED')
                if not density_matches(check.info.get('dpi'), dpi):
                    raise ValueError('BLEED_OUTPUT_DPI')

        publish_file(destination, write, False)
    finally:
        cropped.close()
    return {'status': 'TRIM_PREVIEW_CREATED', 'trim_box_px': list(box), 'full_size_px': list(full_size),
            'dpi': dpi, 'source_sha256': source_hash,
            'icc_sha256': hashlib.sha256(icc).hexdigest() if icc is not None else None,
            'print_qa': 'NOT_VERIFIED'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('destination', type=Path)
    parser.add_argument('--trim-mm', type=float, nargs=2, required=True)
    parser.add_argument('--bleed-mm', type=float, required=True)
    parser.add_argument('--dpi', type=int, default=300)
    args = parser.parse_args()
    try:
        result = trim_preview(args.source, args.destination, trim_mm=args.trim_mm,
                              bleed_mm=args.bleed_mm, dpi=args.dpi)
    except (OSError, ValueError, ImportError):
        print('BLEED_PREVIEW_BLOCKED', file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2))
    return 0


if __name__ == '__main__':
    sys.exit(main())
