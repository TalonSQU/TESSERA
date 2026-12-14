#!/usr/bin/env python3
"""Explicit read-only Telegram observation, no mutation or raw response output."""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import json
import os
import re
import ssl
import sys
from urllib.request import (Request, build_opener, HTTPSHandler,
                            HTTPRedirectHandler)
from urllib.error import HTTPError
from bound_readback import evaluate, load_regular, bot_id, tg_state
from readback import Refusal, require, fingerprint, unique, invalid_number

METHODS = frozenset(('getMe', 'getWebhookInfo'))
LIMIT = 65536
TIMEOUT = 10
TOKEN = re.compile(r'[1-9][0-9]{0,15}:[A-Za-z0-9_-]{20,100}\Z')

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        try:
            fp.close()
        finally:
            raise Refusal('REDIRECT_REFUSED') from None


def now():
    return datetime.now(timezone.utc).isoformat(timespec='seconds').replace('+00:00', 'Z')


def token_for(token, expected_id):
    require(isinstance(token, str) and TOKEN.fullmatch(token), 'TOKEN_FORMAT')
    require(int(token.split(':', 1)[0]) == bot_id(expected_id), 'TOKEN_TARGET_MISMATCH')
    return token


def trusted_opener():
    # Honor the configured urllib proxy and trust store. No alternate routes.
    # A trusted process/network configuration is a prerequisite, not proven here.
    require(not os.environ.get('SSLKEYLOGFILE'), 'TLS_KEY_LOGGING_REFUSED')
    return build_opener(HTTPSHandler(context=ssl.create_default_context()), NoRedirect())


def call(opener, token, method):
    require(method in METHODS, 'READ_ONLY_METHOD_REQUIRED')
    require(isinstance(token, str) and TOKEN.fullmatch(token), 'TOKEN_FORMAT')
    request = Request('https://api.telegram.org/bot' + token + '/' + method,
                      data=b'{}', headers={'Content-Type': 'application/json',
                                           'Accept': 'application/json',
                                           'Accept-Encoding': 'identity'}, method='POST')
    try:
        with opener.open(request, timeout=TIMEOUT) as response:
            require(response.status == 200 and response.geturl() == request.full_url, 'HTTP_REFUSED')
            require(response.headers.get_content_type() == 'application/json', 'CONTENT_TYPE')
            require(response.headers.get('Content-Encoding', 'identity').lower() == 'identity', 'CONTENT_ENCODING')
            lengths = response.headers.get_all('Content-Length', [])
            require(len(lengths) <= 1, 'CONTENT_LENGTH')
            length = None
            if lengths:
                require(re.fullmatch(r'[0-9]{1,6}', lengths[0]) is not None, 'CONTENT_LENGTH')
                length = int(lengths[0]); require(0 < length <= LIMIT, 'RESPONSE_SIZE')
            raw = response.read(LIMIT + 1)
            require(0 < len(raw) <= LIMIT and (length is None or length == len(raw)), 'RESPONSE_SIZE')
        data = json.loads(raw.decode('utf-8'), object_pairs_hook=unique, parse_constant=invalid_number)
        require(isinstance(data, dict) and data.get('ok') is True and isinstance(data.get('result'), dict), 'API_REFUSED')
        return data['result']
    except HTTPError as exc:
        try:
            exc.close()
        finally:
            raise Refusal('TELEGRAM_HTTP_REFUSED') from None
    except Exception:
        # Never forward exception strings, response bodies, URLs or header values.
        raise Refusal('TELEGRAM_READ_REFUSED') from None


def minimal_response(me, info, expected_id):
    require(me.get('is_bot') is True and bot_id(me.get('id')) == expected_id, 'BOT_ID_MISMATCH')
    keys = ('url', 'has_custom_certificate', 'pending_update_count', 'allowed_updates',
            'max_connections', 'last_error_date', 'last_synchronization_error_date')
    require('last_error_message' not in info or
            (isinstance(info['last_error_message'], str) and 'last_error_date' in info),
            'ERROR_METADATA_INCOMPLETE')
    reduced = {key: info[key] for key in keys if key in info}
    tg_state(reduced, provider=True)
    return {'get_me': {'id': expected_id, 'is_bot': True}, 'webhook_info': reduced}


def observe(expect, token, *, opener=None, clock=now):
    require(isinstance(expect, dict) and expect.get('profile') == 'telegram-webhook', 'TELEGRAM_PROFILE_REQUIRED')
    at = clock()
    receipt = {'schema_version': 2, 'expect_sha256': fingerprint(expect), 'outcome': 'not-attempted',
               'attempted_at': None, 'as_of': at, 'observations': []}
    # Validate complete intent/window before constructing any request.
    evaluate(expect, receipt)
    expected_id = expect['target']['bot_id']
    token_for(token, expected_id)
    if opener is None:
        opener = trusted_opener()
    for phase in ('before', 'after'):
        # Stop on stale window or wrong identity, before requesting webhook data.
        receipt['as_of'] = clock()
        evaluate(expect, receipt)
        me = call(opener, token, 'getMe')
        require(me.get('is_bot') is True and bot_id(me.get('id')) == expected_id, 'BOT_ID_MISMATCH')
        receipt['as_of'] = clock()
        evaluate(expect, receipt)
        info = call(opener, token, 'getWebhookInfo')
        at = clock()
        receipt['as_of'] = at
        receipt['observations'].append({'phase': phase, 'observed_at': at,
            'target': expect['target'], 'source_sha256': expect['source_sha256'],
            'response': minimal_response(me, info, expected_id)})
        result = evaluate(expect, receipt)
    # Return only R2 derived report. No raw provider data (including URL) emitted.
    counts = [row['response']['webhook_info']['pending_update_count']
              for row in receipt['observations']]
    result.update(transport='READ_ONLY_CLIENT_COMPLETED', api_calls=4,
                  pending_before=counts[0], pending_after=counts[1],
                  actual_network='NOT_INDEPENDENTLY_VERIFIED',
                  provider_identity_authority='OBSERVED_RESPONSE_MATCH_NOT_ATTESTED',
                  source_authenticity='NOT_VERIFIED', real_delivery='NOT_VERIFIED')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--expect', required=True)
    parser.add_argument('--live', action='store_true', help='Explicitly authorize four read-only calls')
    args = parser.parse_args()
    try:
        require(args.live, 'EXPLICIT_LIVE_REQUIRED')
        result = observe(load_regular(args.expect), os.environ.get('TESSERA_TELEGRAM_BOT_TOKEN'))
    except Exception:
        # Even unexpected library errors must not print credentials or URLs.
        print('TELEGRAM_OBSERVATION_REFUSED', file=sys.stderr)
        return 2
    print(json.dumps(result, sort_keys=True))
    return 0 if result['status'] == 'TARGET_STATE_RECORDED' else 3

if __name__ == '__main__':
    sys.exit(main())
