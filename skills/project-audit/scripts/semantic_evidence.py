#!/usr/bin/env python3
"""Bounded offline adapter for explicit report contracts. No I/O authority."""
from __future__ import annotations
import hashlib
import json
import re
import sys

MAX_BYTES = 2 * 1024 * 1024
MAX_REPORT = 32 * 1024
MAX_LINES = 20000
SHA = re.compile(r'[0-9a-f]{40}\Z')
DIGEST = re.compile(r'[0-9a-f]{64}\Z')
REPO = re.compile(r'[A-Za-z0-9_.-]{1,100}/[A-Za-z0-9_.-]{1,100}\Z')
TARGET = re.compile(r'[A-Za-z0-9_.-]{1,96}\Z')
LINE = re.compile(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,9})?Z (SDK_PROBE|SCA_TOOLCHAIN_VERIFY) (.*)\Z')
IDENTITY = {'repository','repository_id','workflow_id','run_id','attempt','job_id','event','head_sha','base_sha','checkout_sha'}
OBS = IDENTITY | {'run_status','run_conclusion','job_status','job_conclusion','exit_code'}
EXPECT = IDENTITY | {'schema_version','profile','target','lock_sha256','packages'}

class Refusal(ValueError):
    pass

def require(ok, code):
    if not ok: raise Refusal(code)

def fields(x, keys):
    require(type(x) is dict and set(x) == keys, 'SCHEMA_INVALID')

def positive(x):
    return type(x) is int and 0 < x <= 2**63-1

def match(regex, x):
    return type(x) is str and regex.fullmatch(x) is not None

def pairs(rows):
    d = {}
    for key, value in rows:
        require(key not in d, 'DUPLICATE_KEY'); d[key] = value
    return d

def integer(s):
    require(len(s.lstrip('-')) <= 19, 'INTEGER_LIMIT')
    return int(s)

def bad_number(_):
    raise Refusal('NUMBER_INVALID')

def decode(raw):
    obj = json.loads(raw, object_pairs_hook=pairs, parse_int=integer,
                     parse_constant=bad_number, parse_float=bad_number)
    pending = [(obj,0)]
    while pending:
        x,n = pending.pop(); require(n <= 24, 'DEPTH_LIMIT')
        if type(x) is dict: pending.extend((v,n+1) for v in x.values())
        elif type(x) is list: pending.extend((v,n+1) for v in x)
    return obj

def canonical(x):
    return json.dumps(x, sort_keys=True, ensure_ascii=True, separators=(',',':'), allow_nan=False).encode('ascii')

def identity(e,o):
    fields(e, EXPECT); fields(o, OBS)
    require(type(e['schema_version']) is int and e['schema_version']==1, 'SCHEMA_VERSION')
    for k in ('repository_id','workflow_id','run_id','attempt','job_id'):
        require(positive(e[k]) and positive(o[k]) and e[k]==o[k], 'IDENTITY_MISMATCH')
    require(match(REPO,e['repository']) and e['repository']==o['repository'], 'IDENTITY_MISMATCH')
    require(type(e['event']) is str and e['event'] in ('push','pull_request') and e['event']==o['event'],'EVENT_MISMATCH')
    require(match(SHA,e['head_sha']) and e['head_sha']==o['head_sha'], 'HEAD_MISMATCH')
    for k in ('base_sha','checkout_sha'):
        require(e[k] is None or match(SHA,e[k]), 'EXPECTED_SHA_INVALID')
        require(o[k] is None or match(SHA,o[k]), 'OBSERVED_SHA_INVALID')
        if o[k] is not None: require(e[k] == o[k], 'SHA_MISMATCH')
    require(e['checkout_sha'] is not None, 'CHECKOUT_EXPECTATION_REQUIRED')
    require(type(e['profile']) is str and e['profile'] in ('sdk-probe-v1','sca-toolchain-v1'), 'PROFILE_UNSUPPORTED')
    require(match(TARGET,e['target']), 'TARGET_INVALID')
    if e['profile']=='sdk-probe-v1':
        require(e['lock_sha256'] is None and e['packages'] is None,'PROFILE_INVALID')
    else:
        require(match(DIGEST,e['lock_sha256']) and positive(e['packages']) and e['packages']<=10000,'PROFILE_INVALID')
    for k in ('run_status','job_status'):
        require(type(o[k]) is str and o[k] in ('queued','in_progress','completed','waiting','pending','requested'),'PROCESS_INVALID')
    for s,c in [('run_status','run_conclusion'),('job_status','job_conclusion')]:
        require((o[s]!='completed' and o[c] is None) or (o[s]=='completed' and type(o[c]) is str and o[c] in ('success','failure','cancelled','timed_out','skipped','neutral','action_required','startup_failure','stale')), 'PROCESS_INVALID')
    require(o['exit_code'] is None or (type(o['exit_code']) is int and 0<=o['exit_code']<=255), 'EXIT_INVALID')
    require(o['run_status']!='completed' or o['job_status']=='completed','PROCESS_CONFLICT')

