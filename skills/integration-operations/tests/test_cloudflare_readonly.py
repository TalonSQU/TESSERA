import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import copy
import io
import json
from email.message import Message
from pathlib import Path
import unittest
from urllib.error import HTTPError
from urllib.request import build_opener, HTTPSHandler, ProxyHandler
from urllib.response import addinfourl
import cloudflare_readonly as c
from telegram_readonly import NoRedirect
from readback import Refusal

TOKEN = 'x' * 32
NOW = '2026-12-14T08:03:00Z'
TARGET = '22222222-2222-2222-2222-222222222222'
VERSION = '44444444-4444-4444-4444-444444444444'
ROW = {'id': TARGET, 'created_on': '2026-12-14T08:02:00Z', 'source': 'api', 'strategy': 'percentage',
       'versions': [{'version_id': VERSION, 'percentage': 100}], 'author_email': 'private@example.invalid'}


def envelope(result):
    return {'success': True, 'errors': [], 'messages': [], 'result': result}


def listing(row):
    return {**envelope({'deployments': [copy.deepcopy(row)]}), 'result_info': {'page': 1, 'per_page': 1}}


class Response(io.BytesIO):
    def __init__(self, request, data, *, raw=None, status=200, url=None, headers=None):
        raw = json.dumps(data).encode() if raw is None else raw
        super().__init__(raw)
        self.status = status; self.url = url or request.full_url
        self.headers = Message()
        for k, v in (headers if headers is not None else [('Content-Type','application/json'),('Content-Length',str(len(raw)))]):
            self.headers[k] = v
    def geturl(self): return self.url


class Opener:
    def __init__(self, items): self.items = iter(items); self.requests = []
    def open(self, request, timeout):
        self.requests.append((request, timeout))
        item = next(self.items)
        if isinstance(item, Exception): raise item
        return Response(request, item)


