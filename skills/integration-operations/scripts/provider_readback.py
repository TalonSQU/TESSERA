#!/usr/bin/env python3
"""Pure provider-specific projections. Input is supplied offline; no API calls.
Only single-version 100% deployments and ordinary HTTPS Telegram webhooks.
"""
from __future__ import annotations
import argparse
import json
import re
import sys
from datetime import datetime
from urllib.parse import urlsplit
from readback import Refusal, require, fields, load, fingerprint

UUID = re.compile(r'[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\Z')
TIME = re.compile(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?Z\Z')
UPDATE = re.compile(r'[a-z][a-z0-9_]{0,63}\Z')


def uid(value):
    require(isinstance(value,str) and UUID.fullmatch(value),'INVALID_UUID')
    return value


def timestamp(value):
    require(isinstance(value,str) and TIME.fullmatch(value),'INVALID_TIMESTAMP')
    try:
        return datetime.fromisoformat(value[:-1]+'+00:00')
    except ValueError:
        raise Refusal('INVALID_TIMESTAMP') from None


def deployment(row):
    # Projection of canonical provider rows. Unrelated API metadata is ignored.
    require(isinstance(row,dict),'INVALID_DEPLOYMENT')
    identity=uid(row.get('id')); created=timestamp(row.get('created_on'))
    versions=row.get('versions')
    require(isinstance(versions,list) and len(versions)==1 and isinstance(versions[0],dict),'SPLIT_OR_MISSING_TRAFFIC')
    version=uid(versions[0].get('version_id')); share=versions[0].get('percentage')
    require(type(share) in (int,float) and share==100,'TRAFFIC_NOT_100')
    source=row.get('source'); strategy=row.get('strategy')
    require(isinstance(source,str) and isinstance(strategy,str) and len(source)<=64 and len(strategy)<=64,'INVALID_DEPLOYMENT_METADATA')
    return identity,created,version,source,strategy


def base_report(status):
    return {'status':status,'source_authenticity':'NOT_VERIFIED','actual_network':'NOT_RUN','write_authorized':False,'retry_authorized':False,'rollback_authorized':False,'production_verified':False}


def cloudflare(expect, supplied):
    fields(expect,('previous_deployment','desired_version'))
    previous=deployment(expect['previous_deployment']); target=uid(expect['desired_version'])
    require(previous[2]!=target,'NO_CHANGE_INTENT')
    fields(supplied,('list_before','detail','list_after'))
    first,detail,last=(deployment(supplied[k]) for k in ('list_before','detail','list_after'))
    if first!=detail or first!=last:
        return base_report('CONFLICTING_READBACK')
    if first==previous:
        return base_report('PREVIOUS_STATE_RECORDED_REVIEW')
    if first[0]==previous[0] or first[1]<=previous[1]:
        return base_report('DEPLOYMENT_ID_OR_TIME_NOT_NEW')
    if first[2]!=target or first[3:]!=('api','percentage'):
        return base_report('UNEXPECTED_STATE_RECORDED')
    return {**base_report('TARGET_DEPLOYMENT_RECORDED'),'canonical_row_sha256':fingerprint([first[0],first[1].isoformat(),*first[2:]]),'global_convergence':'NOT_VERIFIED','storage_rollback':'NOT_VERIFIED'}


def route(value):
    # Narrow webhook profile: HTTPS only, exact URL comparison, no credentials,
    # query/fragment, Unicode hostname, or explicit unapproved port.
    require(isinstance(value,str) and 1<=len(value)<=2048 and value.isascii() and all(32<ord(c)<127 for c in value) and '\\' not in value and '?' not in value and '#' not in value,'INVALID_WEBHOOK_URL')
    try:
        parsed=urlsplit(value); port=parsed.port
    except ValueError:
        raise Refusal('INVALID_WEBHOOK_URL') from None
    require(parsed.scheme=='https' and parsed.hostname and parsed.username is None and parsed.password is None and port in (None,443,80,88,8443) and parsed.path.startswith('/') and bool(parsed.path.strip('/')),'INVALID_WEBHOOK_URL')
    return value


def update_types(value):
    require(isinstance(value,list) and 1<=len(value)<=64 and all(isinstance(x,str) and UPDATE.fullmatch(x) for x in value) and len(set(value))==len(value),'INVALID_UPDATE_TYPES')
    return sorted(value)


def connections(value):
    require(type(value) is int and 1<=value<=100,'INVALID_CONNECTIONS')
    return value


def webhook(row):
    require(isinstance(row,dict),'INVALID_WEBHOOK_READBACK')
    uri=route(row.get('url')); allowed=update_types(row.get('allowed_updates')); count=connections(row.get('max_connections'))
    require(row.get('has_custom_certificate') is False,'CUSTOM_CERTIFICATE_NOT_SUPPORTED')
    pending=row.get('pending_update_count');require(type(pending) is int and pending>=0,'INVALID_PENDING_COUNT')
    errors=[]
    for key in ('last_error_date','last_synchronization_error_date'):
        if key in row:
            require(type(row[key]) is int and row[key]>0,'INVALID_ERROR_DATE')
            errors.append(key)
    return (uri,allowed,count),pending,errors


def telegram(expect,supplied):
    fields(expect,('url','allowed_updates','max_connections'))
    target=(route(expect['url']),update_types(expect['allowed_updates']),connections(expect['max_connections']))
    fields(supplied,('before','after'))
    first,p1,e1=webhook(supplied['before']);last,p2,e2=webhook(supplied['after'])
    status='WEBHOOK_CONFIGURATION_RECORDED'
    if first!=last: status='CONFLICTING_READBACK'
    elif first!=target: status='UNEXPECTED_STATE_RECORDED'
    elif e1 or e2: status='ERROR_HISTORY_REVIEW'
    return {**base_report(status),'pending_before':p1,'pending_after':p2,'error_history_present':bool(e1 or e2),'secret_verified':False,'bot_identity_verified':False,'real_delivery':'NOT_VERIFIED'}


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('provider',choices=('cloudflare','telegram'));p.add_argument('--expect',required=True);p.add_argument('--receipt',required=True);a=p.parse_args()
    try:
        result=(cloudflare if a.provider=='cloudflare' else telegram)(load(a.expect),load(a.receipt))
    except (OSError,ValueError,TypeError,KeyError,RecursionError) as exc:
        print(str(exc) if isinstance(exc,Refusal) else 'INPUT_INVALID',file=sys.stderr);return 2
    print(json.dumps(result,sort_keys=True));return 0 if result['status'] in ('TARGET_DEPLOYMENT_RECORDED','WEBHOOK_CONFIGURATION_RECORDED') else 3

if __name__=='__main__': sys.exit(main())
