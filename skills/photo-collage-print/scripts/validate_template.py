#!/usr/bin/env python3
"""Validate a local collage template contract without opening its assets."""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import math
import os
from pathlib import Path, PurePosixPath
import re
import stat
import sys

ID = re.compile(r'[a-z][a-z0-9]*(?:-[a-z0-9]+)*\Z')
VERSION = re.compile(r'(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\Z')
DEVICE = re.compile(r'(?:con|prn|aux|nul|com[1-9]|lpt[1-9])(?:\..*)?\Z', re.I)
MAX_BYTES = 256 * 1024


class ValidationError(ValueError):
    """A fixed diagnostic code safe to display without source content."""


def require(condition, code):
    if not condition:
        raise ValidationError(code)


def number(value):
    return type(value) in (int, float) and -1e9 <= value <= 1e9 and math.isfinite(value)


def vector(value, count):
    return isinstance(value, list) and len(value) == count and all(number(v) for v in value)


def asset(value):
    require(isinstance(value, str) and 0 < len(value) <= 240 and '\\' not in value, 'ASSET_PATH')
    parts = value.split('/')
    require(all(re.fullmatch(r'[A-Za-z0-9_-][A-Za-z0-9._-]*', p) and not p.endswith('.')
                and not DEVICE.fullmatch(p) for p in parts), 'ASSET_PATH')
    require(PurePosixPath(value).suffix.lower() in ('.png', '.jpg', '.jpeg', '.tif', '.tiff', '.webp'),
            'ASSET_FORMAT')


def cross(a, b, c):
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def intersects(a, b, c, d):
    def on(p, q, r):
        return (abs(cross(p, q, r)) <= 1e-10 and min(p[0], q[0]) - 1e-10 <= r[0] <= max(p[0], q[0]) + 1e-10
                and min(p[1], q[1]) - 1e-10 <= r[1] <= max(p[1], q[1]) + 1e-10)
    return ((cross(a, b, c) * cross(a, b, d) < 0 and cross(c, d, a) * cross(c, d, b) < 0)
            or on(a, b, c) or on(a, b, d) or on(c, d, a) or on(c, d, b))


def polygon(points):
    require(isinstance(points, list) and 3 <= len(points) <= 128
            and all(vector(p, 2) and all(0 <= v <= 1 for v in p) for p in points), 'MASK_POLYGON')
    require(len({tuple(p) for p in points}) == len(points), 'MASK_POLYGON')
    n = len(points)
    area = sum(points[i][0] * points[(i + 1) % n][1] - points[(i + 1) % n][0] * points[i][1]
               for i in range(n))
    require(abs(area) > 1e-10, 'MASK_POLYGON')
    for i in range(n):
        for j in range(i + 1, n):
            if j == i + 1 or (i == 0 and j == n - 1):
                continue
            require(not intersects(points[i], points[(i + 1) % n], points[j], points[(j + 1) % n]),
                    'MASK_INTERSECTION')


def validate(value):
    require(isinstance(value, dict) and set(value) == {'schema_version', 'id', 'version', 'trim_mm',
            'bleed_mm', 'safe_mm', 'layers'}, 'TEMPLATE_FIELDS')
    require(type(value['schema_version']) is int and value['schema_version'] == 1, 'SCHEMA_VERSION')
    require(isinstance(value['id'], str) and len(value['id']) <= 64 and ID.fullmatch(value['id']), 'TEMPLATE_ID')
    require(isinstance(value['version'], str) and len(value['version']) <= 32
            and VERSION.fullmatch(value['version']), 'TEMPLATE_VERSION')
    require(vector(value['trim_mm'], 2) and all(10 <= x <= 2000 for x in value['trim_mm']), 'TRIM_SIZE')
    width, height = value['trim_mm']
    bleed, safe = value['bleed_mm'], value['safe_mm']
    require(number(bleed) and 0 <= bleed <= 20, 'BLEED_SIZE')
    require(number(safe) and 0 <= safe < min(width, height) / 2, 'SAFE_SIZE')
    layers = value['layers']
    require(isinstance(layers, list) and 2 <= len(layers) <= 64, 'LAYERS')
    ids, zs, masks = {}, set(), []
    slots = 0
    for layer in layers:
        require(isinstance(layer, dict) and {'id', 'kind', 'z'} <= set(layer), 'LAYER_FIELDS')
        name, kind, z = layer['id'], layer['kind'], layer['z']
        require(isinstance(name, str) and len(name) <= 64 and ID.fullmatch(name) and name not in ids, 'LAYER_ID')
        require(type(z) is int and 0 <= z <= 255 and z not in zs, 'LAYER_Z')
        require(isinstance(kind, str) and kind in ('background', 'photo', 'mask', 'overlay'), 'LAYER_KIND')
        ids[name] = kind
        zs.add(z)
        if kind in ('background', 'overlay'):
            require(set(layer) == {'id', 'kind', 'z', 'asset'}, 'LAYER_FIELDS')
            asset(layer['asset'])
        elif kind == 'mask':
            require(set(layer) in ({'id', 'kind', 'z', 'polygon'}, {'id', 'kind', 'z', 'asset'}), 'LAYER_FIELDS')
            if 'polygon' in layer:
                polygon(layer['polygon'])
            else:
                asset(layer['asset'])
                require(PurePosixPath(layer['asset']).suffix.lower() == '.png', 'MASK_FORMAT')
        else:
            slots += 1
            require({'id', 'kind', 'z', 'rect_mm'} <= set(layer)
                    and set(layer) <= {'id', 'kind', 'z', 'rect_mm', 'rotation_deg', 'mask'}, 'LAYER_FIELDS')
            rect, angle = layer['rect_mm'], layer.get('rotation_deg', 0)
            require(vector(rect, 4) and number(angle) and -45 <= angle <= 45, 'PHOTO_GEOMETRY')
            x, y, w, h = rect
            require(w > 0 and h > 0 and w <= 2 * (width + bleed) and h <= 2 * (height + bleed), 'PHOTO_GEOMETRY')
            rad = math.radians(angle)
            half_w = (abs(math.cos(rad)) * w + abs(math.sin(rad)) * h) / 2
            half_h = (abs(math.sin(rad)) * w + abs(math.cos(rad)) * h) / 2
            cx, cy = x + w / 2, y + h / 2
            require(cx - half_w >= -bleed - 1e-8 and cy - half_h >= -bleed - 1e-8
                    and cx + half_w <= width + bleed + 1e-8 and cy + half_h <= height + bleed + 1e-8,
                    'PHOTO_OUTSIDE_BLEED')
            if 'mask' in layer:
                require(isinstance(layer['mask'], str), 'MASK_REFERENCE')
                masks.append(layer['mask'])
    require(2 <= slots <= 20, 'PHOTO_COUNT')
    require(all(ids.get(name) == 'mask' for name in masks), 'MASK_REFERENCE')
    return {'status': 'PASS', 'schema_version': 1, 'id': value['id'], 'version': value['version'],
            'photo_slots': slots, 'layers': len(layers), 'assets': 'NOT_VERIFIED', 'render': 'NOT_VERIFIED'}