class CloudflareTests(unittest.TestCase):
    def setUp(self):
        self.e = json.loads((Path(__file__).parent / 'cf-expect.json').read_text())
    def observe(self, rows):
        op = Opener(rows)
        return c.observe(self.e,TOKEN,opener=op,clock=lambda:NOW),op
    def test_exact(self):
        r,op=self.observe([listing(ROW),envelope(ROW),listing(ROW)])
        self.assertEqual(r['status'],'TARGET_STATE_RECORDED'); self.assertEqual(r['api_calls'],3)
        self.assertEqual([x.full_url for x,_ in op.requests],[c.endpoint(self.e['target']),c.endpoint(self.e['target'],TARGET),c.endpoint(self.e['target'])])
        for req, timeout in op.requests:
            self.assertEqual(req.get_method(),'GET');self.assertEqual(req.get_header('Authorization'),'Bearer '+TOKEN);self.assertEqual(timeout,10);self.assertIsNone(req.data)
        for key in ('write_authorized','retry_authorized','rollback_authorized','production_verified'):self.assertIs(r[key],False)
        for private in (TOKEN,ROW['author_email'],self.e['target']['account_id'],TARGET): self.assertNotIn(private,json.dumps(r))
        self.assertEqual(r['token_permissions'],'NOT_VERIFIED')
    def test_drift(self):
        r,_=self.observe([listing(ROW),envelope(ROW),listing(self.e['previous'])]);self.assertEqual(r['status'],'CONFLICTING_READBACK')
    def test_previous(self):
        p=self.e['previous'];r,_=self.observe([listing(p),envelope(p),listing(p)]);self.assertEqual(r['status'],'PREVIOUS_STATE_RECORDED_REVIEW')
    def test_wrong_detail_id(self):
        op=Opener([listing(ROW),envelope(self.e['previous'])]);
        with self.assertRaisesRegex(Refusal,'CF_READ_REFUSED'): c.observe(self.e,TOKEN,opener=op,clock=lambda:NOW)
        self.assertEqual(len(op.requests),2)
    def test_bad_target_before_network(self):
        self.e['target']['worker']='../other';op=Opener([])
        with self.assertRaises(Refusal): c.observe(self.e,TOKEN,opener=op,clock=lambda:NOW)
        self.assertEqual(op.requests,[])
    def test_stale_before_network(self):
        op=Opener([])
        with self.assertRaisesRegex(Refusal,'STALE_WINDOW'): c.observe(self.e,TOKEN,opener=op,clock=lambda:'2026-12-14T10:00:00Z')
        self.assertEqual(op.requests,[])
    def test_stale_mid_sequence(self):
        op=Opener([listing(ROW)]);clock=iter([NOW,NOW,NOW,'2026-12-14T10:00:00Z'])
        with self.assertRaisesRegex(Refusal,'STALE_WINDOW'):c.observe(self.e,TOKEN,opener=op,clock=lambda:next(clock))
        self.assertEqual(len(op.requests),1)
    def test_invalid_token_before_network(self):
        op=Opener([])
        with self.assertRaises(Refusal):c.observe(self.e,TOKEN+'\nheader',opener=op,clock=lambda:NOW)
        self.assertEqual(op.requests,[])
    def test_page(self):
        bad=listing(ROW);bad['result_info']['page']=2
        for value in (bad,envelope({'deployments':[]}),envelope({'deployments':[ROW,ROW]})):
            with self.assertRaises(Refusal):c.call(Opener([value]),TOKEN,self.e['target'])
    def test_optional_pagination(self):
        self.assertEqual(c.call(Opener([envelope({'deployments':[ROW]})]),TOKEN,self.e['target'])['id'],TARGET)
    def test_envelope(self):
        for value in ({'success':False,'errors':[],'result':{}},{'success':True,'errors':[{'message':TOKEN}],'result':{}}, {'success':True,'result':{}}):
            with self.assertRaisesRegex(Refusal,'^CF_READ_REFUSED$'):c.call(Opener([value]),TOKEN,self.e['target'])
    def test_future_deployment(self):
        op=Opener([listing({**ROW,'created_on':'2026-12-14T08:04:00Z'})]);
        with self.assertRaisesRegex(Refusal,'FUTURE_DEPLOYMENT'):c.observe(self.e,TOKEN,opener=op,clock=lambda:NOW)
        self.assertEqual(len(op.requests),1)
    def test_split(self):
        bad=copy.deepcopy(ROW);bad['versions'].append({'version_id':VERSION,'percentage':0})
        with self.assertRaises(Refusal):c.call(Opener([listing(bad)]),TOKEN,self.e['target'])
    def test_redirect(self):
        calls=[]
        class FixtureHTTPS(HTTPSHandler):
            def https_open(self, request):
                calls.append(request.full_url); headers=Message();headers['Location']='https://example.invalid/leak'
                response=addinfourl(io.BytesIO(b'private'),headers,request.full_url,302);response.msg='Found';return response
        op=build_opener(ProxyHandler({}),FixtureHTTPS(),NoRedirect())
        with self.assertRaisesRegex(Refusal,'CF_READ_REFUSED'):c.call(op,TOKEN,self.e['target'])
        self.assertEqual(len(calls),1)
    def test_transport_response_controls(self):
        cases=[{'status':302},{'url':'https://example.invalid/'},{'raw':b'{"success":true,"success":true}'},{'raw':b'x'*(c.LIMIT+1)},{'headers':[('Content-Type','text/html')]},{'headers':[('Content-Type','application/json'),('Content-Encoding','gzip')]},{'headers':[('Content-Type','application/json'),('Content-Length','1')]}]
        for case in cases:
            class Bad:
                def open(self, req, timeout):return Response(req,listing(ROW),**case)
            with self.assertRaisesRegex(Refusal,'CF_READ_REFUSED'):c.call(Bad(),TOKEN,self.e['target'])
    def test_http_failure_no_retry(self):
        body=io.BytesIO(b'private');op=Opener([HTTPError(c.endpoint(self.e['target']),429,TOKEN,{},body)])
        with self.assertRaisesRegex(Refusal,'^CF_HTTP_REFUSED$'):c.observe(self.e,TOKEN,opener=op,clock=lambda:NOW)
        self.assertTrue(body.closed);self.assertEqual(len(op.requests),1)
    def test_exception_no_leak(self):
        with self.assertRaisesRegex(Refusal,'^CF_READ_REFUSED$'):c.call(Opener([RuntimeError(TOKEN)]),TOKEN,self.e['target'])

if __name__ == '__main__':unittest.main()
