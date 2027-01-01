#!/usr/bin/env python3
"""Edit one explicitly authorized image with bounded, replayable operations."""
import argparse
import hashlib
import io
import json
import math
import os
from pathlib import Path
import re
import stat
import struct
import sys
import warnings
import zlib

MAX_BYTES = 64 * 1024 * 1024
MAX_PIXELS = 4_000_000
MAX_JSON = 64 * 1024
VERSION = '0.0.1'
RENDERER_VERSION = 1
COORDINATES = 'EXIF_ORIENTED_PIXELS'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def no_links(path, *, directory=False):
    path = Path(path).absolute()
    for part in (*reversed(path.parents), path):
        info = part.lstat()
        if stat.S_ISLNK(info.st_mode) or getattr(info, 'st_file_attributes', 0) & 0x400:
            raise ValueError('PATH_LINK')
    if directory and not stat.S_ISDIR(info.st_mode):
        raise ValueError('DIRECTORY')
    return path, info


def read_file(path, limit):
    path, before = no_links(path)
    if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
        raise ValueError('FILE_TYPE')
    flags = os.O_RDONLY | getattr(os, 'O_BINARY', 0) | getattr(os, 'O_NOFOLLOW', 0) | getattr(os, 'O_NONBLOCK', 0)
    with os.fdopen(os.open(path, flags), 'rb') as stream:
        opened = os.fstat(stream.fileno())
        identity = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns)
        if not stat.S_ISREG(opened.st_mode) or identity(before) != identity(opened):
            raise ValueError('FILE_CHANGED')
        raw = stream.read(limit + 1)
        if identity(opened) != identity(os.fstat(stream.fileno())) or identity(opened) != identity(path.lstat()):
            raise ValueError('FILE_CHANGED')
    if not raw or len(raw) > limit:
        raise ValueError('FILE_SIZE')
    return raw


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True).encode()


def parse_json(raw):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError('JSON_DUPLICATE')
            result[key] = value
        return result
    def invalid(_):
        raise ValueError('JSON_NUMBER')
    return json.loads(raw, object_pairs_hook=unique, parse_constant=invalid)


def source_png(raw):
    """Validate bounded, non-interlaced RGB PNG framing before decoding."""
    offset, count, compressed = 8, 0, bytearray()
    dimensions, seen_data, ended_data = None, False, False
    while offset + 12 <= len(raw) and count < 65536:
        count += 1
        length = struct.unpack_from('>I', raw, offset)[0]
        end = offset + length + 12
        if end > len(raw):
            raise ValueError('PNG_CHUNK')
        kind, payload = raw[offset + 4:offset + 8], raw[offset + 8:end - 4]
        if zlib.crc32(raw[offset + 4:end - 4]) != struct.unpack_from('>I', raw, end - 4)[0]:
            raise ValueError('PNG_CRC')
        # Unknown critical chunks may change image interpretation. Pillow can
        # ignore them, so reject them before decoding or stripping metadata.
        if 65 <= kind[0] <= 90 and kind not in (b'IHDR', b'PLTE', b'IDAT', b'IEND'):
            raise ValueError('PNG_CRITICAL_CHUNK')
        if count == 1 and kind != b'IHDR':
            raise ValueError('PNG_HEADER')
        if kind == b'IHDR':
            if count != 1 or length != 13:
                raise ValueError('PNG_HEADER')
            width, height, depth, color, compression, filtering, interlace = struct.unpack('>IIBBBBB', payload)
            if (not width or not height or width * height > MAX_PIXELS or
                    (depth, color, compression, filtering, interlace) != (8, 2, 0, 0, 0)):
                raise ValueError('PNG_FORMAT')
            dimensions = (width, height)
        elif kind == b'IDAT':
            if ended_data:
                raise ValueError('PNG_DATA_ORDER')
            seen_data = True
            compressed.extend(payload)
        elif seen_data:
            ended_data = True
        if kind == b'IEND':
            if end != len(raw) or length or not dimensions or not seen_data:
                raise ValueError('PNG_END')
            width, height = dimensions
            expected = (width * 3 + 1) * height
            try:
                decoder = zlib.decompressobj()
                pixels = decoder.decompress(compressed, expected + 1)
                if (len(pixels) != expected or not decoder.eof or decoder.unused_data or decoder.unconsumed_tail):
                    raise ValueError('PNG_DATA')
            except zlib.error as exc:
                raise ValueError('PNG_DATA') from exc
            return
        offset = end
    raise ValueError('PNG_END')


