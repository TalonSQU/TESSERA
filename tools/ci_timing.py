#!/usr/bin/env python3
"""Summarize supplied GitHub Actions job timings without making requests."""
import argparse
from collections import Counter
from datetime import datetime
import json
import re
import sys

MAX_BYTES = 8 * 1024 * 1024
STAMP = re.compile(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z\Z')


class TimingError(ValueError):
    pass


def require(condition, reason):
    if not condition:
        raise TimingError(reason)


def positive(value):
    return type(value) is int and 0 < value < 2**63


def timestamp(value):
    require(type(value) is str and STAMP.fullmatch(value), 'TIMING_TIMESTAMP')
    try:
        return datetime.strptime(value, '%Y-%m-%dT%H:%M:%SZ')
    except ValueError:
        raise TimingError('TIMING_TIMESTAMP') from None


def summarize(data, run_id, attempt, head_sha):
    require(positive(run_id) and positive(attempt) and type(head_sha) is str and
            re.fullmatch(r'[0-9a-f]{40}', head_sha) and head_sha != '0' * 40, 'TIMING_IDENTITY')
    require(type(data) is dict and type(data.get('jobs')) is list and
            type(data.get('total_count')) is int and 0 < data['total_count'] <= 1000 and
            data['total_count'] == len(data['jobs']), 'TIMING_COVERAGE')
    ids, rows, events, conclusions = set(), [], [], Counter()
    for job in data['jobs']:
        require(type(job) is dict and positive(job.get('id')) and job['id'] not in ids,
                'TIMING_JOB_ID')
        ids.add(job['id'])
        require(type(job.get('run_id')) is int and job['run_id'] == run_id and
                type(job.get('run_attempt')) is int and job['run_attempt'] == attempt and
                job.get('head_sha') == head_sha, 'TIMING_IDENTITY')
        name, conclusion = job.get('name'), job.get('conclusion')
        require(job.get('status') == 'completed' and type(name) is str and
                0 < len(name) <= 128 and name.isprintable() and type(conclusion) is str and
                re.fullmatch(r'[a-z_]{1,32}', conclusion), 'TIMING_JOB_STATE')
        start, end = timestamp(job.get('started_at')), timestamp(job.get('completed_at'))
        require(end >= start, 'TIMING_INTERVAL')
        seconds = int((end - start).total_seconds())
        rows.append((start, end, dict(id=job['id'], name=name, seconds=seconds, conclusion=conclusion)))
        conclusions[conclusion] += 1
        if seconds:
            events.extend(((start, 1), (end, -1)))
    active = peak = 0
    for _, delta in sorted(events):  # End before start at an equal timestamp.
        active += delta
        peak = max(peak, active)
    return dict(status='SUPPLIED_TIMINGS', run_id=run_id, attempt=attempt, head_sha=head_sha,
                job_count=len(rows), wall_seconds=int((max(r[1] for r in rows) - min(r[0] for r in rows)).total_seconds()),
                job_seconds=sum(r[2]['seconds'] for r in rows), peak_overlap=peak,
                conclusions=dict(sorted(conclusions.items())),
                longest=[r[2] for r in sorted(rows, key=lambda r: (-r[2]['seconds'], r[2]['id']))[:10]],
                ci_acceptance='NOT_VERIFIED', source_authenticity='NOT_VERIFIED')


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, 'TIMING_DUPLICATE_KEY')
        result[key] = value
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run-id', type=int, required=True)
    parser.add_argument('--attempt', type=int, required=True)
    parser.add_argument('--head-sha', required=True)
    args = parser.parse_args()
    try:
        raw = sys.stdin.buffer.read(MAX_BYTES + 1)
        require(len(raw) <= MAX_BYTES, 'TIMING_INPUT_LIMIT')
        result = summarize(json.loads(raw.decode('utf-8'), object_pairs_hook=unique),
                           args.run_id, args.attempt, args.head_sha)
        code = 0
    except TimingError as exc:
        result, code = dict(status='BLOCKED', reason=str(exc)), 2
    except (ValueError, UnicodeError, RecursionError, OSError):
        result, code = dict(status='BLOCKED', reason='TIMING_INPUT_INVALID'), 2
    print(json.dumps(result, sort_keys=True))
    return code


if __name__ == '__main__':
    sys.exit(main())