def extract(log, prefix):
    require(type(log) is str and len(log.encode('utf-8'))<=MAX_BYTES,'LOG_LIMIT')
    lines=log.splitlines(); require(len(lines)<=MAX_LINES,'LOG_LIMIT')
    rows=[]
    for line in lines:
        m=LINE.fullmatch(line)
        if m and m[1]==prefix:
            require(m[2].startswith('{'),'REPORT_LINE_INVALID')
            require(len(m[2].encode('utf-8'))<=MAX_REPORT,'REPORT_LIMIT')
            value=decode(m[2]); require(type(value) is dict,'REPORT_INVALID'); rows.append(value)
            require(len(rows)<=2,'REPORT_DUPLICATE')
        elif re.search(r'(?:^|\s)'+re.escape(prefix)+r'(?:\s|$)',line):
            require(False,'REPORT_LINE_INVALID')
    return rows

def report_state(e, rows):
    if not rows: return 'MISSING','REPORT_MISSING'
    if e['profile']=='sdk-probe-v1':
        require(len(rows)==1,'REPORT_DUPLICATE')
        x=rows[0]; require(x.get('version')==e['target'],'TARGET_MISMATCH')
        # Only the actual negative schema is supported in v1. A positive registry
        # report requires an independent expected digest and artifact adapter.
        if x.get('status') in ('BLOCKED','REJECTED'):
            fields(x,{'version','status','reason'})
            require(type(x['reason']) is str and 0<len(x['reason'])<=4096,'REPORT_INVALID')
            return ('BLOCKED','SDK_UNAVAILABLE') if x['status']=='BLOCKED' else ('FAIL','SDK_REJECTED')
        return 'UNKNOWN','SDK_POSITIVE_SCHEMA_UNSUPPORTED'
    if any(x.get('status') in ('BLOCKED','FAIL','REJECTED') for x in rows):
        return 'BLOCKED','SCA_REPORT_NEGATIVE'
    require(len(rows)==2,'REPORT_INCOMPLETE')
    require(all(type(x.get('source')) is str for x in rows),'SOURCE_INVALID')
    by={x['source']:x for x in rows}; require(set(by)=={'OSV_QUERYBATCH','PYPI_ADVISORIES'},'SOURCE_INVALID')
    require([x['source'] for x in rows]==['OSV_QUERYBATCH','PYPI_ADVISORIES'],'REPORT_ORDER_INVALID')
    osv,pypi=by['OSV_QUERYBATCH'],by['PYPI_ADVISORIES']
    common={'approved_lock','findings','lock_sha256','source','status','target'}
    fields(osv,common|{'positive_control','queried','scope'})
    fields(pypi,common|{'audited','duplicate_advisories','installed','inventory_match','skipped','unexpected_skips'})
    for x in (osv,pypi):
        require(x['target']==e['target'] and x['lock_sha256']==e['lock_sha256'],'TARGET_OR_LOCK_MISMATCH')
        require(x['approved_lock'] is False,'APPROVAL_NOT_ALLOWED')
        require(type(x['findings']) is list,'FINDINGS_INVALID')
        if x['findings']: return 'FAIL','ADVISORIES_REPORTED'
        require(x['status']=='NO_KNOWN_FINDINGS','REPORT_STATUS_INVALID')
    require(osv['scope']=='PUBLIC_VERSION_ADVISORIES_ONLY','SCOPE_INVALID')
    for x in (osv['queried'],pypi['audited'],pypi['installed']):
        require(type(x) is int and x==e['packages'],'COVERAGE_MISMATCH')
    require(osv['positive_control'] is True and pypi['inventory_match'] is True,'CONTROL_FAILED')
    require(type(pypi['skipped']) is dict and not pypi['skipped'] and type(pypi['unexpected_skips']) is list and not pypi['unexpected_skips'],'COVERAGE_MISMATCH')
    require(type(pypi['duplicate_advisories']) is int and pypi['duplicate_advisories']==0,'ADVISORY_COUNT_INVALID')
    return 'REPORTS_MATCH','NO_KNOWN_FINDINGS_REPORTED'