def load(raw):
    require(len(raw) <= MAX_BYTES, 'TEMPLATE_SIZE')
    def pairs(items):
        result = {}
        for key, value in items:
            require(key not in result, 'DUPLICATE_KEY')
            result[key] = value
        return result
    def invalid(_):
        raise ValidationError('JSON_NUMBER')
    return json.loads(raw.decode('utf-8'), object_pairs_hook=pairs, parse_constant=invalid)


def verify_mask_assets(value, base):
    """Verify declared PNG masks within the template directory using Pillow."""
    validate(value)
    masks = [layer for layer in value['layers'] if layer['kind'] == 'mask' and 'asset' in layer]
    if not masks:
        return []
    try:
        from PIL import Image
    except ImportError:
        raise ValidationError('PILLOW_REQUIRED') from None
    results = []
    for mask in masks:
        path = Path(base)
        for part in mask['asset'].split('/'):
            path = path / part
            try:
                info = path.lstat()
            except OSError:
                raise ValidationError('MASK_ASSET_MISSING') from None
            require(not stat.S_ISLNK(info.st_mode) and not getattr(info, 'st_file_attributes', 0) & 0x400,
                    'MASK_ASSET_LINK')
        require(stat.S_ISREG(info.st_mode) and info.st_size <= 8 * 1024 * 1024, 'MASK_ASSET_SIZE')
        try:
            with path.open('rb') as stream:
                require(os.path.samestat(info, os.fstat(stream.fileno())), 'MASK_ASSET_CHANGED')
                raw = stream.read(8 * 1024 * 1024 + 1)
            require(len(raw) <= 8 * 1024 * 1024, 'MASK_ASSET_SIZE')
            with Image.open(io.BytesIO(raw), formats=('PNG',)) as image:
                require(image.mode in ('RGBA', 'LA') and 0 < image.width * image.height <= 4_000_000
                        and getattr(image, 'n_frames', 1) == 1, 'MASK_ASSET_FORMAT')
                image.load()
                require(image.getchannel('A').getextrema() == (0, 255), 'MASK_ASSET_ALPHA')
        except ValidationError:
            raise
        except (OSError, ValueError, Image.DecompressionBombError):
            raise ValidationError('MASK_ASSET_FORMAT') from None
        results.append({'id': mask['id'], 'sha256': hashlib.sha256(raw).hexdigest()})
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('template', type=Path)
    parser.add_argument('--verify-mask-assets', action='store_true')
    args = parser.parse_args()
    try:
        with args.template.open('rb') as stream:
            value = load(stream.read(MAX_BYTES + 1))
        result = validate(value)
        if args.verify_mask_assets:
            result['mask_assets'] = verify_mask_assets(value, args.template.parent)
    except ValidationError as exc:
        print('TEMPLATE_INVALID:' + str(exc), file=sys.stderr)
        return 1
    except (OSError, ValueError, UnicodeError, RecursionError):
        print('TEMPLATE_INVALID', file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2))
    return 0


if __name__ == '__main__':
    sys.exit(main())
