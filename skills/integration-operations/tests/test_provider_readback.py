import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import copy
import json
import unittest
from provider_readback import cloudflare,telegram,Refusal

P='11111111-1111-1111-1111-111111111111'; D='22222222-2222-2222-2222-222222222222'; V1='33333333-3333-3333-3333-333333333333'; V2='44444444-4444-4444-4444-444444444444'

def row(id=P,version=V1,time='2026-12-14T08:00:00Z'):
    return {'id':id,'created_on':time,'source':'api','strategy':'percentage','versions':[{'version_id':version,'percentage':100}]}

class CloudTests(unittest.TestCase):
    def setUp(self):
        self.expect={'previous_deployment':row(),'desired_version':V2};self.receipt={k:row(D,V2,'2026-12-14T08:01:00Z') for k in ('list_before','detail','list_after')}
    def check(self,status):self.assertEqual(cloudflare(self.expect,self.receipt)['status'],status)
    def test_exact(self):self.check('TARGET_DEPLOYMENT_RECORDED');self.assertFalse(cloudflare(self.expect,self.receipt)['production_verified'])
    def test_drift(self):self.receipt['list_after']=row();self.check('CONFLICTING_READBACK')
    def test_old(self):self.receipt={k:row() for k in self.receipt};self.check('PREVIOUS_STATE_RECORDED_REVIEW')
    def test_same_id(self):self.receipt={k:row(P,V2,'2026-12-14T08:01:00Z') for k in self.receipt};self.check('DEPLOYMENT_ID_OR_TIME_NOT_NEW')
    def test_same_time(self):self.receipt={k:row(D,V2) for k in self.receipt};self.check('DEPLOYMENT_ID_OR_TIME_NOT_NEW')
    def test_wrong_version(self):self.receipt={k:row(D,V1,'2026-12-14T08:01:00Z') for k in self.receipt};self.check('UNEXPECTED_STATE_RECORDED')
    def test_wrong_source(self):
        for v in self.receipt.values():v['source']='other'
        self.check('UNEXPECTED_STATE_RECORDED')
    def test_split(self):
        self.receipt['detail']['versions'].append({'version_id':V1,'percentage':0})
        with self.assertRaises(Refusal):cloudflare(self.expect,self.receipt)
    def test_bool_share(self):
        self.receipt['detail']['versions'][0]['percentage']=True
        with self.assertRaises(Refusal):cloudflare(self.expect,self.receipt)
    def test_fraction_time(self):
        self.expect['previous_deployment']['created_on']='2026-12-14T08:01:00.1Z'
        for v in self.receipt.values():v['created_on']='2026-12-14T08:01:00.2Z'
        self.check('TARGET_DEPLOYMENT_RECORDED')

class TelegramTests(unittest.TestCase):
    def setUp(self):
        self.expect={'url':'https://example.invalid/webhook','allowed_updates':['message'],'max_connections':1}
        self.receipt={k:{**copy.deepcopy(self.expect),'has_custom_certificate':False,'pending_update_count':0} for k in ('before','after')}
    def check(self,status):self.assertEqual(telegram(self.expect,self.receipt)['status'],status)
    def test_exact(self):
        self.check('WEBHOOK_CONFIGURATION_RECORDED');r=telegram(self.expect,self.receipt);self.assertFalse(r['secret_verified']);self.assertEqual(r['real_delivery'],'NOT_VERIFIED');self.assertNotIn(self.expect['url'],json.dumps(r))
    def test_pending_changes(self):self.receipt['after']['pending_update_count']=3;self.check('WEBHOOK_CONFIGURATION_RECORDED')
    def test_error_history(self):self.receipt['before']['last_error_date']=100;self.check('ERROR_HISTORY_REVIEW')
    def test_drift(self):self.receipt['after']['max_connections']=2;self.check('CONFLICTING_READBACK')
    def test_wrong_route(self):
        for v in self.receipt.values():v['url']='https://example.invalid/other'
        self.check('UNEXPECTED_STATE_RECORDED')
    def test_wrong_updates(self):
        for v in self.receipt.values():v['allowed_updates']=['callback_query']
        self.check('UNEXPECTED_STATE_RECORDED')
    def test_no_secret_url(self):
        for url in ('http://example.invalid/x','https://user:pass@example.invalid/x','https://example.invalid/x?q=secret','https://example.invalid:9999/x','https://example.invalid/x#','https://example.invalid/a\\b'):
            with self.subTest(url=url):
                self.expect['url']=url
                with self.assertRaises(Refusal):telegram(self.expect,self.receipt)
    def test_duplicates(self):
        self.expect['allowed_updates']=['message','message']
        with self.assertRaises(Refusal):telegram(self.expect,self.receipt)
    def test_custom_certificate(self):
        self.receipt['before']['has_custom_certificate']=True
        with self.assertRaises(Refusal):telegram(self.expect,self.receipt)
    def test_invalid_pending(self):
        self.receipt['before']['pending_update_count']=False
        with self.assertRaises(Refusal):telegram(self.expect,self.receipt)

if __name__=='__main__':unittest.main()
