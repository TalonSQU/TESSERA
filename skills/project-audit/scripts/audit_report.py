#!/usr/bin/env python3
"""Render a supplied audit record without reading or changing the target project."""
import argparse
from graphlib import CycleError, TopologicalSorter
import html
import json
import re
import sys

from coverage_ledger import reconcile
from evidence_core import (EvidenceError, MAX_BYTES, bounded_text, evaluate, fields,
                           ident, require, unique_pairs)
from requirement_trace import reconcile_requirements, trace


def build_report(data):
    keys = ('schema_version', 'register', 'links', 'coverage', 'findings', 'tasks')
    fields(data, keys + ('expected_requirements',) if isinstance(data, dict) and 'expected_requirements' in data else keys)
    require(type(data['schema_version']) is int and data['schema_version'] == 1, 'REPORT_SCHEMA')
    evidence = evaluate(data['register'])
    links = trace(data['register'], data['links'])
    coverage = reconcile(data['coverage']) if data['coverage'] is not None else None
    if coverage is not None:
        require(data['register']['snapshot']['fingerprint'] == coverage['inventory_sha256'],
                'REPORT_SNAPSHOT_MISMATCH')
    criteria = {row['id']: row for row in evidence['criteria']}
    findings, tasks = {}, {}
    for key in ('findings', 'tasks'):
        require(type(data[key]) is list and len(data[key]) <= 2000, 'REPORT_LIMIT')
    for row in data['findings']:
        fields(row, ('id', 'priority', 'status', 'criterion', 'description', 'acceptance'))
        name, criterion = ident(row['id']), ident(row['criterion'])
        require(name not in findings and criterion in criteria, 'FINDING_REFERENCE')
        require(row['priority'] in ('P0', 'P1', 'P2') and
                row['status'] in ('CONFIRMED', 'HYPOTHESIS', 'REFUTED'), 'FINDING_STATE')
        if row['status'] == 'CONFIRMED':
            require(criteria[criterion]['state'] == 'FAIL_RECORDED', 'FINDING_EVIDENCE')
        bounded_text(row['description'])
        bounded_text(row['acceptance'])
        findings[name] = dict(row)
    graph = {}
    for row in data['tasks']:
        fields(row, ('id', 'finding', 'depends_on', 'acceptance'))
        name, finding = ident(row['id']), ident(row['finding'])
        require(name not in tasks and finding in findings, 'TASK_REFERENCE')
        deps = row['depends_on']
        require(type(deps) is list and len(deps) <= 100, 'TASK_DEPENDENCIES')
        deps = [ident(dep) for dep in deps]
        require(len(set(deps)) == len(deps), 'TASK_DEPENDENCIES')
        bounded_text(row['acceptance'])
        tasks[name] = dict(row)
        graph[name] = sorted(deps)
    require(all(dep in tasks for deps in graph.values() for dep in deps), 'TASK_REFERENCE')
    try:
        order = list(TopologicalSorter(dict(sorted(graph.items()))).static_order())
    except CycleError:
        raise EvidenceError('TASK_CYCLE') from None
    report = {'schema_version': 1, 'status': 'REPORT_PREPARED', 'snapshot_id': evidence['snapshot_id'],
            'register_sha256': evidence['register_sha256'], 'criteria': evidence['criteria'],
            'criterion_counts': evidence['counts'], 'requirements': links['requirements'],
            'links_sha256': links['links_sha256'], 'coverage': coverage,
            'findings': [findings[k] for k in sorted(findings)], 'tasks': [tasks[k] for k in order],
            'audit_complete': False, 'source_authenticity': 'NOT_VERIFIED',
            'content_integrity': 'NOT_VERIFIED', 'execution': 'NOT_RUN'}
    if 'expected_requirements' in data:
        report['requirement_coverage'] = reconcile_requirements(data['register'], data['links'], data['expected_requirements'])
    return report


def escape(value):
    value = html.escape(str(value), quote=True)
    return re.sub(r'([\\`*_{}\[\]()#+.!|>~-])', r'\\\1', value)


def markdown(report):
    lines = ['# Audit report', '', 'Snapshot ' + escape(report['snapshot_id']), '',
             '## Coverage', '']
    coverage = report['coverage']
    if coverage is None:
        lines.append('NOT_VERIFIED. Denominator unknown.')
    else:
        denominator = coverage['scoped_denominator']
        lines.append('Declared reviewed files ' + str(coverage['declared_reviewed_files']) +
                     ' / ' + (str(denominator) if denominator is not None else 'UNKNOWN'))
    lines += ['', '## Criteria', '']
    for row in report['criteria']:
        refs = ', '.join(key + '=' + ','.join(row[key]) for key in
                         ('pass', 'fail', 'stale', 'unbound', 'scope_mismatch', 'indirect', 'not_run')
                         if row[key])
        lines.append('- ' + escape(row['id']) + ' ' + escape(row['scope']) + ' ' +
                     escape(row['state']) + ' ' + escape(refs))
    lines += ['', '## Requirements', '']
    lines.extend('- ' + escape(row['requirement']) + ' ' + escape(row['links']) + ' ' +
                 escape(', '.join(row['criteria']))
                 for row in report['requirements'])
    requirement_coverage = report.get('requirement_coverage')
    if requirement_coverage is not None:
        lines += ['', 'Declared requirement links ' + str(requirement_coverage['declared_count']) +
                  ' / ' + str(requirement_coverage['expected_count'])]
        for key in ('missing', 'incomplete', 'unexpected'):
            lines.append('- ' + key + ' ' + escape(', '.join(requirement_coverage[key])))
    else:
        lines += ['', 'Requirement inventory NOT_VERIFIED. Denominator unknown.']
    lines += ['', '## Findings', '']
    lines.extend('- ' + ' '.join(escape(row[k]) for k in ('id', 'priority', 'status', 'criterion',
                                                         'description', 'acceptance'))
                 for row in report['findings'])
    lines += ['', '## Tasks', '']
    lines.extend('- ' + escape(row['id']) + ' ' + escape(row['finding']) + ' ' +
                 escape(row['acceptance']) + ' dependencies ' + escape(', '.join(row['depends_on']))
                 for row in report['tasks'])
    lines += ['', 'Audit completion, source authenticity and execution remain NOT_VERIFIED.']
    return '\n'.join(lines) + '\n'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--format', choices=('json', 'markdown'), default='json')
    args = parser.parse_args()
    try:
        raw = sys.stdin.buffer.read(MAX_BYTES + 1)
        require(len(raw) <= MAX_BYTES, 'REPORT_LIMIT')
        result = build_report(json.loads(raw.decode('utf-8'), object_pairs_hook=unique_pairs))
        print(markdown(result) if args.format == 'markdown' else json.dumps(result, sort_keys=True))
        return 0
    except EvidenceError as exc:
        print(json.dumps({'status': 'BLOCKED', 'reason': str(exc)}))
    except (ValueError, TypeError, UnicodeError, RecursionError, OSError):
        print(json.dumps({'status': 'BLOCKED', 'reason': 'REPORT_INPUT_INVALID'}))
    return 2


if __name__ == '__main__':
    sys.exit(main())
