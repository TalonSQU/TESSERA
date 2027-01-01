"""Evaluate supplied paired pilot observations against declared thresholds."""
import json
from fractions import Fraction
import re
from statistics import median
import sys

def evaluate(document):
    def require(ok):
        if not ok:
            raise ValueError('PILOT_INPUT_INVALID')
    def fields(value, names):
        require(type(value) is dict and set(value) == set(names.split()))
    def number(value, lower, upper):
        require(type(value) is int and lower <= value <= upper)
        return value
    def identifier(value):
        require(type(value) is str and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]{0,63}', value))
    def ratio(value, rate=False):
        require(type(value) is list and len(value) == 2)
        a = number(value[0], 0 if rate else 1, 10**9)
        b = number(value[1], 1, 10**9)
        require(not rate or a <= b)
        return Fraction(a, b)
    def pair(value):
        return [value.numerator, value.denominator]

    fields(document, 'schema_version plan observations')
    number(document['schema_version'], 1, 1)
    plan = document['plan']
    fields(plan, 'workload environment baseline_revision candidate_revision minimum_pairs minimum_successful_pairs max_error_rate max_median_time_ratio')
    scope = ('workload', 'environment', 'baseline_revision', 'candidate_revision')
    for key in scope:
        identifier(plan[key])
    minimum = number(plan['minimum_pairs'], 1, 1000)
    minimum_success = number(plan['minimum_successful_pairs'], 1, 1000)
    max_error = ratio(plan['max_error_rate'], rate=True)
    max_time = ratio(plan['max_median_time_ratio'])
    rows = document['observations']
    require(type(rows) is list and len(rows) <= 1000)
    seen, ratios, errors, baseline_errors, mismatched = set(), [], 0, 0, False
    for row in rows:
        fields(row, 'case_id workload environment baseline_revision candidate_revision baseline candidate')
        identifier(row['case_id'])
        require(row['case_id'] not in seen)
        seen.add(row['case_id'])
        for key in scope:
            identifier(row[key])
            mismatched |= row[key] != plan[key]
        for arm in ('baseline', 'candidate'):
            fields(row[arm], 'milliseconds success')
            number(row[arm]['milliseconds'], 1, 10**12)
            require(type(row[arm]['success']) is bool)
        if row['baseline']['success'] and row['candidate']['success']:
            ratios.append(Fraction(row['candidate']['milliseconds'], row['baseline']['milliseconds']))
        errors += not row['candidate']['success']
        baseline_errors += not row['baseline']['success']
    result = dict(decision='INCONCLUSIVE', pairs=len(rows), successful_pairs=len(ratios), candidate_error_rate=None,
                  baseline_error_rate=None, median_time_ratio=None, adoption_authorized=False,
                  source_authenticity='NOT_VERIFIED', statistical_confidence='NOT_VERIFIED')
    if mismatched or len(rows) < minimum or len(ratios) < minimum_success:
        result['reason'] = ('SCOPE_MISMATCH' if mismatched else 'INSUFFICIENT_PAIRS' if len(rows) < minimum
                            else 'INSUFFICIENT_SUCCESSFUL_PAIRS')
        return result
    candidate_rate, baseline_rate, time_ratio = Fraction(errors, len(rows)), Fraction(baseline_errors, len(rows)), median(ratios)
    result.update(candidate_error_rate=pair(candidate_rate), baseline_error_rate=pair(baseline_rate),
                  median_time_ratio=pair(time_ratio))
    result['decision'] = 'GO' if candidate_rate <= max_error and time_ratio <= max_time else 'NO_GO'
    return result


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('DUPLICATE_KEY')
        result[key] = value
    return result


def main():
    try:
        raw = sys.stdin.buffer.read(2 * 1024 * 1024 + 1)
        if len(raw) > 2 * 1024 * 1024:
            raise ValueError('INPUT_LIMIT')
        result = evaluate(json.loads(raw.decode('utf-8'), object_pairs_hook=unique))
        code = 0 if result['decision'] == 'GO' else 1
    except (ValueError, UnicodeError, RecursionError, OSError):
        result, code = dict(decision='BLOCKED', adoption_authorized=False), 2
    print(json.dumps(result, sort_keys=True))
    return code


if __name__ == '__main__':
    sys.exit(main())
