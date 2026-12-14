#!/usr/bin/env python3
"""Narrow Cloudflare deployment observation. No writes, retries or raw output."""
from __future__ import annotations
import argparse
import json
import os
import re
import sys
from urllib.request import Request
from urllib.error import HTTPError
from bound_readback import evaluate, load_regular, scope
from provider_readback import deployment, uid
from readback import Refusal, require, fingerprint, unique, invalid_number
from telegram_readonly import trusted_opener, now, LIMIT, TIMEOUT

PROFILE = 'cloudflare-deployment'
BEARER = re.compile(r'[A-Za-z0-9._~+/-]{20,256}={0,2}\Z')


def endpoint(target, identifier=None):
    scope(PROFILE, target)
    base = ('https://api.cloudflare.com/client/v4/accounts/' + target['account_id']
            + '/workers/scripts/' + target['worker'] + '/deployments')
    return base + ('?page=1&per_page=1' if identifier is None else '/' + uid(identifier))


def call(opener, token, target, identifier=None):
    require(isinstance(token, str) and BEARER.fullmatch(token), 'CF_TOKEN_FORMAT')
    url = endpoint(target, identifier)
    request = Request(url, method='GET', headers={'Authorization': 'Bearer ' + token,
                       'Accept': 'application/json', 'Accept-Encoding': 'identity'})
    try:
        with opener.open(request, timeout=TIMEOUT) as response:
            require(response.status == 200 and response.geturl() == url, 'HTTP_REFUSED')
            require(response.headers.get_content_type() == 'application/json', 'CONTENT_TYPE')
            require(response.headers.get('Content-Encoding', 'identity').lower() == 'identity', 'CONTENT_ENCODING')
            lengths = response.headers.get_all('Content-Length', [])
            require(len(lengths) <= 1, 'CONTENT_LENGTH')
            size = None
            if lengths:
                require(re.fullmatch(r'[0-9]{1,6}', lengths[0]) is not None, 'CONTENT_LENGTH')
                size = int(lengths[0]); require(0 < size <= LIMIT, 'RESPONSE_SIZE')
            raw = response.read(LIMIT + 1)
            require(0 < len(raw) <= LIMIT and (size is None or size == len(raw)), 'RESPONSE_SIZE')
        data = json.loads(raw.decode('utf-8'), object_pairs_hook=unique, parse_constant=invalid_number)
        require(isinstance(data, dict) and data.get('success') is True and data.get('errors') == []
                and isinstance(data.get('result'), dict), 'CF_API_REFUSED')
        result = data['result']
        if identifier is None:
            rows = result.get('deployments')
            require(isinstance(rows, list) and len(rows) == 1, 'CF_LATEST_REQUIRED')
            info = data.get('result_info')
            if info is not None:
                require(isinstance(info, dict), 'CF_PAGE_METADATA')
                for key in ('page', 'per_page'):
                    if key in info:
                        require(type(info[key]) is int and info[key] == 1, 'CF_PAGE_METADATA')
            result = rows[0]
        ident, created, version, source, strategy = deployment(result)
        require(identifier is None or ident == identifier, 'CF_DETAIL_ID_MISMATCH')
        # Never retain author email, annotations, API error strings or other raw fields.
        return {'id': ident, 'created_on': result['created_on'], 'source': source, 'strategy': strategy,
                'versions': [{'version_id': version, 'percentage': 100}]}
    except HTTPError as exc:
        try:
            exc.close()
        finally:
            raise Refusal('CF_HTTP_REFUSED') from None
    except Exception:
        raise Refusal('CF_READ_REFUSED') from None


def observe(expect, token, *, opener=None, clock=now):
    require(isinstance(expect, dict) and expect.get('profile') == PROFILE, 'CF_PROFILE_REQUIRED')
    receipt = {'schema_version': 2, 'expect_sha256': fingerprint(expect), 'outcome': 'not-attempted',
               'attempted_at': None, 'as_of': clock(), 'observations': []}
    evaluate(expect, receipt)
    require(isinstance(token, str) and BEARER.fullmatch(token), 'CF_TOKEN_FORMAT')
    if opener is None:
        opener = trusted_opener()
    target = expect['target']; first_id = None
    for phase in ('list-before', 'detail', 'list-after'):
        receipt['as_of'] = clock()
        evaluate(expect, receipt)
        row = call(opener, token, target, first_id if phase == 'detail' else None)
        if phase == 'list-before':
            first_id = row['id']
        at = clock(); receipt['as_of'] = at
        receipt['observations'].append({'phase': phase, 'observed_at': at, 'target': target,
                                        'source_sha256': expect['source_sha256'], 'response': row})
        result = evaluate(expect, receipt)
    result.update(transport='READ_ONLY_CLIENT_COMPLETED', api_calls=3,
                  actual_network='NOT_INDEPENDENTLY_VERIFIED',
                  provider_identity_authority='REQUEST_PATH_MATCH_NOT_ATTESTED',
                  token_permissions='NOT_VERIFIED', global_convergence='NOT_VERIFIED',
                  storage_rollback='NOT_VERIFIED')
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--expect', required=True)
    p.add_argument('--live', action='store_true')
    a = p.parse_args()
    try:
        require(a.live, 'EXPLICIT_LIVE_REQUIRED')
        result = observe(load_regular(a.expect), os.environ.get('TESSERA_CLOUDFLARE_API_TOKEN'))
    except Exception:
        print('CLOUDFLARE_OBSERVATION_REFUSED', file=sys.stderr)
        return 2
    print(json.dumps(result, sort_keys=True))
    return 0 if result['status'] == 'TARGET_STATE_RECORDED' else 3

if __name__ == '__main__':
    sys.exit(main())
