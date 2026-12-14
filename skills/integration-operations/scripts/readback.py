#!/usr/bin/env python3
"""Offline reconciliation of separately supplied integration intent and readbacks.
Never calls a provider, retries a write, or authorizes deployment.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
import stat
import re
import sys
from datetime import datetime
from pathlib import Path

MAX_BYTES = 65536
HEX = re.compile(r'[0-9a-f]{64}\Z')
UTC = re.compile(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z\Z')
PROFILES = {'cloudflare-deployment': ('list-before', 'detail', 'list-after'),
            'telegram-webhook': ('before', 'after'),
            'local-service': ('before', 'after')}
OUTCOMES = {'not-attempted', 'acknowledged', 'ambiguous', 'rejected'}
MODES = {'LOCAL', 'GITHUB', 'HYBRID'}

class Refusal(ValueError):
    pass

def require(ok, code):
    if not ok:
        raise Refusal(code)

def fields(data, keys):
    require(isinstance(data, dict) and set(data) == set(keys), 'INVALID_FIELDS')

def digest(value):
    require(isinstance(value, str) and HEX.fullmatch(value), 'INVALID_DIGEST')
    return value

def stamp(value):
    require(isinstance(value, str) and UTC.fullmatch(value), 'INVALID_TIME')
    try:
        return datetime.fromisoformat(value.replace('Z', '+00:00'))
    except ValueError:
        raise Refusal('INVALID_TIME') from None

def unique(rows):
    result = {}
    for key, value in rows:
        require(key not in result, 'DUPLICATE_KEY')
        result[key] = value
    return result

def invalid_number(_):
    raise Refusal('INVALID_NUMBER')

def load(path):
    """Ordinary final file, bounded read; trusted parents, no concurrent writers."""
    path = Path(path)
    before = path.lstat()
    def ordinary(s):
        return (stat.S_ISREG(s.st_mode) and s.st_nlink == 1 and not
                getattr(s, 'st_file_attributes', 0) & getattr(stat, 'FILE_ATTRIBUTE_REPARSE_POINT', 0))
    require(ordinary(before) and 0 < before.st_size <= MAX_BYTES, 'INPUT_FILE')
    fd = os.open(path, os.O_RDONLY | getattr(os, 'O_BINARY', 0) |
                 getattr(os, 'O_NOFOLLOW', 0) | getattr(os, 'O_NONBLOCK', 0))
    with os.fdopen(fd, 'rb') as f:
        opened = os.fstat(f.fileno())
        require(ordinary(opened) and os.path.samestat(before, opened), 'INPUT_CHANGED')
        raw = f.read(MAX_BYTES + 1)
        after = os.fstat(f.fileno())
        current = path.lstat()
        require(ordinary(after) and ordinary(current) and os.path.samestat(after, current)
                and opened.st_size == after.st_size == len(raw)
                and opened.st_mtime_ns == after.st_mtime_ns == current.st_mtime_ns, 'INPUT_CHANGED')
    require(0 < len(raw) <= MAX_BYTES, 'INPUT_SIZE')
    return json.loads(raw.decode('utf-8'), object_pairs_hook=unique, parse_constant=invalid_number)

def fingerprint(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True, separators=(',', ':'), ensure_ascii=True, allow_nan=False).encode('ascii')).hexdigest()

def reconcile(intent, receipt, *, recovery_window=None):
    fields(intent, ('schema_version','profile','mode','source_sha256','target_scope_sha256','previous_state_sha256','desired_state_sha256','valid_from','valid_until'))
    require(type(intent['schema_version']) is int and intent['schema_version'] == 1, 'INVALID_SCHEMA')
    profile = intent['profile']
    require(isinstance(profile,str) and profile in PROFILES, 'INVALID_PROFILE')
    require(isinstance(intent['mode'],str) and intent['mode'] in MODES, 'INVALID_MODE')
    for key in ('source_sha256','target_scope_sha256','previous_state_sha256','desired_state_sha256'):
        digest(intent[key])
    require(intent['previous_state_sha256'] != intent['desired_state_sha256'], 'NO_CHANGE_INTENT')
    start,end=stamp(intent['valid_from']),stamp(intent['valid_until'])
    require(0 < (end-start).total_seconds() <= 3600, 'INVALID_WINDOW')
    fields(receipt, ('schema_version','intent_sha256','outcome','attempted_at','as_of','observations'))
    require(type(receipt['schema_version']) is int and receipt['schema_version']==1,'INVALID_SCHEMA')
    intent_hash=fingerprint(intent)
    require(digest(receipt['intent_sha256']) == intent_hash,'INTENT_MISMATCH')
    outcome=receipt['outcome'];require(isinstance(outcome,str) and outcome in OUTCOMES,'INVALID_OUTCOME')
    as_of=stamp(receipt['as_of'])
    if recovery_window is None:
        require(start <= as_of <= end,'STALE_WINDOW')
        observation_start=start
    else:
        fields(recovery_window, ('valid_from','valid_until'))
        observation_start, observation_end = (stamp(recovery_window[k]) for k in ('valid_from','valid_until'))
        require(start <= observation_start <= as_of <= observation_end and
                0 < (observation_end-observation_start).total_seconds() <= 3600, 'RECOVERY_WINDOW')
    attempted=receipt['attempted_at']
    if outcome=='not-attempted':
        require(attempted is None,'ATTEMPT_MISMATCH')
        earliest=start
    else:
        earliest=stamp(attempted);require(start <= earliest <= min(end, as_of),'ATTEMPT_TIME')
    observations=receipt['observations'];require(isinstance(observations,list) and len(observations)<=len(PROFILES[profile]),'OBSERVATION_COUNT')
    states=[];last=max(earliest, observation_start)
    for index,row in enumerate(observations):
        fields(row,('phase','observed_at','target_scope_sha256','source_sha256','state_sha256'))
        require(row['phase']==PROFILES[profile][index],'PHASE_ORDER')
        require(digest(row['target_scope_sha256'])==intent['target_scope_sha256'],'TARGET_MISMATCH')
        require(digest(row['source_sha256'])==intent['source_sha256'],'SOURCE_MISMATCH')
        when=stamp(row['observed_at']);require(last <= when <= as_of,'OBSERVATION_TIME');last=when
        states.append(digest(row['state_sha256']))
    if len(states)!=len(PROFILES[profile]): status='READBACK_REQUIRED'
    elif len(set(states))!=1: status='CONFLICTING_READBACK'
    elif states[0]==intent['desired_state_sha256']: status='TARGET_STATE_RECORDED'
    elif states[0]==intent['previous_state_sha256']: status='PREVIOUS_STATE_RECORDED_REVIEW'
    else: status='UNEXPECTED_STATE_RECORDED'
    result = {'status':status,'intent_sha256':intent_hash,'receipt_sha256':fingerprint(receipt),'profile':profile,'mode':intent['mode'],'outcome_recorded':outcome,'observations':len(states),'required_observations':len(PROFILES[profile]),'next_action':'INDEPENDENT_REVIEW' if status=='TARGET_STATE_RECORDED' else 'READ_ONLY_RECONCILIATION','write_authorized':False,'retry_authorized':False,'rollback_authorized':False,'production_verified':False,'source_authenticity':'NOT_VERIFIED','freshness_authority':'NOT_VERIFIED','exclusive_access':'NOT_VERIFIED','real_delivery':'NOT_VERIFIED'}
    if recovery_window is not None:
        result.update(observation_window_kind='RECOVERY_READ_ONLY',
                      recovery_window_sha256=fingerprint(recovery_window),
                      original_write_window_extended=False)
    return result

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--intent',required=True,type=Path)
    parser.add_argument('--receipt',required=True,type=Path)
    args=parser.parse_args()
    try:
        result=reconcile(load(args.intent),load(args.receipt))
    except (OSError,ValueError,TypeError,KeyError,RecursionError) as exc:
        print(str(exc) if isinstance(exc,Refusal) else 'INPUT_INVALID',file=sys.stderr)
        return 2
    print(json.dumps(result,sort_keys=True))
    return 0 if result['status']=='TARGET_STATE_RECORDED' else 3

if __name__=='__main__':
    sys.exit(main())
