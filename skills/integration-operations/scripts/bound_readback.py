#!/usr/bin/env python3
"""Bind supplied provider observations to separate scope, intent and state.
Offline recorded reconciliation only. No provider calls or mutation authority.
"""
from __future__ import annotations
import argparse
import json
import re
import sys
from readback import (Refusal, require, fields, digest, stamp, fingerprint,
                      reconcile, PROFILES, load as load_regular)
from provider_readback import deployment, uid, webhook, route, update_types, connections

ACCOUNT = re.compile(r'[0-9a-f]{32}\Z')
WORKER = re.compile(r'[a-z0-9][a-z0-9_-]{0,62}\Z')


def bot_id(value):
    require(type(value) is int and 0 < value < 2**52, 'BOT_ID')
    return value


def scope(profile, value):
    if profile == 'cloudflare-deployment':
        fields(value, ('account_id', 'worker'))
        require(isinstance(value['account_id'], str) and ACCOUNT.fullmatch(value['account_id']), 'ACCOUNT_ID')
        require(isinstance(value['worker'], str) and WORKER.fullmatch(value['worker']), 'WORKER_ID')
    elif profile == 'telegram-webhook':
        fields(value, ('bot_id',))
        bot_id(value['bot_id'])
    else:
        raise Refusal('UNSUPPORTED_PROVIDER')
    return fingerprint({'profile': profile, 'target': value})


def tg_state(value, *, provider=False):
    if not provider:
        require(isinstance(value, dict), 'WEBHOOK_STATE')
        if value.get('url') == '':
            fields(value, ('url',))
            return {'url': ''}, False
        fields(value, ('url', 'allowed_updates', 'max_connections'))
        return {'url': route(value['url']), 'allowed_updates': update_types(value['allowed_updates']),
                'max_connections': connections(value['max_connections'])}, False
    require(isinstance(value, dict), 'WEBHOOK_STATE')
    if value.get('url') == '':
        require(value.get('has_custom_certificate') is False and type(value.get('pending_update_count')) is int
                and value['pending_update_count'] >= 0, 'INVALID_ABSENT_WEBHOOK')
        for k in ('last_error_date', 'last_synchronization_error_date'):
            if k in value:
                require(type(value[k]) is int and value[k] > 0, 'INVALID_ERROR_DATE')
        return {'url': ''}, any(k in value for k in ('last_error_date', 'last_synchronization_error_date'))
    (url, allowed, count), _, errors = webhook(value)
    return {'url': url, 'allowed_updates': allowed, 'max_connections': count}, bool(errors)


def cf_state(row):
    ident, created, version, source, strategy = deployment(row)
    return {'version': version}, (ident, created, version, source, strategy)


