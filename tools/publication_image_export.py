#!/usr/bin/env python3
"""Export a bounded local RGB/RGBA PNG crop. No network or publication."""
from __future__ import annotations

import argparse
from bisect import bisect_left
from datetime import date
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import struct
import sys
import zlib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.publication_crop import simulate
from tools.publication_media import inspect_png
from tools.publication_preflight import validate_telegram_story_photo

PRESETS = {"feed": (1080, 1080), "story": (1080, 1920)}
SIGNATURE = b"\x89PNG\r\n\x1a\n"


def pack_helpers():
    spec = importlib.util.spec_from_file_location(
        "publication_asset_pack", ROOT / "skills/design-direction/scripts/asset_pack.py")
    if spec is None or spec.loader is None:
        raise ValueError("asset validator unavailable")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def paeth(a, b, c):
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    return a if pa <= pb and pa <= pc else b if pb <= pc else c


def decode_rows(blob, width, height):
    # The caller has already checked CRC, bounds, profile and inflated length.
    channels = 3 if blob[25] == 2 else 4
    pos, parts = 8, []
    while pos < len(blob):
        size, kind = struct.unpack_from(">I4s", blob, pos)
        if kind == b"IDAT":
            parts.append(blob[pos + 8:pos + 8 + size])
        pos += size + 12
    raw = zlib.decompress(b"".join(parts))
    stride = width * channels
    previous = bytearray(stride)
    rows = []
    for y in range(height):
        offset = y * (stride + 1)
        mode = raw[offset]
        row = bytearray(raw[offset + 1:offset + 1 + stride])
        if mode:
            for i in range(stride):
                a = row[i - channels] if i >= channels else 0
                b = previous[i]
                c = previous[i - channels] if i >= channels else 0
                predictor = (a if mode == 1 else b if mode == 2 else
                             (a + b) // 2 if mode == 3 else paeth(a, b, c))
                row[i] = (row[i] + predictor) & 255
        rows.append(row)
        previous = row
    return rows, channels


def chunk(kind, data):
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xffffffff)


def export_png(blob, expected_sha256, platform, surface, regions, today):
    if (type(expected_sha256) is not str or not re.fullmatch(r"[a-f0-9]{64}", expected_sha256)
            or hashlib.sha256(blob).hexdigest() != expected_sha256):
        raise ValueError("source digest mismatch")
    if platform not in ("vk", "telegram") or surface not in PRESETS or type(today) is not date:
        raise ValueError("unsupported export")
    media = inspect_png(blob)
    tw, th = PRESETS[surface]
    frame = simulate(media["width"], media["height"], tw, th, regions)
    if frame["clipped_ordinals"]:
        raise ValueError("protected region clipped")
    l, t, r, b = frame["crop"]
    xs = [l + x * (r - l) // tw for x in range(tw)]
    ys = [t + y * (b - t) // th for y in range(th)]
    # A rectangle inside the crop may still miss every nearest-neighbor
    # sample when reducing the image. Require a sample on both axes.
    for left, top, right, bottom in regions:
        ix, iy = bisect_left(xs, left), bisect_left(ys, top)
        if ix == len(xs) or xs[ix] >= right or iy == len(ys) or ys[iy] >= bottom:
            raise ValueError("protected region not sampled")
    rows, channels = decode_rows(blob, media["width"], media["height"])
    offsets = [x * channels for x in xs]
    compressor = zlib.compressobj(6)
    compressed = []
    last_y, scanline = None, None
    for sy in ys:
        if sy != last_y:
            row = rows[sy]
            scanline = b"\0" + b"".join(row[x:x + channels] for x in offsets)
            last_y = sy
        part = compressor.compress(scanline)
        if part:
            compressed.append(part)
    compressed.append(compressor.flush())
    out = (SIGNATURE + chunk(b"IHDR", struct.pack(">IIBBBBB", tw, th, 8, 2 if channels == 3 else 6, 0, 0, 0))
           + chunk(b"IDAT", b"".join(compressed)) + chunk(b"IEND", b""))
    output = inspect_png(out)
    story_rules = None
    if platform == "telegram" and surface == "story":
        story_rules = validate_telegram_story_photo(
            {k: output[k] for k in ("width", "height", "bytes")}, today)["rules"]
        if story_rules != "DECLARED_LIMITS_PASS":
            raise ValueError("story rules not verified")
    return out, {"schema_version": 1, "platform": platform, "surface": surface,
                 "source_sha256": expected_sha256, "output_sha256": output["sha256"],
                 "width": tw, "height": th, "bytes": len(out), "crop": frame["crop"],
                 "protected_regions": len(regions), "resampling": "NEAREST_NEIGHBOR",
                 "upscaled": r - l < tw or b - t < th, "png_structure": "PASS",
                 "story_rules": story_rules, "content_review": "NOT_VERIFIED",
                 "native_preview": "NOT_VERIFIED", "publication": "NOT_RUN",
                 "authorization_granted": False}


def region(value):
    try:
        box = tuple(int(v) for v in value.split(","))
        if len(box) != 4:
            raise ValueError
        return box
    except ValueError:
        raise argparse.ArgumentTypeError("expected left,top,right,bottom") from None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--sha256", required=True, help="Independently recorded source SHA-256")
    parser.add_argument("--platform", choices=("vk", "telegram"), required=True)
    parser.add_argument("--surface", choices=tuple(PRESETS), required=True)
    parser.add_argument("--region", type=region, action="append", default=[],
                        help="Protected source rectangle, repeatable")
    args = parser.parse_args()
    try:
        pack = pack_helpers()
        blob = pack.read_regular(args.source, pack.MAX_MEMBER)
        out, report = export_png(blob, args.sha256, args.platform, args.surface, args.region, date.today())
        pack.write_new(args.output, out)
    except (OSError, ValueError, TypeError, RuntimeError, OverflowError):
        print("BLOCKED: INVALID_EXPORT_INPUT_OR_OUTPUT", file=sys.stderr)
        return 2
    print(json.dumps(report, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
