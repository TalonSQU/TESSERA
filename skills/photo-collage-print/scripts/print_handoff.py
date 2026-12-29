#!/usr/bin/env python3
"""Read-only technical verification and external approval binding for print handoff."""
from __future__ import annotations

import argparse
from contextlib import closing
import hashlib
import json
from pathlib import Path
import re
import sys

from batch_export import open_regular
from color_management import rgb_profile
from export_cmyk_tiff import printer_profile
from print_bleed import density_matches
from validate_template import MAX_BYTES, load
from verify_collage import MAX_OUTPUT_BYTES, MAX_OUTPUT_PIXELS, hash_stream

EVIDENCE_ID = re.compile(r'[A-Za-z0-9][A-Za-z0-9_-]{0,63}\Z')


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True) + '\n').encode('utf-8')


def read_document(path):
    with open_regular(Path(path)) as stream:
        raw = stream.read(MAX_BYTES + 1)
    return raw, load(raw)


def artifact_hash(path):
    with open_regular(Path(path)) as stream:
        return hash_stream(stream, MAX_OUTPUT_BYTES)


def inspect(rgb_path, cmyk_path, conversion_path):
    """Recheck files and the actual RGB-to-CMYK transform without writing them."""
    from PIL import Image, ImageCms

    rgb_path, cmyk_path = Path(rgb_path), Path(cmyk_path)
    if rgb_path.suffix.lower() not in ('.png', '.tif', '.tiff') or cmyk_path.suffix.lower() not in ('.tif', '.tiff'):
        raise ValueError('HANDOFF_FORMAT')
    report_raw, report = read_document(conversion_path)
    if (not isinstance(report, dict) or type(report.get('dpi')) is not int or
            not 72 <= report['dpi'] <= 1200):
        raise ValueError('HANDOFF_CONVERSION')
    dpi = report['dpi']
    rgb_hash, cmyk_hash = artifact_hash(rgb_path), artifact_hash(cmyk_path)
    with open_regular(rgb_path) as rgb_stream, open_regular(cmyk_path) as cmyk_stream:
        with closing(Image.open(rgb_stream)) as rgb, closing(Image.open(cmyk_stream)) as cmyk:
            if (rgb.format not in ('PNG', 'TIFF') or rgb.mode != 'RGB' or cmyk.format != 'TIFF' or
                    cmyk.mode != 'CMYK' or getattr(rgb, 'n_frames', 1) != 1 or
                    getattr(cmyk, 'n_frames', 1) != 1 or rgb.getexif().get(274, 1) != 1 or
                    cmyk.getexif().get(274, 1) != 1 or rgb.size != cmyk.size or
                    rgb.width * rgb.height > MAX_OUTPUT_PIXELS or
                    not density_matches(rgb.info.get('dpi'), dpi) or
                    not density_matches(cmyk.info.get('dpi'), dpi)):
                raise ValueError('HANDOFF_FORMAT')
            source_raw, target_raw = rgb.info.get('icc_profile'), cmyk.info.get('icc_profile')
            try:
                source_profile = rgb_profile(source_raw)
                target_profile = printer_profile(target_raw)
                converted = ImageCms.profileToProfile(rgb, source_profile, target_profile,
                    outputMode='CMYK', renderingIntent=ImageCms.Intent.RELATIVE_COLORIMETRIC)
            except (ValueError, OSError, ImageCms.PyCMSError) as exc:
                raise ValueError('HANDOFF_PROFILE') from exc
            try:
                if hashlib.sha256(converted.tobytes()).digest() != hashlib.sha256(cmyk.tobytes()).digest():
                    raise ValueError('HANDOFF_PIXELS')
            finally:
                converted.close()
            size = list(rgb.size)
    target_hash = hashlib.sha256(target_raw).hexdigest()
    expected_report = {'status': 'CMYK_TIFF_CREATED', 'source_sha256': rgb_hash,
                       'output_sha256': cmyk_hash, 'target_icc_sha256': target_hash,
                       'dpi': dpi, 'intent': 'RELATIVE_COLORIMETRIC', 'print_qa': 'NOT_VERIFIED'}
    if report != expected_report:
        raise ValueError('HANDOFF_CONVERSION')
    if (artifact_hash(rgb_path) != rgb_hash or artifact_hash(cmyk_path) != cmyk_hash or
            read_document(conversion_path)[0] != report_raw):
        raise ValueError('HANDOFF_CHANGED')
    return {'schema_version': 1, 'technical_status': 'PASS', 'rgb_sha256': rgb_hash,
            'cmyk_sha256': cmyk_hash, 'conversion_report_sha256': hashlib.sha256(report_raw).hexdigest(),
            'rgb_icc_sha256': hashlib.sha256(source_raw).hexdigest(), 'cmyk_icc_sha256': target_hash,
            'size_px': size, 'dpi': dpi, 'intent': 'RELATIVE_COLORIMETRIC',
            'visual_qa': 'NOT_VERIFIED', 'print_qa': 'NOT_VERIFIED'}