def decode_checked(raw):
    from PIL import Image, ImageOps
    with warnings.catch_warnings():
        warnings.simplefilter('error', Image.DecompressionBombWarning)
        warnings.simplefilter('error', UserWarning)
        if raw.startswith(b'\x89PNG\r\n\x1a\n'):
            source_png(raw)
        with Image.open(io.BytesIO(raw), formats=('JPEG', 'PNG', 'WEBP')) as probe:
            probe.verify()
        with Image.open(io.BytesIO(raw), formats=('JPEG', 'PNG', 'WEBP')) as image:
            if ((image.format == 'PNG' and (len(raw) < 33 or raw[24] != 8 or raw[25] != 2)) or
                    (image.format == 'JPEG' and getattr(image, 'bits', 8) != 8)):
                raise ValueError('IMAGE_BIT_DEPTH')
            if (image.mode != 'RGB' or 'transparency' in image.info or image.width * image.height > MAX_PIXELS or
                    getattr(image, 'n_frames', 1) != 1):
                raise ValueError('IMAGE_UNSUPPORTED')
            exif = image.info.get('exif')
            if exif is not None:
                if not isinstance(exif, bytes) or len(exif) > 4 * 1024 * 1024:
                    raise ValueError('EXIF_INVALID')
                tiff = exif[6:] if exif.startswith(b'Exif\x00\x00') else exif
                endian = 'little' if tiff[:2] == b'II' else 'big' if tiff[:2] == b'MM' else None
                if not endian or len(tiff) < 8 or int.from_bytes(tiff[2:4], endian) != 42:
                    raise ValueError('EXIF_INVALID')
                start = int.from_bytes(tiff[4:8], endian)
                if start < 8 or start + 2 > len(tiff):
                    raise ValueError('EXIF_INVALID')
                entries = int.from_bytes(tiff[start:start + 2], endian)
                if start + 2 + entries * 12 + 4 > len(tiff):
                    raise ValueError('EXIF_INVALID')
                tags = set()
                for index in range(entries):
                    entry = start + 2 + index * 12
                    tag = int.from_bytes(tiff[entry:entry + 2], endian)
                    if tag in tags:
                        raise ValueError('EXIF_DUPLICATE')
                    tags.add(tag)
                    if tag == 274:
                        field_type = int.from_bytes(tiff[entry + 2:entry + 4], endian)
                        count = int.from_bytes(tiff[entry + 4:entry + 8], endian)
                        value = int.from_bytes(tiff[entry + 8:entry + 10], endian)
                        if field_type != 3 or count != 1 or value not in range(1, 9):
                            raise ValueError('EXIF_ORIENTATION')
            orientation = image.getexif().get(274)
            if orientation is not None and (type(orientation) is not int or orientation not in range(1, 9)):
                raise ValueError('ORIENTATION')
            icc = image.info.get('icc_profile')
            if 'icc_profile' in image.info:
                from PIL import ImageCms
                if not isinstance(icc, bytes) or not 0 < len(icc) <= 4 * 1024 * 1024:
                    raise ValueError('ICC_INVALID')
                try:
                    profile = ImageCms.ImageCmsProfile(io.BytesIO(icc))
                    if profile.profile.xcolor_space.strip() != 'RGB':
                        raise ValueError('ICC_NOT_RGB')
                except (OSError, ImageCms.PyCMSError) as exc:
                    raise ValueError('ICC_INVALID') from exc
            oriented = ImageOps.exif_transpose(image)
            return oriented.copy(), icc


