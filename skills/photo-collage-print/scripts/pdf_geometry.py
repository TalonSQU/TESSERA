#!/usr/bin/env python3
"""Check effective PDF page geometry with an explicitly selected Poppler pdfinfo."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import threading

from batch_export import open_regular

MAX_PDF_BYTES = 32 * 1024 * 1024
MAX_PAGES = 20
MAX_TOOL_OUTPUT = 256 * 1024
TIMEOUT_SECONDS = 20
TOLERANCE_PT = 0.1
NUMBER = r'-?\d+(?:\.\d+)?'
PAGE_FIELD = re.compile(r'^Page[ \t]+(\d+)[ \t]+(MediaBox|CropBox|BleedBox|TrimBox|rot):[ \t]*(.*)$')


def run_pdfinfo(executable, raw, max_pages):
    executable = Path(executable)
    if not executable.is_absolute():
        raise ValueError('PDF_TOOL_PATH')
    executable = executable.resolve(strict=True)
    if (not executable.is_file() or (os.name == 'nt' and executable.suffix.lower() != '.exe') or
            (os.name != 'nt' and not os.access(executable, os.X_OK))):
        raise ValueError('PDF_TOOL_PATH')
    env = dict(os.environ, LC_ALL='C', LANG='C')
    process = subprocess.Popen([str(executable), '-box', '-f', '1', '-l', str(max_pages), '-'],
                               stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                               shell=False, env=env)
    failed = threading.Event()
    output = [bytearray(), bytearray()]

    def stop():
        try:
            process.kill()
        except OSError:
            pass

    def read(stream, index):
        try:
            with stream:
                while chunk := stream.read(8192):
                    if len(output[index]) + len(chunk) > MAX_TOOL_OUTPUT:
                        failed.set()
                        stop()
                        return
                    output[index].extend(chunk)
        except OSError:
            failed.set()

    def write():
        try:
            with process.stdin:
                process.stdin.write(raw)
        except OSError:
            failed.set()

    threads = [threading.Thread(target=read, args=(process.stdout, 0), daemon=True),
               threading.Thread(target=read, args=(process.stderr, 1), daemon=True),
               threading.Thread(target=write, daemon=True)]
    for thread in threads:
        thread.start()
    try:
        process.wait(timeout=TIMEOUT_SECONDS)
    except subprocess.TimeoutExpired as exc:
        stop()
        process.wait(timeout=5)
        raise ValueError('PDF_TOOL_TIMEOUT') from exc
    finally:
        for thread in threads:
            thread.join(timeout=2)
    if (failed.is_set() or any(thread.is_alive() for thread in threads) or
            process.returncode != 0 or output[1].strip()):
        raise ValueError('PDF_TOOL_FAILED')
    return bytes(output[0])


def parse_boxes(raw):
    try:
        text = raw.decode('ascii')
    except UnicodeError:
        # Document metadata may be non-ASCII. Only ASCII geometry lines matter.
        text = raw.decode('ascii', errors='replace')
    text = '\n'.join(text.splitlines())
    counts = re.findall(r'(?m)^Pages:[ \t]*(\d+)[ \t]*$', text)
    encrypted = re.findall(r'(?m)^Encrypted:[ \t]*(\S+)', text)
    if len(counts) != 1 or encrypted != ['no'] or not 1 <= int(counts[0]) <= MAX_PAGES:
        raise ValueError('PDF_PAGE_COUNT_OR_ENCRYPTION')
    count = int(counts[0])
    pages = {i: {} for i in range(1, count + 1)}
    for line in text.splitlines():
        match = PAGE_FIELD.fullmatch(line)
        if not match:
            continue
        index, field, value = int(match[1]), match[2], match[3].strip()
        if index not in pages or field in pages[index]:
            raise ValueError('PDF_BOX_OUTPUT')
        if field == 'rot':
            if value != '0':
                raise ValueError('PDF_ROTATION')
            pages[index][field] = 0
        else:
            tokens = value.split()
            if len(tokens) != 4 or any(not re.fullmatch(NUMBER, token) for token in tokens):
                raise ValueError('PDF_BOX_OUTPUT')
            box = [float(token) for token in tokens]
            if any(not math.isfinite(v) or abs(v) > 10_000_000 for v in box):
                raise ValueError('PDF_BOX_OUTPUT')
            pages[index][field] = box
    if any(set(page) != {'rot', 'MediaBox', 'CropBox', 'BleedBox', 'TrimBox'} for page in pages.values()):
        raise ValueError('PDF_BOX_OUTPUT')
    return pages


def contains(outer, inner):
    return (outer[0] <= inner[0] + TOLERANCE_PT and outer[1] <= inner[1] + TOLERANCE_PT and
            outer[2] + TOLERANCE_PT >= inner[2] and outer[3] + TOLERANCE_PT >= inner[3])


def check_pdf(path, pdfinfo, *, trim_mm, bleed_mm):
    if (not isinstance(trim_mm, (tuple, list)) or len(trim_mm) != 2 or
            any(type(v) not in (int, float) or not math.isfinite(v) or not 10 <= v <= 2000 for v in trim_mm) or
            type(bleed_mm) not in (int, float) or not math.isfinite(bleed_mm) or not 0 < bleed_mm <= 20):
        raise ValueError('PDF_GEOMETRY_OPTIONS')
    path = Path(path)
    if path.suffix.lower() != '.pdf':
        raise ValueError('PDF_INPUT')
    with open_regular(path) as stream:
        raw = stream.read(MAX_PDF_BYTES + 1)
    if not raw.startswith(b'%PDF-') or len(raw) > MAX_PDF_BYTES:
        raise ValueError('PDF_INPUT')
    digest = hashlib.sha256(raw).hexdigest()
    pages = parse_boxes(run_pdfinfo(pdfinfo, raw, MAX_PAGES))
    width, height = (v * 72 / 25.4 for v in trim_mm)
    bleed = bleed_mm * 72 / 25.4
    result = []
    for index, page in pages.items():
        media, crop, outer, trim = (page[key] for key in ('MediaBox', 'CropBox', 'BleedBox', 'TrimBox'))
        if (any(box[2] <= box[0] or box[3] <= box[1] for box in (media, crop, outer, trim)) or
                not contains(media, crop) or not contains(media, outer) or not contains(outer, trim) or
                abs(trim[2] - trim[0] - width) > TOLERANCE_PT or
                abs(trim[3] - trim[1] - height) > TOLERANCE_PT or
                any(v + TOLERANCE_PT < bleed for v in
                    (trim[0] - outer[0], trim[1] - outer[1], outer[2] - trim[2], outer[3] - trim[3]))):
            raise ValueError('PDF_GEOMETRY_MISMATCH')
        result.append({'page': index, 'media_pt': media, 'crop_pt': crop, 'bleed_pt': outer, 'trim_pt': trim})
    with open_regular(path) as stream:
        if hashlib.sha256(stream.read(MAX_PDF_BYTES + 1)).hexdigest() != digest:
            raise ValueError('PDF_INPUT_CHANGED')
    return {'status': 'EFFECTIVE_GEOMETRY_PASS', 'sha256': digest, 'pages': result,
            'tolerance_pt': TOLERANCE_PT, 'explicit_boxes': 'NOT_VERIFIED', 'pdf_x': 'NOT_VERIFIED',
            'icc': 'NOT_VERIFIED', 'bleed_content': 'NOT_VERIFIED', 'print_qa': 'NOT_VERIFIED'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pdf', type=Path)
    parser.add_argument('--pdfinfo', type=Path, required=True)
    parser.add_argument('--trim-mm', type=float, nargs=2, required=True)
    parser.add_argument('--bleed-mm', type=float, required=True)
    args = parser.parse_args()
    try:
        result = check_pdf(args.pdf, args.pdfinfo, trim_mm=args.trim_mm, bleed_mm=args.bleed_mm)
    except (OSError, ValueError, subprocess.SubprocessError):
        print('PDF_GEOMETRY_BLOCKED', file=sys.stderr)
        return 1
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == '__main__':
    sys.exit(main())
