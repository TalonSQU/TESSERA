#!/usr/bin/env python3
"""Convert tagged RGB artwork to TIFF using an explicit printer ICC profile."""
from __future__ import annotations

import argparse
from contextlib import closing
import hashlib
import io
import json
from pathlib import Path
import sys

from batch_export import open_regular
from collage import publish_file
from color_management import MAX_PROFILE_BYTES, rgb_profile
from print_bleed import density_matches
from verify_collage import MAX_OUTPUT_BYTES, MAX_OUTPUT_PIXELS, file_hash, hash_stream


def printer_profile(raw):
    from PIL import ImageCms

    if not isinstance(raw, bytes) or not 0 < len(raw) <= MAX_PROFILE_BYTES:
        raise ValueError('CMYK_TARGET_PROFILE')
    try:
        profile = ImageCms.ImageCmsProfile(io.BytesIO(raw))
        if profile.profile.xcolor_space.strip() != 'CMYK' or profile.profile.device_class.strip() != 'prtr':
            raise ValueError('CMYK_TARGET_PROFILE')
    except (OSError, TypeError, ImageCms.PyCMSError) as exc:
        raise ValueError('CMYK_TARGET_PROFILE') from exc
    return profile


def read_target(path):
    with open_regular(path) as stream:
        raw = stream.read(MAX_PROFILE_BYTES + 1)
    return raw, printer_profile(raw)


def export(source, target_icc, destination, *, dpi=300):
    """Export only to a new TIFF, requiring explicit source and printer profiles."""
    from PIL import Image, ImageCms

    source, target_icc, destination = map(Path, (source, target_icc, destination))
    if (source.suffix.lower() not in ('.png', '.tif', '.tiff') or
            target_icc.suffix.lower() not in ('.icc', '.icm') or
            destination.suffix.lower() not in ('.tif', '.tiff') or
            type(dpi) is not int or not 72 <= dpi <= 1200):
        raise ValueError('CMYK_OPTIONS')
    if destination.exists() or destination.is_symlink():
        raise FileExistsError('CMYK_DESTINATION_EXISTS')
    with open_regular(source) as stream:
        source_hash = hash_stream(stream, MAX_OUTPUT_BYTES)
        stream.seek(0)
        with closing(Image.open(stream)) as image:
            if (image.format not in ('PNG', 'TIFF') or image.mode != 'RGB' or
                    getattr(image, 'n_frames', 1) != 1 or image.getexif().get(274, 1) != 1 or
                    image.width * image.height > MAX_OUTPUT_PIXELS):
                raise ValueError('CMYK_SOURCE_FORMAT')
            if not density_matches(image.info.get('dpi'), dpi):
                raise ValueError('CMYK_SOURCE_DPI')
            source_raw = image.info.get('icc_profile')
            try:
                source_profile = rgb_profile(source_raw)
            except (ValueError, ImportError) as exc:
                raise ValueError('CMYK_SOURCE_PROFILE') from exc
            target_raw, target_profile = read_target(target_icc)
            try:
                converted = ImageCms.profileToProfile(image, source_profile, target_profile,
                    outputMode='CMYK', renderingIntent=ImageCms.Intent.RELATIVE_COLORIMETRIC)
            except (OSError, ValueError, ImageCms.PyCMSError) as exc:
                raise ValueError('CMYK_TRANSFORM') from exc
    target_hash = hashlib.sha256(target_raw).hexdigest()
    try:
        pixels_hash = hashlib.sha256(converted.tobytes()).digest()

        def write(path):
            converted.save(path, format='TIFF', dpi=(dpi, dpi), icc_profile=target_raw)
            with closing(Image.open(path)) as check:
                if (check.format != 'TIFF' or check.mode != 'CMYK' or check.size != converted.size or
                        check.info.get('icc_profile') != target_raw or not density_matches(check.info.get('dpi'), dpi) or
                        hashlib.sha256(check.tobytes()).digest() != pixels_hash):
                    raise ValueError('CMYK_OUTPUT_CHANGED')
            with open_regular(source) as stream:
                if hash_stream(stream, MAX_OUTPUT_BYTES) != source_hash:
                    raise ValueError('CMYK_SOURCE_CHANGED')
            with open_regular(target_icc) as stream:
                if hash_stream(stream, MAX_PROFILE_BYTES) != target_hash:
                    raise ValueError('CMYK_TARGET_CHANGED')
            if path.stat().st_size > MAX_OUTPUT_BYTES:
                raise ValueError('CMYK_OUTPUT_LIMIT')

        publish_file(destination, write, False)
        output_hash = file_hash(destination, MAX_OUTPUT_BYTES)
    finally:
        converted.close()
    return {'status': 'CMYK_TIFF_CREATED', 'source_sha256': source_hash, 'output_sha256': output_hash,
            'target_icc_sha256': target_hash, 'dpi': dpi, 'intent': 'RELATIVE_COLORIMETRIC',
            'print_qa': 'NOT_VERIFIED'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('target_icc', type=Path)
    parser.add_argument('destination', type=Path)
    parser.add_argument('--dpi', type=int, default=300)
    args = parser.parse_args()
    try:
        result = export(args.source, args.target_icc, args.destination, dpi=args.dpi)
    except (OSError, ValueError, ImportError):
        print('CMYK_EXPORT_BLOCKED', file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2))
    return 0


if __name__ == '__main__':
    sys.exit(main())
