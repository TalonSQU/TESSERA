#!/usr/bin/env python3
"""Check declared commercial readiness evidence without accessing a store."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

CHECKS = ('catalog', 'pricing', 'checkout', 'delivery', 'returns', 'contact')


def evaluate(data):
    if not isinstance(data, dict) or set(data) != {'schema_version', 'snapshot', 'checks'}:
        raise ValueError('invalid contract')
    if type(data['schema_version']) is not int or data['schema_version'] != 1:
        raise ValueError('invalid version')
    if not isinstance(data['snapshot'], str) or not data['snapshot'].strip():
        raise ValueError('missing snapshot')
    checks = data['checks']
    if not isinstance(checks, dict) or set(checks) - set(CHECKS):
        raise ValueError('invalid checks')
    results = {}
    for key in CHECKS:
        row = checks.get(key)
        if row is None:
            results[key] = 'NOT_VERIFIED'
            continue
        if not isinstance(row, dict) or set(row) != {'result', 'evidence'}:
            raise ValueError('invalid row')
        if row['result'] not in ('PASS', 'FAIL', 'UNKNOWN'):
            raise ValueError('invalid result')
        if not isinstance(row['evidence'], str) or len(row['evidence']) > 500:
            raise ValueError('invalid evidence')
        results[key] = ('NOT_VERIFIED' if not row['evidence'].strip() or row['result'] == 'UNKNOWN'
                        else row['result'] + '_RECORDED')
    status = ('FAIL_RECORDED' if 'FAIL_RECORDED' in results.values() else
              'NOT_VERIFIED' if 'NOT_VERIFIED' in results.values() else 'PASS_RECORDED')
    return {'status': status, 'checks': results, 'source_authenticity': 'NOT_VERIFIED'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.input.is_symlink() or not args.input.is_file():
            raise ValueError('invalid file')
        with args.input.open('rb') as stream:
            raw = stream.read(65537)
        if len(raw) > 65536:
            raise ValueError('input limit')
        def unique(pairs):
            obj = {}
            for key, value in pairs:
                if key in obj:
                    raise ValueError('duplicate key')
                obj[key] = value
            return obj
        result = evaluate(json.loads(raw.decode('utf-8'), object_pairs_hook=unique))
        result['input_sha256'] = hashlib.sha256(raw).hexdigest()
        print(json.dumps(result, sort_keys=True))
        return {'PASS_RECORDED': 0, 'FAIL_RECORDED': 1, 'NOT_VERIFIED': 2}[result['status']]
    except (OSError, ValueError, TypeError, RecursionError):
        print('BLOCKED: INVALID_INPUT', file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
