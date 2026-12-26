#!/usr/bin/env python3
"""Inspect explicitly named PSD layer bounds for manual review."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import struct
import sys

from extract_slots import bounds_overlap, slot
from validate_template import ID

MAX_BYTES = 64 * 1024 * 1024
PREFIX = 'photo-slot:'


class Reader:
    def __init__(self, data):
        self.data = memoryview(data)
        self.pos = 0

    @property
    def remaining(self):
        return len(self.data) - self.pos

    def take(self, n):
        if n < 0 or n > self.remaining:
            raise ValueError('PSD_TRUNCATED')
        value = self.data[self.pos:self.pos + n]
        self.pos += n
        return value

    def number(self, n, signed=False):
        return int.from_bytes(self.take(n), 'big', signed=signed)

    def section(self):
        return Reader(self.take(self.number(4)))


def check_packbits(data, width):
    """Validate a PackBits row's decoded length without allocating pixels."""
    i = produced = 0
    while i < len(data):
        control = data[i]
        i += 1
        if control < 128:
            length = control + 1
            i += length
            produced += length
        elif control > 128:
            i += 1
            produced += 257 - control
        if i > len(data) or produced > width:
            raise ValueError('PSD_PACKBITS_ROW')
    if produced != width:
        raise ValueError('PSD_PACKBITS_ROW')


def check_pixels(data, width, rows, *, allow_zip=False):
    stream = Reader(data)
    compression = stream.number(2)
    if compression == 0:
        stream.take(width * rows)
    elif compression == 1:
        sizes = stream.take(2 * rows)
        for (length,) in struct.iter_unpack('>H', sizes):
            check_packbits(stream.take(length), width)
    elif compression in (2, 3) and allow_zip:
        return False  # ZIP data is not decoded or certified.
    else:
        raise ValueError('PSD_COMPRESSION')
    if stream.remaining:
        raise ValueError('PSD_CHANNEL_LENGTH')
    return True


def layer_name(extra):
    mask = extra.section().remaining
    extra.section()  # blending ranges
    length = extra.number(1)
    name = bytes(extra.take(length)).decode('mac_roman')
    extra.take((-(length + 1)) % 4)
    unicode_name = None
    tags = set()
    while extra.remaining:
        if extra.remaining <= 3 and not any(extra.take(extra.remaining)):
            break
        if bytes(extra.take(4)) != b'8BIM':
            raise ValueError('PSD_TAG_SIGNATURE')
        tag = bytes(extra.take(4))
        data = extra.section()
        if tag in tags:
            raise ValueError('PSD_DUPLICATE_TAG')
        tags.add(tag)
        if tag == b'luni':
            size = data.number(4)
            if size > 1024:
                raise ValueError('PSD_NAME_LIMIT')
            unicode_name = bytes(data.take(size * 2)).decode('utf-16-be')
            if data.remaining:
                raise ValueError('PSD_UNICODE_NAME')
        if len(data.data) % 2:
            extra.take(1)
    return name, unicode_name, mask, tags


