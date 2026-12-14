import copy, json, subprocess, sys, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parent
SCRIPTS=ROOT.parent/'scripts' if (ROOT.parent/'scripts'/'semantic_evidence.py').is_file() else ROOT
sys.path.insert(0,str(SCRIPTS))
import semantic_evidence as s
STAMPS=('2026-12-14T14:55:58.7445037Z ','2026-12-14T14:56:06.6311174Z ')
SDK_STAMP='2026-12-14T08:50:03.6289771Z '
LOCK='f2e64b6c689d90bc755e0eab8eb7f37211808ef3d39f9d0844443fbbe5155663'

def fixture(profile='sca-toolchain-v1', observed=False):
    sdk=profile=='sdk-probe-v1'
    head='a4a6d83269533b504bcc8fafa6d9c1e81928d717' if sdk else '35ca0a282507820110f48537be24141c688c8c42'
    ident=dict(repository='TalonSQU/tinvest-devkit',repository_id=1344256883,workflow_id=453224863 if sdk else 453711272,run_id=49247918521 if sdk else 49315015675,attempt=1,job_id=151510423726 if sdk else 151742532742,event='pull_request',head_sha=head,base_sha='b'*40 if observed else None,checkout_sha=head)
    e=dict(**ident,schema_version=1,profile=profile,target='1.55.1' if sdk else 'ubuntu-py3.11',lock_sha256=None if sdk else LOCK,packages=None if sdk else 30)
    o=dict(**ident,run_status='completed',run_conclusion='success',job_status='completed',job_conclusion='success',exit_code=0 if observed else None)
    if not observed:o['checkout_sha']=None
    if sdk: rows=[dict(reason='registry transport unavailable: URLError',status='BLOCKED',version='1.55.1')]
    else:
        common=dict(approved_lock=False,findings=[],lock_sha256=LOCK,status='NO_KNOWN_FINDINGS',target='ubuntu-py3.11')
        rows=[dict(**common,source='OSV_QUERYBATCH',positive_control=True,queried=30,scope='PUBLIC_VERSION_ADVISORIES_ONLY'),dict(**common,source='PYPI_ADVISORIES',audited=30,duplicate_advisories=0,installed=30,inventory_match=True,skipped={},unexpected_skips=[])]
    return dict(expect=e,observation=o,log=log(rows, sdk)),rows

def log(rows,sdk=False):return '\n'.join((SDK_STAMP if sdk else STAMPS[min(i,1)])+('SDK_PROBE ' if sdk else 'SCA_TOOLCHAIN_VERIFY ')+json.dumps(x,sort_keys=True) for i,x in enumerate(rows))

