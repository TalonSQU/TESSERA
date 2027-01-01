"""Measure channel differences between two bounded PNG screenshots."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import sys

import asset_pack
from visual_review import check_strict_png


def measure(before, after, threshold=0):
    if type(threshold) is not int or not 0 <= threshold <= 255:
        raise ValueError('THRESHOLD')
    if type(before) is not bytes or type(after) is not bytes:
        raise ValueError('PNG_BYTES')
    check_strict_png(before)
    check_strict_png(after)
    try:
        from PIL import Image, ImageChops
    except ImportError:
        raise RuntimeError('PILLOW_UNAVAILABLE') from None
    try:
        with Image.open(io.BytesIO(before)) as first, Image.open(io.BytesIO(after)) as second:
            if first.size != second.size:
                raise ValueError('DIMENSIONS_DIFFER')
            size = first.size
            channels = ImageChops.difference(first.convert('RGBA'), second.convert('RGBA')).split()
            maximum = channels[0]
            for channel in channels[1:]:
                maximum = ImageChops.lighter(maximum, channel)
            mask = maximum.point([255 if n > threshold else 0 for n in range(256)])
    except OSError:
        raise ValueError('PNG_DECODE') from None
    bounds = mask.getbbox()
    return dict(status='MEASURED', width=size[0], height=size[1], threshold=threshold,
                changed_pixels=mask.histogram()[255], bounds=list(bounds) if bounds else None,
                before_sha256=hashlib.sha256(before).hexdigest(), after_sha256=hashlib.sha256(after).hexdigest(),
                visual_quality='NOT_VERIFIED', build_identity='NOT_VERIFIED')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--before', required=True, type=Path)
    parser.add_argument('--after', required=True, type=Path)
    parser.add_argument('--threshold', type=int, default=0)
    args = parser.parse_args(argv)
    try:
        inputs = [asset_pack.read_regular(Path(os.path.abspath(p)), asset_pack.MAX_MEMBER)
                  for p in (args.before, args.after)]
        result, code = measure(*inputs, args.threshold), 0
    except RuntimeError:
        result, code = dict(status='NOT_VERIFIED', reason='PILLOW_UNAVAILABLE'), 2
    except (ValueError, OSError):
        result, code = dict(status='INVALID'), 1
    print(json.dumps(result, sort_keys=True))
    return code


if __name__ == '__main__':
    sys.exit(main())
