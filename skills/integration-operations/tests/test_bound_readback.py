import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import copy
import json
import os
from pathlib import Path
import tempfile
import unittest
from bound_readback import evaluate, load_regular, fingerprint, Refusal

PREV='11111111-1111-1111-1111-111111111111'
NEW='22222222-2222-2222-2222-222222222222'
OLD_V='33333333-3333-3333-3333-333333333333'
NEW_V='44444444-4444-4444-4444-444444444444'
START='2026-12-14T08:00:00Z'; ATTEMPT='2026-12-14T08:01:00Z'; END='2026-12-14T09:00:00Z'
OBS='2026-12-14T08:03:00Z'

def dep(i,v,t):
    return {'id':i,'created_on':t,'source':'api','strategy':'percentage','versions':[{'version_id':v,'percentage':100}]}

def fixture(profile):
    e={'schema_version':2,'profile':profile,'mode':'GITHUB','source_sha256':'a'*64,'valid_from':START,'valid_until':END}
    if profile=='cloudflare-deployment':
        e.update(target={'account_id':'a'*32,'worker':'fixture'},previous=dep(PREV,OLD_V,START),desired={'version':NEW_V})
        response=dep(NEW,NEW_V,'2026-12-14T08:02:00Z'); phases=['list-before','detail','list-after']
    else:
        e.update(target={'bot_id':123},previous={'url':''},desired={'url':'https://example.invalid/webhook','allowed_updates':['message'],'max_connections':1})
        response={'get_me':{'id':123,'is_bot':True},'webhook_info':{**e['desired'],'has_custom_certificate':False,'pending_update_count':0}}; phases=['before','after']
    r={'schema_version':2,'expect_sha256':fingerprint(e),'outcome':'ambiguous','attempted_at':ATTEMPT,'as_of':OBS,
       'observations':[{'phase':p,'observed_at':OBS,'target':copy.deepcopy(e['target']),'source_sha256':'a'*64,'response':copy.deepcopy(response)} for p in phases]}
    return e,r

