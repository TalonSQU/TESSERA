"""Optional unit-test helper for explicit single-field negative controls.

Trusted in-process test callbacks only; no command execution, I/O or test discovery.
A matching result describes the supplied test oracle, not production readiness.
"""
from __future__ import annotations

import copy
import hashlib
import json
import re

MAX_CASES = 128
MAX_BYTES = 65536
CODE = re.compile(r'[A-Z][A-Z0-9_]{0,95}\Z')
ID = re.compile(r'[a-zA-Z0-9][a-zA-Z0-9_.-]{0,95}\Z')


class FixtureError(ValueError):
    pass


def require(ok, code):
    if not ok:
        raise FixtureError(code)


def canonical(value):
    # Strict JSON tree: no aliases/cycles, custom classes or ambiguous numeric types.
    seen = set()
    count = 0
    def visit(v, depth):
        nonlocal count
        count += 1
        require(count <= 8192 and depth <= 24, 'FIXTURE_LIMIT')
        if type(v) in (dict, list):
            require(id(v) not in seen, 'FIXTURE_ALIAS')
            seen.add(id(v))
            if type(v) is dict:
                for key, child in v.items():
                    require(type(key) is str and 0 < len(key) <= 256, 'FIXTURE_KEY')
                    visit(child, depth + 1)
            else:
                for child in v:
                    visit(child, depth + 1)
        else:
            require(v is None or type(v) in (str, bool, int), 'FIXTURE_VALUE')
            require(type(v) is not str or len(v) <= 8192, 'FIXTURE_LIMIT')
            require(type(v) is not int or abs(v) < 10**20, 'FIXTURE_LIMIT')
    visit(value, 0)
    raw = json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(',', ':'), allow_nan=False).encode('ascii')
    require(len(raw) <= MAX_BYTES, 'FIXTURE_LIMIT')
    return raw


def fingerprint(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def result(value):
    require(type(value) is tuple and len(value) == 2 and type(value[0]) is str and
            value[0] in ('ACCEPTED', 'REFUSED') and type(value[1]) is str and
            CODE.fullmatch(value[1]), 'FIXTURE_ORACLE_FORMAT')
    return value


def parent_at(root, path):
    require(type(path) is list and 0 < len(path) <= 24, 'FIXTURE_PATH')
    obj = root
    for part in path[:-1]:
        if type(obj) is dict:
            require(type(part) is str and part in obj, 'FIXTURE_PATH')
        elif type(obj) is list:
            require(type(part) is int and 0 <= part < len(obj), 'FIXTURE_PATH')
        else:
            raise FixtureError('FIXTURE_PATH')
        obj = obj[part]
    key = path[-1]
    require((type(obj) is dict and type(key) is str and key in obj) or
            (type(obj) is list and type(key) is int and 0 <= key < len(obj)), 'FIXTURE_PATH')
    return obj, key


def verify_cases(baseline, cases, observe, *, expected_baseline, expected_sha256):
    """Validate positive control before/after each independent replacement.

    observe receives a fresh JSON tree and returns (ACCEPTED|REFUSED, exact code).
    Expected values/reasons and baseline pin are independently authored test data.
    No broad exception-to-refusal conversion. Exceptions propagate and fail tests.
    The helper refuses in-place callback mutation and checks source immutability.
    """
    raw = canonical(baseline)
    anchor = hashlib.sha256(raw).hexdigest()
    require(type(expected_sha256) is str and anchor == expected_sha256, 'FIXTURE_PIN_MISMATCH')
    expected_baseline = result(expected_baseline)
    require(expected_baseline[0] == 'ACCEPTED', 'FIXTURE_BASELINE_EXPECTATION')
    require(callable(observe) and type(cases) is list and 0 < len(cases) <= MAX_CASES, 'FIXTURE_CASES')
    canonical(cases)
    prepared = []
    seen_ids, seen_mutations = set(), set()
    for case in cases:
        require(type(case) is dict and set(case) == {'id', 'path', 'replacement', 'reason'}, 'FIXTURE_CASE_SCHEMA')
        name, path, replacement, reason = (case[k] for k in ('id', 'path', 'replacement', 'reason'))
        require(type(name) is str and ID.fullmatch(name) and name not in seen_ids, 'FIXTURE_CASE_ID')
        require(type(reason) is str and CODE.fullmatch(reason), 'FIXTURE_REASON')
        candidate = json.loads(raw)
        obj, key = parent_at(candidate, path)
        require(canonical(obj[key]) != canonical(replacement), 'FIXTURE_NO_CHANGE')
        mutation_key = canonical([path, replacement])
        require(mutation_key not in seen_mutations, 'FIXTURE_DUPLICATE_MUTATION')
        seen_ids.add(name); seen_mutations.add(mutation_key)
        obj[key] = copy.deepcopy(replacement)
        prepared.append((name, reason, canonical(candidate)))

    def call(data):
        instance = json.loads(data)
        out = result(observe(instance))
        require(canonical(instance) == data, 'FIXTURE_OBSERVER_MUTATED')
        require(canonical(baseline) == raw, 'FIXTURE_BASELINE_CHANGED')
        return out

    require(call(raw) == expected_baseline, 'FIXTURE_BASELINE_REFUSED')
    rows = []
    for name, reason, candidate in prepared:
        got = call(candidate)
        require(got == ('REFUSED', reason), 'FIXTURE_NEGATIVE_MISMATCH')
        require(call(raw) == expected_baseline, 'FIXTURE_RESTORE_REFUSED')
        rows.append({'id': name, 'expected_reason': reason, 'observed_reason': got[1],
                     'input_sha256': hashlib.sha256(candidate).hexdigest()})
    return {'status': 'CONTROLS_MATCH', 'baseline_sha256': anchor, 'negative_cases': len(rows),
            'positive_controls': len(rows)+1, 'oracle_calls': 2*len(rows)+1,
            'reason_counts': {reason: sum(row['expected_reason'] == reason for row in rows)
                              for reason in sorted({row['expected_reason'] for row in rows})},
            'cases': rows, 'semantic_coverage': 'NOT_VERIFIED', 'production_readiness': 'NOT_VERIFIED',
            'write_authorized': False}