def decode(raw):
    from PIL import Image
    try:
        return decode_checked(raw)
    except (Image.DecompressionBombError, Image.DecompressionBombWarning, UserWarning,
            OSError, SyntaxError) as exc:
        raise ValueError('IMAGE_INVALID') from exc


def rectangle(value, width, height):
    if (not isinstance(value, list) or len(value) != 4 or
            any(type(n) is not int for n in value)):
        raise ValueError('RECTANGLE')
    x, y, right, bottom = value
    if not (0 <= x < right <= width and 0 <= y < bottom <= height):
        raise ValueError('RECTANGLE')
    return x, y, right, bottom


def assumed_srgb_metadata(raw):
    """Reject explicit color declarations inconsistent with schema 2's sRGB assumption."""
    from PIL import Image
    if raw.startswith(b'\x89PNG\r\n\x1a\n'):
        offset, seen = 8, set()
        standard = {b'gAMA': struct.pack('>I', 45455),
                    b'cHRM': struct.pack('>8I', 31270, 32900, 64000, 33000,
                                         30000, 60000, 15000, 6000)}
        while offset + 12 <= len(raw):
            length = struct.unpack_from('>I', raw, offset)[0]
            kind = raw[offset + 4:offset + 8]
            end = offset + length + 12
            if end > len(raw):
                raise ValueError('COLOR_METADATA')
            payload = raw[offset + 8:end - 4]
            if kind in (b'gAMA', b'cHRM', b'sRGB', b'eXIf', b'cICP', b'mDCv', b'cLLi'):
                if kind in seen or kind in (b'cICP', b'mDCv', b'cLLi'):
                    raise ValueError('COLOR_METADATA')
                seen.add(kind)
            if kind in standard and payload != standard[kind]:
                raise ValueError('COLOR_METADATA')
            if kind == b'sRGB' and (len(payload) != 1 or payload[0] > 3):
                raise ValueError('COLOR_METADATA')
            offset = end
            if kind == b'IEND':
                break
    with Image.open(io.BytesIO(raw), formats=('JPEG', 'PNG', 'WEBP')) as image:
        exif = image.info.get('exif')
    if exif is None:
        return
    if not isinstance(exif, bytes) or len(exif) > 4 * 1024 * 1024:
        raise ValueError('COLOR_METADATA')
    tiff = exif[6:] if exif.startswith(b'Exif\x00\x00') else exif
    endian = 'little' if tiff[:2] == b'II' else 'big' if tiff[:2] == b'MM' else None
    if not endian or len(tiff) < 8 or int.from_bytes(tiff[2:4], endian) != 42:
        raise ValueError('COLOR_METADATA')

    def ifd(offset):
        if offset < 8 or offset + 2 > len(tiff):
            raise ValueError('COLOR_METADATA')
        count = int.from_bytes(tiff[offset:offset + 2], endian)
        if count > 4096 or offset + 2 + count * 12 + 4 > len(tiff):
            raise ValueError('COLOR_METADATA')
        entries = {}
        for i in range(count):
            start = offset + 2 + i * 12
            entry = tiff[start:start + 12]
            tag = int.from_bytes(entry[:2], endian)
            if tag in entries:
                raise ValueError('COLOR_METADATA')
            entries[tag] = entry
        return entries

    def scalar(entry, field_type, width):
        if (int.from_bytes(entry[2:4], endian) != field_type or
                int.from_bytes(entry[4:8], endian) != 1):
            raise ValueError('COLOR_METADATA')
        return int.from_bytes(entry[8:8 + width], endian)

    root = ifd(int.from_bytes(tiff[4:8], endian))
    directories = [root]
    if 34665 in root:
        directories.append(ifd(scalar(root[34665], 4, 4)))
    for entries in directories:
        if 40961 in entries and scalar(entries[40961], 3, 2) != 1:
            raise ValueError('COLOR_METADATA')