def evaluate(data):
    # Fixed output. Never echo log, raw provider reason or target identifiers.
    result={'status':'BLOCKED','reason':'INPUT_INVALID','semantic_status':'UNKNOWN','process_status':'UNKNOWN',
            'exit_code':None,'reports':0,'report_sha256':None,'log_projection_sha256':None,'evidence_record':None,
            'criterion_ready':False,'write_authorized':False,'approval_granted':False,
            'source_authenticity':'NOT_VERIFIED','content_integrity':'NOT_VERIFIED','freshness':'NOT_VERIFIED'}
    try:
        fields(data,{'expect','observation','log'}); e,o=data['expect'],data['observation']; identity(e,o)
        result['exit_code']=o['exit_code']
        process=('WAIT_CI' if o['run_status']!='completed' or o['job_status']!='completed' else
                 'SUCCESS' if o['run_conclusion']==o['job_conclusion']=='success' else 'UNSUCCESSFUL')
        result['process_status']=process
        prefix='SDK_PROBE' if e['profile']=='sdk-probe-v1' else 'SCA_TOOLCHAIN_VERIFY'
        rows=extract(data['log'],prefix); result['reports']=len(rows)
        result['log_projection_sha256']=hashlib.sha256(data['log'].encode('utf-8')).hexdigest()
        if rows: result['report_sha256']=hashlib.sha256(canonical(rows)).hexdigest()
        semantic,reason=report_state(e,rows); result['semantic_status']=semantic
        # Negative reports stay negative even when the process exited normally.
        if semantic in ('FAIL','BLOCKED'): result.update(status='BLOCKED',reason=reason)
        elif process=='WAIT_CI': result.update(status='WAIT_CI',reason='PROCESS_INCOMPLETE')
        elif process!='SUCCESS' or o['exit_code'] not in (0,None): result.update(status='BLOCKED',reason='PROCESS_OR_EXIT_UNSUCCESSFUL')
        elif semantic!='REPORTS_MATCH': result.update(status='BLOCKED',reason=reason)
        elif o['checkout_sha'] is None or ((e['event']=='pull_request' or e['base_sha'] is not None) and o['base_sha'] is None) or o['exit_code'] is None:
            result.update(status='NOT_VERIFIED',reason='CHECKOUT_BASE_OR_EXIT_UNOBSERVED')
        else:
            # This is a match of supplied observations, not an Evidence Core PASS
            # record. A trusted harvesting adapter must establish provenance.
            result.update(status='OBSERVATIONS_MATCH',reason='SUPPLIED_SCOPE_MATCH')
        return result
    except (Refusal, UnicodeError, ValueError, TypeError, RecursionError, OverflowError, KeyError) as exc:
        result.update(status='BLOCKED',reason=str(exc) if isinstance(exc,Refusal) else 'INPUT_INVALID')
        return result

def observation_register(data, observed_at, as_of):
    """Produce an indirect Evidence Core register, never a CHECK/PASS claim."""
    from evidence_core import evaluate as validate_register
    result=evaluate(data)
    require(result['report_sha256'] is not None and result['semantic_status'] in
            ('BLOCKED','FAIL','REPORTS_MATCH'), 'REGISTER_REPORT_UNAVAILABLE')
    e=data['expect']
    digest=hashlib.sha256(canonical(e)).hexdigest()
    sid='semantic-'+digest
    scope='semantic.'+e['profile']
    record_id='report-'+result['report_sha256']
    register={'schema_version':1,'snapshot':{'id':sid,'fingerprint':digest,'as_of':as_of},
              'evidence':[{'id':record_id,'snapshot_id':sid,'fingerprint':digest,'scope':scope,
                           'kind':'OBSERVATION','result':'FAIL' if result['semantic_status']=='FAIL' else 'UNKNOWN',
                           'source': 'supplied report '+result['report_sha256']+'; run '+str(e['run_id'])+' job '+str(e['job_id']),
                           'observed_at':observed_at,'limitations':['Supplied observations, not independently authenticated.',
                           'Fingerprint covers the expected contract, not repository bytes.',
                           'No criterion readiness or authorization; no CHECK or PASS.']}],
              'criteria':[{'id':'semantic-report','scope':scope,'evidence_ids':[record_id]}]}
    evaluation=validate_register(register)
    result['evidence_record']={'register':register,'evaluation':evaluation}
    return result


def main():
    if sys.argv[1:] not in (['review'],['register']):
        print('SEMANTIC_EVIDENCE_USAGE',file=sys.stderr);return 2
    try:
        raw=b'' if sys.stdin.isatty() else sys.stdin.buffer.read(MAX_BYTES+1)
        require(0<len(raw)<=MAX_BYTES,'INPUT_LIMIT')
        data=decode(raw.decode('utf-8'))
        if sys.argv[1:]==['register']:
            fields(data,{'data','observed_at','as_of'})
            result=observation_register(data['data'],data['observed_at'],data['as_of'])
        else:
            result=evaluate(data)
    except (OSError,ValueError,TypeError,UnicodeError,RecursionError,OverflowError):
        result=evaluate(None)
    print(json.dumps(result,sort_keys=True));return {'OBSERVATIONS_MATCH':0,'BLOCKED':2,'WAIT_CI':3,'NOT_VERIFIED':4}[result['status']]

if __name__=='__main__': raise SystemExit(main())