def extract(raw, size_mm):
    if not isinstance(raw, bytes) or not 0 < len(raw) <= MAX_BYTES:
        raise ValueError('SOURCE_SIZE')
    if (not isinstance(size_mm, (list, tuple)) or len(size_mm) != 2 or
            any(type(v) not in (int, float) or not math.isfinite(v) or not 10 <= v <= 2000
                for v in size_mm)):
        raise ValueError('PHYSICAL_SIZE')
    file = Reader(raw)
    if bytes(file.take(4)) != b'8BPS' or file.number(2) != 1 or any(file.take(6)):
        raise ValueError('PSD_HEADER')
    channels, height, width, depth, mode = (file.number(n) for n in (2, 4, 4, 2, 2))
    if not 3 <= channels <= 56 or not 1 <= width <= 30000 or not 1 <= height <= 30000 or depth != 8 or mode != 3:
        raise ValueError('PSD_MODE_OR_SIZE')
    file.section()  # color mode data
    file.section()  # image resources
    masks = file.section()
    info = masks.section()
    count = abs(info.number(2, signed=True))
    if not 1 <= count <= 256:
        raise ValueError('PSD_LAYER_COUNT')
    records, grouped = [], False
    for _ in range(count):
        top, left, bottom, right = (info.number(4, signed=True) for _ in range(4))
        channel_count = info.number(2)
        if channel_count > 56:
            raise ValueError('PSD_CHANNEL_COUNT')
        ids, channels_info = set(), []
        for _ in range(channel_count):
            channel_id, length = info.number(2, signed=True), info.number(4)
            if channel_id in ids or length < 2:
                raise ValueError('PSD_CHANNEL')
            ids.add(channel_id)
            channels_info.append((channel_id, length))
        if bytes(info.take(4)) != b'8BIM':
            raise ValueError('PSD_BLEND_SIGNATURE')
        blend = bytes(info.take(4))
        opacity, clipping, flags, filler = (info.number(1) for _ in range(4))
        if filler or clipping not in (0, 1):
            raise ValueError('PSD_LAYER_FLAGS')
        name, unicode_name, mask, tags = layer_name(info.section())
        grouped |= bool(tags & {b'lsct', b'lsdk'})
        records.append((name, unicode_name, (top, left, bottom, right), channels_info,
                        bool(not {0, 1, 2}.issubset(ids) or mask or clipping or opacity != 255 or flags & 0x12 or
                             blend != b'norm' or tags - {b'luni', b'lyid', b'lclr'})))
    checked = []
    for name, unicode_name, rect, channels_info, uncertain in records:
        top, left, bottom, right = rect
        rw, rh = right - left, bottom - top
        for channel_id, length in channels_info:
            data = info.take(length)
            if channel_id not in (-1, 0, 1, 2) or not 0 <= rw <= 30000 or not 0 <= rh <= 30000:
                uncertain = True
                continue
            uncertain |= not check_pixels(data, rw, rh, allow_zip=True)
        checked.append((name, unicode_name, rect, uncertain))
    if info.remaining > 1 or (info.remaining and any(info.take(1))):
        raise ValueError('PSD_LAYER_LENGTH')
    masks.section()  # global layer mask; additional tagged data stays within the section
    check_pixels(file.take(file.remaining), width, channels * height)

    rows, names = [], set()
    for name, unicode_name, (top, left, bottom, right), uncertain in checked:
        label = unicode_name if unicode_name is not None else name
        if not label.startswith(PREFIX):
            continue
        identifier = label[len(PREFIX):]
        if not ID.fullmatch(identifier) or len(identifier) > 64 or identifier in names or len(names) >= 20:
            raise ValueError('PSD_SLOT_ID')
        names.add(identifier)
        if grouped or uncertain or name != label:
            rows.append(slot(identifier, reason='COMPLEX_OR_AMBIGUOUS_LAYER'))
        elif not (0 <= left < right <= width and 0 <= top < bottom <= height):
            rows.append(slot(identifier, reason='INVALID_GEOMETRY'))
        else:
            sx, sy = size_mm[0] / width, size_mm[1] / height
            rows.append(slot(identifier, [round(v, 6) for v in
                                          (left * sx, top * sy, (right - left) * sx, (bottom - top) * sy)]))
    overlaps = [[a['id'], b['id']] for i, a in enumerate(rows) if 'rect_mm' in a
                for b in rows[i + 1:] if 'rect_mm' in b and bounds_overlap(a, b)]
    return {'schema_version': 1, 'status': 'REVIEW_REQUIRED', 'source_format': 'psd',
            'slots': rows, 'overlapping_bounds': overlaps,
            'confidence_basis': 'LAYER_NAME_AND_CONTENT_BOUNDS', 'composite': 'FRAMING_ONLY',
            'manual_review_required': True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('--size-mm', nargs=2, type=float, required=True, metavar=('WIDTH', 'HEIGHT'))
    args = parser.parse_args()
    try:
        with args.source.open('rb') as stream:
            result = extract(stream.read(MAX_BYTES + 1), args.size_mm)
    except (OSError, ValueError, UnicodeError):
        print('PSD_SLOT_SOURCE_INVALID', file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2))
    return 0


if __name__ == '__main__':
    sys.exit(main())