def scope(policy, recipe, raw, size, policy_sha256, icc):
    if (not isinstance(policy_sha256, str) or not re.fullmatch(r'[0-9a-f]{64}', policy_sha256) or
            sha(canonical(policy)) != policy_sha256):
        raise ValueError('POLICY_DIGEST')
    fields = {'schema_version', 'source_sha256', 'source_kind', 'authorized', 'retain_icc', 'coordinate_space',
              'allowed_operations', 'protected'}
    version = policy.get('schema_version') if isinstance(policy, dict) else None
    if version == 2:
        fields.add('color_space')
    if (not isinstance(policy, dict) or set(policy) != fields or
            type(version) is not int or version not in (1, 2) or
            policy['authorized'] is not True or policy['source_kind'] not in ('original', 'synthetic', 'unknown') or
            policy['coordinate_space'] != COORDINATES or
            type(policy['retain_icc']) is not bool or (icc is not None and not policy['retain_icc']) or
            policy['source_sha256'] != sha(raw)):
        raise ValueError('POLICY')
    allowed = policy['allowed_operations']
    operations = ('crop', 'rotate') if version == 1 else ('crop', 'rotate', 'resize', 'exposure', 'contrast')
    if (not isinstance(allowed, list) or any(v not in operations for v in allowed) or
            len(set(allowed)) != len(allowed)):
        raise ValueError('OPERATIONS')
    recipe_fields = {'schema_version', 'crop', 'rotate_cw'}
    if version == 2:
        recipe_fields |= {'resize', 'exposure_quarters', 'contrast_percent'}
        if policy['color_space'] != 'ASSUMED_SRGB' or icc is not None:
            raise ValueError('OPERATIONS_COLOR_SPACE')
        assumed_srgb_metadata(raw)
    if (not isinstance(recipe, dict) or set(recipe) != recipe_fields or
            type(recipe['schema_version']) is not int or recipe['schema_version'] != version or
            type(recipe['rotate_cw']) is not int or recipe['rotate_cw'] not in (0, 90, 180, 270)):
        raise ValueError('RECIPE')
    width, height = size
    crop = rectangle(recipe['crop'], width, height)
    if crop != (0, 0, width, height) and 'crop' not in allowed:
        raise ValueError('CROP_NOT_AUTHORIZED')
    if recipe['rotate_cw'] and 'rotate' not in allowed:
        raise ValueError('ROTATE_NOT_AUTHORIZED')
    protected = policy['protected']
    if not isinstance(protected, list) or len(protected) > 100:
        raise ValueError('PROTECTED')
    for region in protected:
        x, y, right, bottom = rectangle(region, width, height)
        if not (crop[0] <= x and crop[1] <= y and right <= crop[2] and bottom <= crop[3]):
            raise ValueError('PROTECTED_CROPPED')
    if version == 2:
        resize, exposure, contrast = recipe['resize'], recipe['exposure_quarters'], recipe['contrast_percent']
        if (type(exposure) is not int or not -4 <= exposure <= 4 or
                type(contrast) is not int or not 80 <= contrast <= 120):
            raise ValueError('PHOTO_RANGE')
        w, h = crop[2] - crop[0], crop[3] - crop[1]
        if recipe['rotate_cw'] in (90, 270):
            w, h = h, w
        if resize is not None:
            if (not isinstance(resize, list) or len(resize) != 2 or
                    any(type(n) is not int or not 1 <= n <= 8192 for n in resize) or
                    resize[0] * resize[1] > MAX_PIXELS or resize[0] * h != resize[1] * w):
                raise ValueError('RESIZE_RANGE')
        requested = {name for name, active in (('resize', resize is not None), ('exposure', exposure != 0),
                                              ('contrast', contrast != 100)) if active}
        if not requested.issubset(allowed):
            raise ValueError('OPERATION_NOT_AUTHORIZED')
        if protected and requested:
            raise ValueError('PROTECTED_TRANSFORM_UNSUPPORTED')
    return crop


def render(image, crop, rotation):
    from PIL import Image
    result = image.crop(crop)
    if rotation:
        result = result.transpose({90: Image.Transpose.ROTATE_270, 180: Image.Transpose.ROTATE_180,
                                   270: Image.Transpose.ROTATE_90}[rotation])
    return Image.frombytes('RGB', result.size, result.tobytes())


