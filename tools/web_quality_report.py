#!/usr/bin/env python3
"""Normalize supplied axe or Lighthouse JSON without launching a browser."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import stat
import sys

LIMIT = 8 * 1024 * 1024
ID = re.compile(r'[a-z0-9][a-z0-9-]{0,99}\Z')
CATEGORIES = {'performance', 'accessibility', 'best-practices', 'seo', 'pwa'}
IMPACTS = {'minor', 'moderate', 'serious', 'critical', None}


def require(condition):
    if not condition:
        raise ValueError('invalid report')


def read_report(path):
    path = Path(path).absolute()
    for part in (*reversed(path.parents), path):
        info = part.lstat()
        require(not stat.S_ISLNK(info.st_mode) and not getattr(info, 'st_file_attributes', 0) & 0x400)
    require(stat.S_ISREG(info.st_mode) and info.st_size <= LIMIT)
    with path.open('rb') as stream:
        raw = stream.read(LIMIT + 1)
    require(0 < len(raw) <= LIMIT)

    def unique(pairs):
        obj = {}
        for key, value in pairs:
            require(key not in obj)
            obj[key] = value
        return obj

    def invalid(_):
        raise ValueError('invalid number')

    return raw, json.loads(raw.decode('utf-8'), object_pairs_hook=unique, parse_constant=invalid)


def identifier(value):
    require(isinstance(value, str) and ID.fullmatch(value))
    return value


def score(value):
    require(value is None or type(value) in (float, int) and math.isfinite(value) and 0 <= value <= 1)
    return value


def normalize_axe(data):
    require(isinstance(data, dict))
    groups = {}
    for group in ('violations', 'incomplete', 'passes', 'inapplicable'):
        rows = data.get(group)
        require(isinstance(rows, list) and len(rows) <= 10000)
        entries = []
        for row in rows:
            require(isinstance(row, dict) and isinstance(row.get('nodes'), list))
            impact = row.get('impact')
            require(impact in IMPACTS)
            entries.append({'id': identifier(row.get('id')), 'impact': impact, 'nodes': len(row['nodes'])})
        require(len({e['id'] for e in entries}) == len(entries))
        groups[group] = sorted(entries, key=lambda e: e['id'])
    return {'groups': groups, 'review_required': bool(groups['incomplete']),
            'assessed': bool(groups['passes'] or groups['violations'] or groups['incomplete']),
            'violation_rules': len(groups['violations'])}


def normalize_lighthouse(data):
    require(isinstance(data, dict) and isinstance(data.get('categories'), dict))
    categories = {}
    for key, value in data['categories'].items():
        if key not in CATEGORIES:
            continue
        require(isinstance(value, dict) and 'score' in value)
        categories[key] = score(value['score'])
    require(categories)
    return {'categories': categories, 'runtime_error': data.get('runtimeError') is not None}


def minimums(values):
    result = {}
    for item in values:
        key, sep, raw = item.partition('=')
        require(sep and key in CATEGORIES and key not in result)
        value = float(raw)
        require(score(value) is not None)
        result[key] = value
    return result


def evaluate(kind, data, raw, thresholds=None, fail_on_violations=False):
    thresholds = thresholds or {}
    require(kind in ('axe', 'lighthouse') and not (kind == 'axe' and thresholds)
            and not (kind == 'lighthouse' and fail_on_violations))
    result = normalize_axe(data) if kind == 'axe' else normalize_lighthouse(data)
    gate = 'NOT_REQUESTED'
    if fail_on_violations:
        gate = ('FAIL' if result['violation_rules'] else 'NOT_VERIFIED'
                if result['review_required'] or not result['assessed'] else 'PASS')
    if thresholds:
        scores = result['categories']
        if result['runtime_error'] or any(scores.get(key) is None for key in thresholds):
            gate = 'NOT_VERIFIED'
        else:
            gate = 'FAIL' if any(scores[key] < val for key, val in thresholds.items()) else 'PASS'
    return {'schema_version': 1, 'source_format': kind, 'source_sha256': hashlib.sha256(raw).hexdigest(),
            'result': result, 'gate': gate, 'source_authenticity': 'NOT_VERIFIED'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--format', choices=('axe', 'lighthouse'), required=True)
    parser.add_argument('--input', type=Path, required=True)
    parser.add_argument('--minimum', action='append', default=[], metavar='CATEGORY=SCORE')
    parser.add_argument('--fail-on-violations', action='store_true')
    args = parser.parse_args()
    try:
        raw, data = read_report(args.input)
        report = evaluate(args.format, data, raw, minimums(args.minimum), args.fail_on_violations)
        print(json.dumps(report, sort_keys=True, indent=2))
        return {'FAIL': 1, 'NOT_VERIFIED': 2}.get(report['gate'], 0)
    except (OSError, ValueError, TypeError, RecursionError, OverflowError):
        print('BLOCKED: INVALID_WEB_REPORT_OR_GATE', file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