class Tests(unittest.TestCase):
    def check(self,d,status,reason=None):
        r=s.evaluate(d);self.assertEqual(r['status'],status,r)
        if reason:self.assertEqual(r['reason'],reason,r)
        for k in ('criterion_ready','write_authorized','approval_granted'):self.assertIs(r[k],False)
        self.assertIsNone(r['evidence_record']);return r
    def test_actual_sdk_negative(self):
        d,_=fixture('sdk-probe-v1');r=self.check(d,'BLOCKED','SDK_UNAVAILABLE');self.assertEqual(r['process_status'],'SUCCESS');self.assertEqual(r['semantic_status'],'BLOCKED');self.assertIsNone(r['exit_code'])
    def test_actual_sca_missing_checkout_exit(self):
        d,_=fixture();r=self.check(d,'NOT_VERIFIED');self.assertEqual(r['semantic_status'],'REPORTS_MATCH');self.assertEqual(r['reports'],2)
    def test_synthetic_complete(self): self.check(fixture(observed=True)[0],'OBSERVATIONS_MATCH')
    def test_negative_even_zero(self):self.check(fixture('sdk-probe-v1',True)[0],'BLOCKED','SDK_UNAVAILABLE')
    def test_sdk_positive_not_supported(self):
        d,rows=fixture('sdk-probe-v1',True);rows[0]['status']='REGISTRY_BYTES_VERIFIED';d['log']=log(rows,True);self.check(d,'BLOCKED','SDK_POSITIVE_SCHEMA_UNSUPPORTED')
    def test_sdk_wrong_version(self):
        d,rows=fixture('sdk-probe-v1');rows[0]['version']='1.55.0';d['log']=log(rows,True);self.check(d,'BLOCKED','TARGET_MISMATCH')
    def test_sdk_rejected(self):
        d,rows=fixture('sdk-probe-v1');rows[0]['status']='REJECTED';d['log']=log(rows,True);self.assertEqual(self.check(d,'BLOCKED')['semantic_status'],'FAIL')
    def test_wrong_identity(self):
        for key in ('repository_id','workflow_id','run_id','attempt','job_id'):
            d,_=fixture(observed=True);d['observation'][key]+=1;self.check(d,'BLOCKED','IDENTITY_MISMATCH')
    def test_bool_id(self):
        d,_=fixture();d['expect']['attempt']=True;self.check(d,'BLOCKED','IDENTITY_MISMATCH')
    def test_wrong_head(self):
        d,_=fixture();d['observation']['head_sha']='a'*40;self.check(d,'BLOCKED','HEAD_MISMATCH')
    def test_checkout_mismatch(self):
        d,_=fixture(observed=True);d['observation']['checkout_sha']='a'*40;self.check(d,'BLOCKED','SHA_MISMATCH')
    def test_base_missing(self):
        d,_=fixture(observed=True);d['observation']['base_sha']=None;self.check(d,'NOT_VERIFIED')
    def test_unknown_pr_base_even_if_other_fields_match(self):
        d,_=fixture(observed=True);d['expect']['base_sha']=d['observation']['base_sha']=None;self.check(d,'NOT_VERIFIED')
    def test_wrong_event(self):
        d,_=fixture(observed=True);d['observation']['event']='push';self.check(d,'BLOCKED','EVENT_MISMATCH')
    def test_wrong_base(self):
        d,_=fixture(observed=True);d['observation']['base_sha']='c'*40;self.check(d,'BLOCKED','SHA_MISMATCH')
    def test_push_can_omit_base(self):
        d,_=fixture(observed=True);d['expect']['base_sha']=d['observation']['base_sha']=None;d['expect']['event']=d['observation']['event']='push';self.check(d,'OBSERVATIONS_MATCH')
    def test_bad_checkout_expected(self):
        d,_=fixture();d['expect']['checkout_sha']=None;self.check(d,'BLOCKED','CHECKOUT_EXPECTATION_REQUIRED')
    def test_nonzero_exit(self):
        d,_=fixture(observed=True);d['observation']['exit_code']=1;self.check(d,'BLOCKED','PROCESS_OR_EXIT_UNSUCCESSFUL')
    def test_unknown_exit(self):
        d,_=fixture(observed=True);d['observation']['exit_code']=None;self.check(d,'NOT_VERIFIED')
    def test_failed_process(self):
        d,_=fixture(observed=True);d['observation']['job_conclusion']='failure';self.check(d,'BLOCKED','PROCESS_OR_EXIT_UNSUCCESSFUL')
    def test_wait(self):
        d,_=fixture();d['observation'].update(run_status='in_progress',run_conclusion=None,job_status='queued',job_conclusion=None);d['log']='';self.check(d,'WAIT_CI')
    def test_conflict(self):
        d,_=fixture();d['observation'].update(job_status='in_progress',job_conclusion=None);self.check(d,'BLOCKED','PROCESS_CONFLICT')
    def test_missing(self):
        d,_=fixture(observed=True);d['log']='';self.check(d,'BLOCKED','REPORT_MISSING')
    def test_partial(self):
        d,rows=fixture();d['log']=log(rows[:1]);self.check(d,'BLOCKED','REPORT_INCOMPLETE')
    def test_duplicate(self):
        d,rows=fixture();d['log']=log(rows+[rows[0]]);self.check(d,'BLOCKED','REPORT_DUPLICATE')
    def test_same_source(self):
        d,rows=fixture();d['log']=log([rows[0],rows[0]]);self.check(d,'BLOCKED','SOURCE_INVALID')
    def test_reverse_report_order(self):
        d,rows=fixture();d['log']=log(list(reversed(rows)));self.check(d,'BLOCKED','REPORT_ORDER_INVALID')
    def test_malformed_prefix_not_ignored(self):
        d,_=fixture(observed=True);d['log']+='\n2026-12-14T14:56:07Z SCA_TOOLCHAIN_VERIFY not-json';self.check(d,'BLOCKED','REPORT_LINE_INVALID')
    def test_hash(self):
        d,rows=fixture();rows[1]['lock_sha256']='a'*64;d['log']=log(rows);self.check(d,'BLOCKED','TARGET_OR_LOCK_MISMATCH')
    def test_count(self):
        d,rows=fixture();rows[0]['queried']=29;d['log']=log(rows);self.check(d,'BLOCKED','COVERAGE_MISMATCH')
    def test_control(self):
        d,rows=fixture();rows[0]['positive_control']=False;d['log']=log(rows);self.check(d,'BLOCKED','CONTROL_FAILED')
    def test_inventory(self):
        d,rows=fixture();rows[1]['inventory_match']=False;d['log']=log(rows);self.check(d,'BLOCKED','CONTROL_FAILED')
    def test_skip(self):
        d,rows=fixture();rows[1]['skipped']={'example':'reason'};d['log']=log(rows);self.check(d,'BLOCKED','COVERAGE_MISMATCH')
    def test_finding(self):
        d,rows=fixture();rows[0]['findings']=['synthetic-advisory'];d['log']=log(rows);self.assertEqual(self.check(d,'BLOCKED')['semantic_status'],'FAIL')
    def test_approval(self):
        d,rows=fixture();rows[0]['approved_lock']=True;d['log']=log(rows);self.check(d,'BLOCKED','APPROVAL_NOT_ALLOWED')
    def test_extra_field(self):
        d,rows=fixture();rows[0]['extra']='private';d['log']=log(rows);self.check(d,'BLOCKED','SCHEMA_INVALID')
    def test_duplicate_json_key(self):
        d,rows=fixture();d['log']=log(rows).replace('"queried": 30','"queried": 29, "queried": 30');self.check(d,'BLOCKED','DUPLICATE_KEY')
    def test_untrusted_line(self):
        d,rows=fixture();d['log']='echo '+log(rows);self.check(d,'BLOCKED','REPORT_LINE_INVALID')
    def test_cli_and_no_echo(self):
        d,_=fixture('sdk-probe-v1');d['log']=d['log'].replace('registry transport unavailable: URLError','PRIVATE_SENTINEL');p=subprocess.run([sys.executable,'-B',str(SCRIPTS/'semantic_evidence.py'),'review'],input=json.dumps(d).encode(),capture_output=True,timeout=5);self.assertEqual(p.returncode,2);self.assertNotIn(b'PRIVATE_SENTINEL',p.stdout+p.stderr)
    def test_cli_invalid(self):
        for raw in (b'{"expect":1,"expect":2}',b'\xff',b' '* (s.MAX_BYTES+1),b'['*2000+b'0'+b']'*2000):
            p=subprocess.run([sys.executable,'-B',str(SCRIPTS/'semantic_evidence.py'),'review'],input=raw,capture_output=True,timeout=5);self.assertEqual(p.returncode,2);self.assertEqual(json.loads(p.stdout)['status'],'BLOCKED')
    def test_register_never_promotes_positive(self):
        d,_=fixture(observed=True);r=s.observation_register(d,'2026-12-14T14:56:07Z','2026-12-14T15:00:00Z');v=r['evidence_record'];self.assertEqual(v['register']['evidence'][0]['kind'],'OBSERVATION');self.assertEqual(v['register']['evidence'][0]['result'],'UNKNOWN');self.assertEqual(v['evaluation']['counts'],{'NOT_VERIFIED':1});self.assertFalse(r['criterion_ready'])
    def test_register_negative_remains_indirect(self):
        d,rows=fixture('sdk-probe-v1');rows[0]['status']='REJECTED';d['log']=log(rows,True);v=s.observation_register(d,'2026-12-14T14:56:07Z','2026-12-14T15:00:00Z')['evidence_record'];self.assertEqual(v['register']['evidence'][0]['result'],'FAIL');self.assertEqual(v['evaluation']['counts'],{'NOT_VERIFIED':1})
    def test_register_invalid_identity_refused(self):
        d,_=fixture();d['observation']['head_sha']='a'*40
        with self.assertRaises(s.Refusal):s.observation_register(d,'2026-12-14T14:56:07Z','2026-12-14T15:00:00Z')
    def test_register_future_refused(self):
        from evidence_core import EvidenceError
        d,_=fixture()
        with self.assertRaises(EvidenceError):s.observation_register(d,'2026-12-14T15:00:01Z','2026-12-14T15:00:00Z')
    def test_register_cli(self):
        d,_=fixture();raw=json.dumps({'data':d,'observed_at':'2026-12-14T14:56:07Z','as_of':'2026-12-14T15:00:00Z'}).encode();p=subprocess.run([sys.executable,'-B',str(SCRIPTS/'semantic_evidence.py'),'register'],input=raw,capture_output=True,timeout=5);self.assertEqual(p.returncode,4);self.assertEqual(json.loads(p.stdout)['evidence_record']['evaluation']['counts'],{'NOT_VERIFIED':1})
    def test_determinism(self):
        d,_=fixture();self.assertEqual(s.evaluate(d),s.evaluate(copy.deepcopy(d)))

if __name__=='__main__':unittest.main()
