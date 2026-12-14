import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import copy
import json
import tempfile
import unittest
from pathlib import Path
from readback import reconcile, fingerprint, load, Refusal


def sample(profile='cloudflare-deployment', outcome='ambiguous'):
    intent={'schema_version':1,'profile':profile,'mode':'GITHUB','source_sha256':'a'*64,'target_scope_sha256':'b'*64,'previous_state_sha256':'c'*64,'desired_state_sha256':'d'*64,'valid_from':'2026-12-14T08:00:00Z','valid_until':'2026-12-14T09:00:00Z'}
    phases=['list-before','detail','list-after'] if profile=='cloudflare-deployment' else ['before','after']
    receipt={'schema_version':1,'intent_sha256':fingerprint(intent),'outcome':outcome,'attempted_at':None if outcome=='not-attempted' else '2026-12-14T08:10:00Z','as_of':'2026-12-14T08:20:00Z','observations':[{'phase':phase,'observed_at':f'2026-12-14T08:1{index+1}:00Z','target_scope_sha256':'b'*64,'source_sha256':'a'*64,'state_sha256':'d'*64} for index,phase in enumerate(phases)]}
    return intent,receipt

class ReadbackTests(unittest.TestCase):
    def setUp(self): self.i,self.r=sample()
    def check(self,state): self.assertEqual(reconcile(self.i,self.r)['status'],state)
    def reject(self,edit):
        edit(self.i,self.r)
        with self.assertRaises(Refusal): reconcile(self.i,self.r)
    def test_target_after_ambiguous(self):
        self.check('TARGET_STATE_RECORDED')
        for key in ('write_authorized','retry_authorized','rollback_authorized','production_verified'):
            self.assertIs(reconcile(self.i,self.r)[key],False)
    def test_previous_is_not_retry(self):
        for x in self.r['observations']: x['state_sha256']='c'*64
        self.check('PREVIOUS_STATE_RECORDED_REVIEW');self.assertFalse(reconcile(self.i,self.r)['retry_authorized'])
    def test_unexpected(self):
        for x in self.r['observations']: x['state_sha256']='e'*64
        self.check('UNEXPECTED_STATE_RECORDED')
    def test_drift(self): self.r['observations'][-1]['state_sha256']='e'*64;self.check('CONFLICTING_READBACK')
    def test_missing(self): self.r['observations'].pop();self.check('READBACK_REQUIRED')
    def test_ack_only(self): self.r['outcome']='acknowledged';self.r['observations']=[];self.check('READBACK_REQUIRED')
    def test_rejected_not_proof(self): self.r['outcome']='rejected';self.check('TARGET_STATE_RECORDED');self.assertFalse(reconcile(self.i,self.r)['production_verified'])
    def test_telegram(self): self.i,self.r=sample('telegram-webhook');self.check('TARGET_STATE_RECORDED');self.assertEqual(reconcile(self.i,self.r)['real_delivery'],'NOT_VERIFIED')
    def test_local(self): self.i,self.r=sample('local-service','not-attempted');self.i['mode']='LOCAL';self.r['intent_sha256']=fingerprint(self.i);self.check('TARGET_STATE_RECORDED')
    def test_hybrid(self): self.i['mode']='HYBRID';self.r['intent_sha256']=fingerprint(self.i);self.check('TARGET_STATE_RECORDED')
    def test_intent_swap(self): self.reject(lambda i,r:i.update(source_sha256='e'*64))
    def test_wrong_target(self): self.reject(lambda i,r:r['observations'][0].update(target_scope_sha256='e'*64))
    def test_wrong_source(self): self.reject(lambda i,r:r['observations'][0].update(source_sha256='e'*64))
    def test_order(self): self.reject(lambda i,r:r['observations'].reverse())
    def test_pre_attempt(self): self.reject(lambda i,r:r['observations'][0].update(observed_at='2026-12-14T08:09:00Z'))
    def test_future(self): self.reject(lambda i,r:r['observations'][-1].update(observed_at='2026-12-14T08:21:00Z'))
    def test_stale(self): self.reject(lambda i,r:r.update(as_of='2026-12-14T09:00:01Z'))
    def test_unexpected_fields(self): self.reject(lambda i,r:r.update(token='synthetic'))
    def test_no_attempt_with_time(self): self.reject(lambda i,r:r.update(outcome='not-attempted'))
    def test_invalid_time(self): self.reject(lambda i,r:r.update(as_of='2026-12-99T09:00:01Z'))
    def test_bad_version(self): self.reject(lambda i,r:r.update(schema_version=True))
    def test_no_op(self):
        self.i['desired_state_sha256']=self.i['previous_state_sha256'];self.r['intent_sha256']=fingerprint(self.i)
        with self.assertRaises(Refusal):reconcile(self.i,self.r)
    def test_long_window(self):
        self.i['valid_until']='2026-12-14T10:00:00Z';self.r['intent_sha256']=fingerprint(self.i)
        with self.assertRaises(Refusal):reconcile(self.i,self.r)
    def test_duplicate_keys(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'data.json';p.write_text('{"a":1,"a":2}')
            with self.assertRaises(Refusal):load(p)
    def test_oversize(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'data.json';p.write_bytes(b' '*65537)
            with self.assertRaises(Refusal):load(p)
    def test_nonfinite(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'data.json';p.write_text('{"x":NaN}')
            with self.assertRaises(Refusal):load(p)

if __name__=='__main__': unittest.main()
