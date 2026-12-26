#!/usr/bin/env python3
"""Extract explicitly marked collage slots for mandatory manual review."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET

import validate_template as templates

MAX_BYTES = 1024 * 1024
NS = '{http://www.w3.org/2000/svg}'
DECIMAL = re.compile(r'(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)\Z')
ELEMENTS = {'svg', 'g', 'rect', 'path', 'ellipse', 'circle', 'line', 'polygon', 'polyline',
            'text', 'tspan', 'defs', 'clipPath', 'mask'}


def decimal(value):
    if not isinstance(value, str) or len(value) > 24 or not DECIMAL.fullmatch(value):
        raise ValueError('SVG_NUMBER')
    result = float(value)
    if not math.isfinite(result) or not 0 <= result <= 2000:
        raise ValueError('SVG_NUMBER')
    return result


def slot(name, rect=None, rotation=0, reason=None):
    row = {'id': name, 'confidence': 0.0 if reason else 1.0, 'manual_review_required': True}
    if reason:
        row['reason'] = reason
    else:
        row.update(rect_mm=rect, rotation_deg=rotation)
    return row


def corners(row):
    x, y, w, h = row['rect_mm']
    angle = math.radians(row.get('rotation_deg', 0))
    c, s = math.cos(angle), math.sin(angle)
    cx, cy = x + w / 2, y + h / 2
    return [(cx + dx * c - dy * s, cy + dx * s + dy * c)
            for dx, dy in ((-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2))]


def bounds_overlap(first, second):
    """Separating axes for rotated rectangles; touching edges do not overlap."""
    a, b = corners(first), corners(second)
    for polygon in (a, b):
        for i in range(2):
            dx = polygon[i + 1][0] - polygon[i][0]
            dy = polygon[i + 1][1] - polygon[i][1]
            axis = (-dy, dx)
            pa = [x * axis[0] + y * axis[1] for x, y in a]
            pb = [x * axis[0] + y * axis[1] for x, y in b]
            if min(max(pa), max(pb)) - max(min(pa), min(pb)) <= 1e-8:
                return False
    return True


def svg_slots(raw):
    text = raw.decode('utf-8-sig', errors='strict')
    if re.search(r'<!\s*(?:DOCTYPE|ENTITY)|<\?xml-stylesheet', text, re.I):
        raise ValueError('SVG_DECLARATION')
    try:
        root = ET.fromstring(text)
    except ET.ParseError:
        raise ValueError('SVG_XML') from None
    if root.tag != NS + 'svg':
        raise ValueError('SVG_ROOT')
    width, height = (root.get(k, '') for k in ('width', 'height'))
    if not width.endswith('mm') or not height.endswith('mm'):
        raise ValueError('SVG_SCALE')
    w, h = decimal(width[:-2]), decimal(height[:-2])
    if not 10 <= w <= 2000 or not 10 <= h <= 2000:
        raise ValueError('SVG_SCALE')
    view = root.get('viewBox', '').replace(',', ' ').split()
    if len(view) != 4 or [decimal(x) for x in view] != [0, 0, w, h]:
        raise ValueError('SVG_SCALE')
    found, names = [], set()
    stack = [(root, 0, False)]
    count = 0
    while stack:
        element, depth, uncertain = stack.pop()
        count += 1
        if count > 5000 or depth > 32:
            raise ValueError('SVG_LIMIT')
        tag = element.tag.removeprefix(NS) if isinstance(element.tag, str) and element.tag.startswith(NS) else ''
        if tag not in ELEMENTS:
            raise ValueError('SVG_ELEMENT')
        for key, value in element.attrib.items():
            local = key.rsplit('}', 1)[-1].lower()
            if local in ('style', 'href') or local.startswith('on') or 'url(' in value.lower():
                raise ValueError('SVG_ACTIVE_OR_STYLED')
        modifiers = {'transform', 'clip-path', 'mask', 'filter', 'display', 'visibility', 'opacity'}
        uncertain = uncertain or bool(modifiers & set(element.attrib)) or tag in ('defs', 'clipPath', 'mask')
        if depth and tag == 'svg':
            uncertain = True
        name = element.get('data-photo-slot')
        if name is not None:
            if not templates.ID.fullmatch(name) or len(name) > 64 or name in names or len(names) >= 20:
                raise ValueError('SVG_SLOT_ID')
            names.add(name)
            allowed = {'id', 'data-photo-slot', 'x', 'y', 'width', 'height', 'fill', 'stroke'}
            if tag != 'rect' or uncertain or set(element.attrib) - allowed:
                found.append(slot(name, reason='UNSUPPORTED_GEOMETRY'))
            else:
                try:
                    x, y = (decimal(element.get(k, '0')) for k in ('x', 'y'))
                    rw, rh = (decimal(element.get(k, '')) for k in ('width', 'height'))
                    if rw <= 0 or rh <= 0 or x + rw > w or y + rh > h:
                        raise ValueError('SVG_BOUNDS')
                    found.append(slot(name, [x, y, rw, rh]))
                except ValueError:
                    found.append(slot(name, reason='INVALID_GEOMETRY'))
        stack.extend((child, depth + 1, uncertain or tag not in ('svg', 'g'))
                     for child in reversed(list(element)))
    return found


def extract(raw, kind):
    if not isinstance(raw, bytes) or len(raw) > MAX_BYTES:
        raise ValueError('SOURCE_SIZE')
    if kind == 'svg':
        rows = svg_slots(raw)
    elif kind == 'json':
        value = templates.load(raw)
        templates.validate(value)
        rows = [slot(layer['id'], layer['rect_mm'], layer.get('rotation_deg', 0))
                for layer in value['layers'] if layer['kind'] == 'photo']
    else:
        raise ValueError('SOURCE_FORMAT')
    overlaps = [[first['id'], second['id']]
                for i, first in enumerate(rows) if 'rect_mm' in first
                for second in rows[i + 1:] if 'rect_mm' in second and bounds_overlap(first, second)]
    return {'schema_version': 1, 'status': 'REVIEW_REQUIRED', 'source_format': kind, 'slots': rows,
            'overlapping_bounds': overlaps, 'confidence_basis': 'EXPLICIT_MARKER_ONLY',
            'manual_review_required': True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    args = parser.parse_args()
    try:
        with args.source.open('rb') as stream:
            result = extract(stream.read(MAX_BYTES + 1), args.source.suffix.lower().removeprefix('.'))
    except (OSError, ValueError, UnicodeError, RecursionError):
        print('SLOT_SOURCE_INVALID', file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2))
    return 0


if __name__ == '__main__':
    sys.exit(main())
