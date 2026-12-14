#!/usr/bin/env python3
"""Read-only recovery classification; never retry or authorize a mutation.

The original recorded intent and receipt are independently pinned. New
observations use a separate bounded read window, not extended write consent.
All inputs remain supplied evidence, not authenticated provider events.
"""
from __future__ import annotations

import argparse
import json
import sys

from bound_readback import evaluate
from readback import Refusal, digest, fields, fingerprint, load, require, stamp


def review(expect, origin, observed, window, *, expected_origin_sha256):
    anchor = digest(expected_origin_sha256)
    require(fingerprint(origin) == anchor, 'RECOVERY_ORIGIN_MISMATCH')
    # Validate the original receipt under the original intent interval.
    initial = evaluate(expect, origin)
    fields(window, ('valid_from', 'valid_until'))
    require(stamp(window['valid_from']) > stamp(origin['as_of']), 'RECOVERY_NOT_LATER')
    # Do not let a later readback rewrite the historical attempt or ACK.
    require(isinstance(observed, dict) and all(observed.get(k) == origin[k]
            for k in ('schema_version', 'expect_sha256', 'outcome', 'attempted_at')),
            'RECOVERY_ORIGIN_CHANGED')
    current = evaluate(expect, observed, recovery_window=window)
    outcome = initial['outcome_recorded']
    dispatch = {'not-attempted': 'NO_DISPATCH_RECORDED',
                'acknowledged': 'ACKNOWLEDGED_RECORDED',
                'ambiguous': 'WRITE_MAY_HAVE_OCCURRED',
                'rejected': 'WRITE_MAY_HAVE_OCCURRED'}[outcome]
    target = current['status'] == 'TARGET_STATE_RECORDED'
    return {
        'schema_version': 1,
        'status': 'TARGET_STATE_RECORDED_REVIEW' if target else 'RECOVERY_REQUIRED',
        'origin_sha256': anchor,
        'expect_sha256': current['expect_sha256'],
        'observation_sha256': current['supplied_receipt_sha256'],
        'recovery_window_sha256': fingerprint(window),
        'original_readback': initial['status'],
        'original_outcome_recorded': outcome,
        'dispatch_state': dispatch,
        'dispatch_proof': 'NOT_VERIFIED',
        'acknowledgement_authority': 'NOT_VERIFIED',
        'readback_state': current['status'],
        'readback_authority': 'NOT_VERIFIED',
        'write_attribution': 'NOT_VERIFIED',
        'owner_acceptance': 'NOT_VERIFIED',
        'source_authenticity': 'NOT_VERIFIED',
        'freshness_authority': 'NOT_VERIFIED',
        'durable_claim': 'NOT_VERIFIED',
        'next_action': 'INDEPENDENT_OWNER_REVIEW' if target else 'READ_ONLY_RECONCILIATION',
        'write_authorized': False,
        'retry_authorized': False,
        'rollback_authorized': False,
        'original_write_window_extended': False,
        'production_verified': False,
    }


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    for key in ('expect', 'origin', 'observed', 'window', 'origin-sha256'):
        p.add_argument('--' + key, required=True)
    args = p.parse_args(argv)
    try:
        result = review(load(args.expect), load(args.origin), load(args.observed),
                        load(args.window), expected_origin_sha256=args.origin_sha256)
    except (OSError, ValueError, TypeError, KeyError, RecursionError, OverflowError) as exc:
        print(str(exc) if isinstance(exc, Refusal) else 'RECOVERY_INPUT_INVALID', file=sys.stderr)
        return 2
    print(json.dumps(result, sort_keys=True))
    # A recorded target is still a review, not a successful write/acceptance.
    return 3


if __name__ == '__main__':
    sys.exit(main())