class BoundTests(unittest.TestCase):
    def setUp(self): self.e,self.r=fixture('cloudflare-deployment')
    def result(self): return evaluate(self.e,self.r)
    def rehash(self): self.r['expect_sha256']=fingerprint(self.e)
    def test_cf_target(self):
        x=self.result();self.assertEqual(x['status'],'TARGET_STATE_RECORDED');self.assertFalse(x['write_authorized']);self.assertFalse(x['retry_authorized']);self.assertEqual(x['provider_identity_authority'],'NOT_VERIFIED')
    def test_reject_arbitrary_state_hash(self):
        self.r['observations'][0]['state_sha256']='d'*64
        with self.assertRaises(Refusal):self.result()
    def test_expect_changed(self):
        self.e['target']['worker']='other'
        with self.assertRaisesRegex(Refusal,'EXPECT_MISMATCH'):self.result()
    def test_wrong_worker(self):
        self.r['observations'][1]['target']['worker']='other'
        with self.assertRaisesRegex(Refusal,'TARGET_MISMATCH'):self.result()
    def test_wrong_account(self):
        self.r['observations'][1]['target']['account_id']='b'*32
        with self.assertRaisesRegex(Refusal,'TARGET_MISMATCH'):self.result()
    def test_invalid_account(self):
        self.e['target']['account_id']='../anything';self.rehash()
        with self.assertRaises(Refusal):self.result()
    def test_source_mismatch(self):
        self.r['observations'][2]['source_sha256']='b'*64
        with self.assertRaisesRegex(Refusal,'SOURCE_MISMATCH'):self.result()
    def test_changed_deployment_same_version(self):
        self.r['observations'][1]['response']['id']=PREV
        self.assertEqual(self.result()['status'],'CONFLICTING_READBACK')
    def test_old_id(self):
        for row in self.r['observations']: row['response']['id']=PREV
        self.assertEqual(self.result()['status'],'DEPLOYMENT_ID_OR_TIME_NOT_NEW')
    def test_pre_attempt(self):
        for row in self.r['observations']:row['response']['created_on']='2026-12-14T08:00:30Z'
        self.assertEqual(self.result()['status'],'DEPLOYMENT_ID_OR_TIME_NOT_NEW')
    def test_future(self):
        self.r['observations'][0]['response']['created_on']=END
        with self.assertRaisesRegex(Refusal,'FUTURE_DEPLOYMENT'):self.result()
    def test_old_state(self):
        for row in self.r['observations']:row['response']=copy.deepcopy(self.e['previous'])
        self.assertEqual(self.result()['status'],'PREVIOUS_STATE_RECORDED_REVIEW')
    def test_old_version_new_deployment(self):
        for row in self.r['observations']:row['response']['versions'][0]['version_id']=OLD_V
        self.assertEqual(self.result()['status'],'UNEXPECTED_STATE_RECORDED')
    def test_wrong_phase(self):
        self.r['observations'][1]['phase']='list-after'
        with self.assertRaises(Refusal):self.result()
    def test_partial(self):
        self.r['observations'].pop();self.assertEqual(self.result()['status'],'READBACK_REQUIRED')
    def test_stale(self):
        self.r['as_of']='2026-12-14T09:00:01Z'
        with self.assertRaisesRegex(Refusal,'STALE_WINDOW'):self.result()
    def test_not_attributed(self):
        self.r.update(outcome='not-attempted',attempted_at=None)
        x=self.result();self.assertEqual(x['status'],'TARGET_STATE_RECORDED');self.assertEqual(x['write_attribution'],'NOT_VERIFIED')
    def test_tg_target(self):
        self.e,self.r=fixture('telegram-webhook');self.assertEqual(self.result()['status'],'TARGET_STATE_RECORDED');self.assertFalse(self.result()['secret_verified'])
    def test_tg_wrong_bot(self):
        self.e,self.r=fixture('telegram-webhook');self.r['observations'][1]['response']['get_me']['id']=999
        with self.assertRaisesRegex(Refusal,'BOT_ID_MISMATCH'):self.result()
    def test_tg_not_bot(self):
        self.e,self.r=fixture('telegram-webhook');self.r['observations'][0]['response']['get_me']['is_bot']=False
        with self.assertRaises(Refusal):self.result()
    def test_tg_route_drift(self):
        self.e,self.r=fixture('telegram-webhook');self.r['observations'][1]['response']['webhook_info']['url']='https://example.invalid/other'
        self.assertEqual(self.result()['status'],'CONFLICTING_READBACK')
    def test_tg_absent(self):
        self.e,self.r=fixture('telegram-webhook')
        for row in self.r['observations']:row['response']['webhook_info']={'url':'','has_custom_certificate':False,'pending_update_count':0}
        self.assertEqual(self.result()['status'],'PREVIOUS_STATE_RECORDED_REVIEW')
    def test_tg_error(self):
        self.e,self.r=fixture('telegram-webhook');self.r['observations'][1]['response']['webhook_info']['last_error_date']=100
        self.assertEqual(self.result()['status'],'ERROR_HISTORY_REVIEW')
    def test_delete_not_supported(self):
        self.e,self.r=fixture('telegram-webhook');self.e['desired']={'url':''};self.rehash()
        with self.assertRaises(Refusal):self.result()
    def test_tg_api_extra_fields(self):
        self.e,self.r=fixture('telegram-webhook');self.r['observations'][0]['response']['get_me']['active_usernames']=['fixture'];self.assertEqual(self.result()['status'],'TARGET_STATE_RECORDED')
    def test_load(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'data';p.write_text('{"a":1}');self.assertEqual(load_regular(p),{'a':1});p.write_text('{"a":1,"a":2}')
            with self.assertRaisesRegex(Refusal,'DUPLICATE_KEY'):load_regular(p)
    def test_hardlink(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'data';p.write_text('{}');q=Path(d)/'alias'
            try:os.link(p,q)
            except OSError:self.skipTest('hardlink unavailable')
            with self.assertRaises(Refusal):load_regular(q)
    def test_symlink(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'data';p.write_text('{}');q=Path(d)/'alias'
            try:q.symlink_to(p)
            except OSError:self.skipTest('symlink unavailable')
            with self.assertRaises(Refusal):load_regular(q)

if __name__=='__main__':unittest.main()