def attest(manifest_raw, attestation=None):
    """Record external decisions only when explicitly bound to these manifest bytes."""
    digest = hashlib.sha256(manifest_raw).hexdigest()
    if attestation is None:
        return {'manifest_sha256': digest, 'approval_evidence': 'NOT_VERIFIED',
                'visual_qa': 'NOT_VERIFIED', 'print_qa': 'NOT_VERIFIED', 'handoff_status': 'NOT_VERIFIED'}
    fields = {'schema_version', 'manifest_sha256', 'visual_qa', 'print_qa',
              'visual_evidence', 'print_evidence'}
    if (not isinstance(attestation, dict) or set(attestation) != fields or
            type(attestation['schema_version']) is not int or attestation['schema_version'] != 1 or
            attestation['manifest_sha256'] != digest):
        raise ValueError('HANDOFF_ATTESTATION')
    for kind in ('visual', 'print'):
        decision, evidence = attestation[kind + '_qa'], attestation[kind + '_evidence']
        if (decision not in ('APPROVED', 'REJECTED', 'NOT_VERIFIED') or
                (decision == 'NOT_VERIFIED' and evidence is not None) or
                (decision != 'NOT_VERIFIED' and (not isinstance(evidence, str) or not EVIDENCE_ID.fullmatch(evidence)))):
            raise ValueError('HANDOFF_ATTESTATION')
    decisions = (attestation['visual_qa'], attestation['print_qa'])
    status = ('BLOCKED' if 'REJECTED' in decisions else
              'READY_FOR_HANDOFF' if decisions == ('APPROVED', 'APPROVED') else 'NOT_VERIFIED')
    return {'manifest_sha256': digest, 'approval_evidence': 'USER_ATTESTED',
            'visual_qa': decisions[0], 'print_qa': decisions[1], 'handoff_status': status}


def verify(rgb_path, cmyk_path, conversion_path, manifest_path, attestation_path=None):
    raw, manifest = read_document(manifest_path)
    expected = inspect(rgb_path, cmyk_path, conversion_path)
    if canonical(manifest) != canonical(expected):
        raise ValueError('HANDOFF_MANIFEST')
    approval_raw = None
    approval = None
    if attestation_path is not None:
        approval_raw, approval = read_document(attestation_path)
        if not isinstance(approval, dict):
            raise ValueError('HANDOFF_ATTESTATION')
    if read_document(manifest_path)[0] != raw:
        raise ValueError('HANDOFF_CHANGED')
    return {'technical_status': 'PASS', **attest(raw, approval),
            'attestation_sha256': hashlib.sha256(approval_raw).hexdigest() if approval_raw is not None else None}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    for name in ('manifest', 'verify'):
        command = commands.add_parser(name)
        for field in ('rgb', 'cmyk', 'conversion'):
            command.add_argument(field, type=Path)
        if name == 'verify':
            command.add_argument('manifest', type=Path)
            command.add_argument('--attestation', type=Path)
    args = parser.parse_args()
    try:
        if args.command == 'manifest':
            result = inspect(args.rgb, args.cmyk, args.conversion)
        else:
            result = verify(args.rgb, args.cmyk, args.conversion, args.manifest, args.attestation)
    except (OSError, ValueError, ImportError, TypeError):
        print('HANDOFF_BLOCKED', file=sys.stderr)
        return 1
    sys.stdout.buffer.write(canonical(result))
    return 0 if args.command == 'manifest' or result['handoff_status'] == 'READY_FOR_HANDOFF' else 1


if __name__ == '__main__':
    sys.exit(main())