def evaluate(expect, receipt, *, recovery_window=None):
    fields(expect, ('schema_version', 'profile', 'mode', 'source_sha256', 'target',
                    'previous', 'desired', 'valid_from', 'valid_until'))
    require(type(expect['schema_version']) is int and expect['schema_version'] == 2, 'SCHEMA')
    profile = expect['profile']
    target_hash = scope(profile, expect['target'])
    if profile == 'cloudflare-deployment':
        previous, prev_row = cf_state(expect['previous'])
        fields(expect['desired'], ('version',))
        desired = {'version': uid(expect['desired']['version'])}
        require(prev_row[1] <= stamp(expect['valid_from']), 'PREVIOUS_AFTER_START')
    else:
        previous, _ = tg_state(expect['previous'])
        desired, _ = tg_state(expect['desired'])
        require(desired['url'] != '', 'DELETE_WEBHOOK_UNSUPPORTED')
    intent = {'schema_version': 1, 'profile': profile, 'mode': expect['mode'],
              'source_sha256': digest(expect['source_sha256']), 'target_scope_sha256': target_hash,
              'previous_state_sha256': fingerprint(previous), 'desired_state_sha256': fingerprint(desired),
              'valid_from': expect['valid_from'], 'valid_until': expect['valid_until']}
    fields(receipt, ('schema_version', 'expect_sha256', 'outcome', 'attempted_at', 'as_of', 'observations'))
    require(type(receipt['schema_version']) is int and receipt['schema_version'] == 2, 'SCHEMA')
    require(digest(receipt['expect_sha256']) == fingerprint(expect), 'EXPECT_MISMATCH')
    rows = receipt['observations']
    require(isinstance(rows, list) and len(rows) <= len(PROFILES[profile]), 'OBSERVATION_COUNT')
    projected, metadata = [], []
    errors = False
    for row in rows:
        fields(row, ('phase', 'observed_at', 'target', 'source_sha256', 'response'))
        require(scope(profile, row['target']) == target_hash, 'TARGET_MISMATCH')
        when = stamp(row['observed_at'])
        if profile == 'cloudflare-deployment':
            state, identity = cf_state(row['response'])
            require(identity[1] <= when, 'FUTURE_DEPLOYMENT')
            metadata.append(identity)
        else:
            fields(row['response'], ('get_me', 'webhook_info'))
            me = row['response']['get_me']
            require(isinstance(me, dict) and me.get('is_bot') is True and
                    bot_id(me.get('id')) == expect['target']['bot_id'], 'BOT_ID_MISMATCH')
            state, error = tg_state(row['response']['webhook_info'], provider=True)
            errors |= error
        projected.append({'phase': row['phase'], 'observed_at': row['observed_at'],
                          'target_scope_sha256': target_hash, 'source_sha256': row['source_sha256'],
                          'state_sha256': fingerprint(state)})
    normalized = {'schema_version': 1, 'intent_sha256': fingerprint(intent),
                  'outcome': receipt['outcome'], 'attempted_at': receipt['attempted_at'],
                  'as_of': receipt['as_of'], 'observations': projected}
    result = reconcile(intent, normalized, recovery_window=recovery_window)
    status = result['status']
    if profile == 'cloudflare-deployment' and len(metadata) == len(PROFILES[profile]):
        if len(set(metadata)) != 1:
            status = 'CONFLICTING_READBACK'
        elif status == 'TARGET_STATE_RECORDED':
            actual = metadata[0]
            lower = stamp(receipt['attempted_at']) if receipt['attempted_at'] is not None else stamp(expect['valid_from'])
            if actual[0] == prev_row[0] or actual[1] <= prev_row[1] or actual[1] < lower:
                status = 'DEPLOYMENT_ID_OR_TIME_NOT_NEW'
            elif actual[3:] != ('api', 'percentage'):
                status = 'UNEXPECTED_DEPLOYMENT_METADATA'
        elif status == 'PREVIOUS_STATE_RECORDED_REVIEW' and metadata[0] != prev_row:
            status = 'UNEXPECTED_STATE_RECORDED'
    if profile == 'telegram-webhook' and errors and status == 'TARGET_STATE_RECORDED':
        status = 'ERROR_HISTORY_REVIEW'
    result.update(status=status, next_action='INDEPENDENT_REVIEW' if status == 'TARGET_STATE_RECORDED' else 'READ_ONLY_RECONCILIATION',
                  expect_sha256=fingerprint(expect), supplied_receipt_sha256=fingerprint(receipt),
                  provider_binding='PROJECTED_FROM_SUPPLIED_ROWS', provider_identity_authority='NOT_VERIFIED',
                  write_attribution='NOT_VERIFIED', actual_network='NOT_RUN', secret_verified=False)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--expect', required=True)
    parser.add_argument('--receipt', required=True)
    args = parser.parse_args()
    try:
        result = evaluate(load_regular(args.expect), load_regular(args.receipt))
    except (OSError, ValueError, TypeError, KeyError, RecursionError, OverflowError) as exc:
        print(str(exc) if isinstance(exc, Refusal) else 'INPUT_INVALID', file=sys.stderr)
        return 2
    print(json.dumps(result, sort_keys=True))
    return 0 if result['status'] == 'TARGET_STATE_RECORDED' else 3

if __name__ == '__main__':
    sys.exit(main())