def pixel_check(source, output, crop, rotation):
    left, top, right, bottom = crop
    width, height = right - left, bottom - top
    expected_size = (height, width) if rotation in (90, 270) else (width, height)
    if output.size != expected_size or output.mode != 'RGB':
        return False
    src, dst = source.tobytes(), output.tobytes()
    stride = source.width
    out_width, out_height = expected_size
    for y in range(out_height):
        for x in range(out_width):
            if rotation == 0:
                sx, sy = x, y
            elif rotation == 90:
                sx, sy = y, height - 1 - x
            elif rotation == 180:
                sx, sy = width - 1 - x, height - 1 - y
            else:
                sx, sy = width - 1 - y, x
            a = ((top + sy) * stride + left + sx) * 3
            b = (y * out_width + x) * 3
            if src[a:a + 3] != dst[b:b + 3]:
                return False
    return True


def photo_table(exposure, contrast):
    """sRGB linear-light exposure, then encoded-channel contrast about 127.5."""
    table = []
    for value in range(256):
        encoded = value / 255
        linear = encoded / 12.92 if encoded <= 0.04045 else ((encoded + 0.055) / 1.055) ** 2.4
        linear = min(1.0, linear * 2 ** (exposure / 4))
        encoded = 12.92 * linear if linear <= 0.0031308 else 1.055 * linear ** (1 / 2.4) - 0.055
        exposed = min(255, max(0, int(encoded * 255 + 0.5)))
        table.append(min(255, max(0, ((2 * exposed - 255) * contrast + 25500 + 100) // 200)))
    return table


def render_operations(image, crop, recipe):
    from PIL import Image
    result = render(image, crop, recipe['rotate_cw'])
    table = photo_table(recipe['exposure_quarters'], recipe['contrast_percent'])
    result = result.point(table * 3)
    if recipe['resize'] is not None:
        width, height = recipe['resize']
        sw, sh = result.size
        raw = result.tobytes()
        offsets = [3 * ((2 * x + 1) * sw // (2 * width)) for x in range(width)]
        rows = []
        for y in range(height):
            start = ((2 * y + 1) * sh // (2 * height)) * sw * 3
            rows.append(b''.join(raw[start + x:start + x + 3] for x in offsets))
        result = Image.frombytes('RGB', (width, height), b''.join(rows))
    return result


def operations_check(source, output, crop, recipe):
    """Replay from source coordinates and independently calculate channel values."""
    left, top, right, bottom = crop
    w, h = right - left, bottom - top
    angle = recipe['rotate_cw']
    rw, rh = (h, w) if angle in (90, 270) else (w, h)
    ow, oh = recipe['resize'] or (rw, rh)
    if output.mode != 'RGB' or output.size != (ow, oh):
        return False
    gain = math.pow(2.0, recipe['exposure_quarters'] / 4.0)
    contrast = recipe['contrast_percent']
    lut = []
    for channel in range(256):
        v = channel / 255.0
        v = v / 12.92 if v <= 0.04045 else math.pow((v + 0.055) / 1.055, 2.4)
        v = min(1.0, v * gain)
        v = v * 12.92 if v <= 0.0031308 else 1.055 * math.pow(v, 1.0 / 2.4) - 0.055
        v = min(255, max(0, math.floor(v * 255 + 0.5)))
        lut.append(max(0, min(255, math.floor(((v - 127.5) * contrast / 100 + 127.5) + 0.5))))
    src, dst = source.tobytes(), output.tobytes()
    for y in range(oh):
        for x in range(ow):
            rx, ry = (2 * x + 1) * rw // (2 * ow), (2 * y + 1) * rh // (2 * oh)
            if angle == 0:
                sx, sy = rx, ry
            elif angle == 90:
                sx, sy = ry, h - 1 - rx
            elif angle == 180:
                sx, sy = w - 1 - rx, h - 1 - ry
            else:
                sx, sy = w - 1 - ry, rx
            a = ((top + sy) * source.width + left + sx) * 3
            b = (y * ow + x) * 3
            if any(dst[b + c] != lut[src[a + c]] for c in range(3)):
                return False
    return True


def receipt_for(policy, recipe, raw, output_raw, size, icc):
    receipt = {'schema_version': 1, 'tool_version': VERSION, 'source_sha256': sha(raw),
            'policy_sha256': sha(canonical(policy)), 'recipe_sha256': sha(canonical(recipe)),
            'output_sha256': sha(output_raw), 'source_size': list(size),
            'icc_sha256': sha(icc) if icc else None, 'result_kind': 'EDITED',
            'source_kind_declared': policy['source_kind'], 'coordinate_space': COORDINATES,
            'authorization_evidence': 'POLICY_DIGEST_MATCHED',
            'icc_metadata_review': 'NOT_VERIFIED' if icc else 'NOT_APPLICABLE', 'visual_qa': 'NOT_VERIFIED'}
    if recipe['schema_version'] == 2:
        receipt.update(schema_version=2, render_model='SRGB_QUARTER_EV_CONTRAST_NEAREST_V1',
                       renderer_version=RENDERER_VERSION)
    return receipt


def clean_png(raw, icc):
    """Reject ancillary metadata and trailing data outside the allowed ICC profile."""
    if not raw.startswith(b'\x89PNG\r\n\x1a\n'):
        return False
    offset, kinds, compressed = 8, [], bytearray()
    dimensions = None
    while offset + 12 <= len(raw):
        if len(kinds) >= 65536:
            return False
        length = struct.unpack_from('>I', raw, offset)[0]
        end = offset + 12 + length
        if end > len(raw):
            return False
        kind = raw[offset + 4:offset + 8]
        if kind not in (b'IHDR', b'iCCP', b'IDAT', b'IEND'):
            return False
        if zlib.crc32(raw[offset + 4:end - 4]) != struct.unpack_from('>I', raw, end - 4)[0]:
            return False
        payload = raw[offset + 8:end - 4]
        if kind == b'IHDR':
            if len(payload) != 13:
                return False
            width, height, depth, color, compression, filtering, interlace = struct.unpack('>IIBBBBB', payload)
            if not width or not height or width * height > MAX_PIXELS or (depth, color, compression, filtering, interlace) != (8, 2, 0, 0, 0):
                return False
            dimensions = (width, height)
        elif kind == b'iCCP':
            prefix = b'ICC Profile\x00\x00'
            if icc is None or not payload.startswith(prefix):
                return False
            try:
                decoder = zlib.decompressobj()
                profile = decoder.decompress(payload[len(prefix):], 4 * 1024 * 1024 + 1)
                if not decoder.eof or decoder.unused_data or decoder.unconsumed_tail or profile != icc:
                    return False
            except zlib.error:
                return False
        elif kind == b'IDAT':
            compressed.extend(payload)
        kinds.append(kind)
        if kind == b'IEND':
            if not (end == len(raw) and length == 0 and dimensions and kinds[0] == b'IHDR' and
                    kinds.count(b'IHDR') == 1 and kinds.count(b'iCCP') == int(icc is not None) and b'IDAT' in kinds):
                return False
            width, height = dimensions
            expected = (width * 3 + 1) * height
            try:
                decoder = zlib.decompressobj()
                pixels = decoder.decompress(compressed, expected + 1)
                return (len(pixels) == expected and decoder.eof and
                        not decoder.unused_data and not decoder.unconsumed_tail)
            except zlib.error:
                return False
        offset = end
    return False


def verify(source, policy, recipe, output_dir, *, policy_sha256):
    from PIL import Image
    output_dir = Path(output_dir)
    no_links(output_dir, directory=True)
    with os.scandir(output_dir) as entries:
        names = set()
        for entry in entries:
            names.add(entry.name)
            if len(names) > 2:
                raise ValueError('OUTPUT_ENTRIES')
    if names != {'edited.png', 'receipt.json'}:
        raise ValueError('OUTPUT_ENTRIES')
    raw = read_file(source, MAX_BYTES)
    image, icc = decode(raw)
    crop = scope(policy, recipe, raw, image.size, policy_sha256, icc)
    output_raw = read_file(Path(output_dir) / 'edited.png', MAX_BYTES)
    if not clean_png(output_raw, icc):
        raise ValueError('OUTPUT_METADATA')
    receipt = parse_json(read_file(output_dir / 'receipt.json', MAX_JSON))
    expected = receipt_for(policy, recipe, raw, output_raw, image.size, icc)
    if receipt != expected:
        raise ValueError('RECEIPT_MISMATCH')
    with Image.open(io.BytesIO(output_raw), formats=('PNG',)) as output:
        matches = (operations_check(image, output, crop, recipe) if recipe['schema_version'] == 2 else
                   pixel_check(image, output, crop, recipe['rotate_cw']))
        if (output.info.get('icc_profile') != icc or output.getexif() or
                not matches):
            raise ValueError('PIXEL_OR_METADATA_MISMATCH')
    return {'status': 'PASS', 'visual_qa': 'NOT_VERIFIED'}


def build(source, policy, recipe, output_dir, *, policy_sha256):
    raw = read_file(source, MAX_BYTES)
    image, icc = decode(raw)
    crop = scope(policy, recipe, raw, image.size, policy_sha256, icc)
    result = (render_operations(image, crop, recipe) if recipe['schema_version'] == 2 else
              render(image, crop, recipe['rotate_cw']))
    buffer = io.BytesIO()
    result.save(buffer, format='PNG', **({'icc_profile': icc} if icc else {}))
    output_raw = buffer.getvalue()
    if len(output_raw) > MAX_BYTES:
        raise ValueError('OUTPUT_SIZE')
    receipt = receipt_for(policy, recipe, raw, output_raw, image.size, icc)
    output_dir = Path(output_dir)
    no_links(output_dir.parent, directory=True)
    output_dir.mkdir(mode=0o700, exist_ok=False)
    for name, payload in (('edited.png', output_raw), ('receipt.json', canonical(receipt) + b'\n')):
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, 'O_BINARY', 0)
        with os.fdopen(os.open(output_dir / name, flags, 0o600), 'wb') as stream:
            stream.write(payload)
    return verify(source, policy, recipe, output_dir, policy_sha256=policy_sha256)


def inspect(source):
    raw = read_file(source, MAX_BYTES)
    image, icc = decode(raw)
    return {'status': 'INSPECTED', 'source_sha256': sha(raw), 'oriented_size': list(image.size),
            'coordinate_space': COORDINATES, 'icc_sha256': sha(icc) if icc else None,
            'source_kind': 'NOT_VERIFIED'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    intake = commands.add_parser('inspect')
    intake.add_argument('--source', required=True, type=Path)
    for command in ('build', 'verify'):
        operation = commands.add_parser(command)
        operation.add_argument('--source', required=True, type=Path)
        operation.add_argument('--policy', required=True, type=Path)
        operation.add_argument('--policy-sha256', required=True)
        operation.add_argument('--recipe', required=True, type=Path)
        operation.add_argument('--output-dir', required=True, type=Path)
    args = parser.parse_args()
    try:
        if args.command == 'inspect':
            result = inspect(args.source)
        else:
            policy = parse_json(read_file(args.policy, MAX_JSON))
            recipe = parse_json(read_file(args.recipe, MAX_JSON))
            result = (build if args.command == 'build' else verify)(
                args.source, policy, recipe, args.output_dir, policy_sha256=args.policy_sha256)
    except (OSError, ValueError, TypeError, KeyError, ImportError, SyntaxError, RecursionError, OverflowError):
        print('EDIT_REJECTED_OR_REVIEW_REQUIRED', file=sys.stderr)
        return 1
    print(json.dumps(result))
    return 0


if __name__ == '__main__':
    sys.exit(main())
