import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import copy
import io
import json
from email.message import Message
from pathlib import Path
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
import telegram_readonly as t
from readback import Refusal

ROOT = Path(__file__).parent
TOKEN = '123:' + 'x'*32
TIME = '2026-12-14T08:03:00Z'
ME = {'id': 123, 'is_bot': True, 'first_name': 'PRIVATE_SAMPLE'}
HOOK = {'url':'https://example.invalid/webhook','has_custom_certificate':False,
        'pending_update_count':0,'allowed_updates':['message'],'max_connections':1,
        'ip_address':'PRIVATE_SAMPLE'}

class Response(io.BytesIO):
    def __init__(self, request, result, *, raw=None, status=200, headers=None, url=None):
        data = json.dumps({'ok':True,'result':result}).encode() if raw is None else raw
        super().__init__(data); self.status = status; self.url = url or request.full_url
        self.headers = Message()
        for k,v in (headers if headers is not None else [('Content-Type','application/json'),('Content-Length',str(len(data)))]):
            self.headers[k] = v
    def geturl(self): return self.url

class Opener:
    def __init__(self, rows): self.rows = iter(rows); self.requests = []
    def open(self, request, timeout):
        self.requests.append((request,timeout))
        row = next(self.rows)
        if isinstance(row, Exception): raise row
        return Response(request, row)

class ReadOnlyTests(unittest.TestCase):
    def setUp(self): self.expect = json.loads((ROOT/'tg-expect.json').read_text())
    def run_observe(self, rows, **kw):
        op = Opener(rows)
        return t.observe(self.expect, TOKEN, opener=op, clock=lambda:TIME, **kw), op
    def test_roundtrip(self):
        result, op = self.run_observe([ME,HOOK,ME,HOOK])
        self.assertEqual(result['status'],'TARGET_STATE_RECORDED')
        self.assertEqual(result['api_calls'],4)
        for (request,timeout), method in zip(op.requests, ['getMe','getWebhookInfo']*2):
            self.assertEqual(request.full_url,'https://api.telegram.org/bot'+TOKEN+'/'+method)
            self.assertEqual(request.get_method(),'POST'); self.assertEqual(request.data,b'{}'); self.assertEqual(timeout,10)
        for value in (TOKEN,HOOK['url'],'PRIVATE_SAMPLE'):
            self.assertNotIn(value,json.dumps(result))
        for key in ('write_authorized','retry_authorized','rollback_authorized','production_verified','secret_verified'):
            self.assertIs(result[key],False)
        self.assertEqual(result['real_delivery'],'NOT_VERIFIED')
    def test_wrong_token_id_before_network(self):
        op=Opener([])
        with self.assertRaisesRegex(Refusal,'TOKEN_TARGET_MISMATCH'):
            t.observe(self.expect,'124:'+ 'x'*32,opener=op,clock=lambda:TIME)
        self.assertEqual(op.requests,[])
    def test_stale_before_network(self):
        op=Opener([])
        with self.assertRaisesRegex(Refusal,'STALE_WINDOW'):
            t.observe(self.expect,TOKEN,opener=op,clock=lambda:'2026-12-14T10:00:00Z')
        self.assertEqual(op.requests,[])
    def test_wrong_bot_stops(self):
        op=Opener([{**ME,'id':124}])
        with self.assertRaisesRegex(Refusal,'BOT_ID_MISMATCH'):
            t.observe(self.expect,TOKEN,opener=op,clock=lambda:TIME)
        self.assertEqual(len(op.requests),1)
    def test_expired_after_identity_stops(self):
        clock = iter([TIME, TIME, '2026-12-14T10:00:00Z'])
        op=Opener([ME])
        with self.assertRaisesRegex(Refusal,'STALE_WINDOW'):
            t.observe(self.expect,TOKEN,opener=op,clock=lambda:next(clock))
        self.assertEqual(len(op.requests),1)
    def test_redirect_opener_integration(self):
        from urllib.request import build_opener, HTTPSHandler, ProxyHandler
        from urllib.response import addinfourl
        calls=[]
        body=io.BytesIO(b'private')
        class FixtureHTTPS(HTTPSHandler):
            def https_open(self, request):
                calls.append(request.full_url)
                headers=Message();headers['Location']='https://example.invalid/leak'
                result=addinfourl(body, headers, request.full_url, 302)
                result.msg='Found'
                return result
        # All HTTPS responses are supplied by fixture; never a real connection.
        opener=build_opener(ProxyHandler({}),FixtureHTTPS(),t.NoRedirect())
        with self.assertRaisesRegex(Refusal,'TELEGRAM_READ_REFUSED'):
            t.call(opener,TOKEN,'getMe')
        self.assertEqual(len(calls),1)
        self.assertTrue(body.closed)
    def test_drift(self):
        result,_=self.run_observe([ME,HOOK,ME,{**HOOK,'max_connections':2}])
        self.assertEqual(result['status'],'CONFLICTING_READBACK')
    def test_error_history(self):
        result,_=self.run_observe([ME,HOOK,ME,{**HOOK,'last_error_date':1,'last_error_message':'PRIVATE_SAMPLE'}])
        self.assertEqual(result['status'],'ERROR_HISTORY_REVIEW')
    def test_error_message_without_timestamp_refused(self):
        op=Opener([ME,{**HOOK,'last_error_message':'PRIVATE_SAMPLE'}])
        with self.assertRaisesRegex(Refusal,'ERROR_METADATA_INCOMPLETE'):
            t.observe(self.expect,TOKEN,opener=op,clock=lambda:TIME)
        self.assertEqual(len(op.requests),2)
    def test_pending_counts_not_delivery_proof(self):
        result,_=self.run_observe([ME,{**HOOK,'pending_update_count':4},ME,HOOK])
        self.assertEqual((result['pending_before'],result['pending_after']),(4,0))
        self.assertEqual(result['real_delivery'],'NOT_VERIFIED')
    def test_absent(self):
        absent={'url':'','has_custom_certificate':False,'pending_update_count':0}
        result,_=self.run_observe([ME,absent,ME,absent])
        self.assertEqual(result['status'],'PREVIOUS_STATE_RECORDED_REVIEW')
    def test_exception_no_leak_no_retry(self):
        op=Opener([RuntimeError(TOKEN)])
        with self.assertRaisesRegex(Refusal,'^TELEGRAM_READ_REFUSED$'):
            t.observe(self.expect,TOKEN,opener=op,clock=lambda:TIME)
        self.assertEqual(len(op.requests),1)
    def test_allowlist(self):
        op=Opener([])
        for method in ('setWebhook','deleteWebhook','sendMessage','getUpdates','getMe/other'):
            with self.assertRaisesRegex(Refusal,'READ_ONLY_METHOD_REQUIRED'): t.call(op,TOKEN,method)
        self.assertEqual(op.requests,[])
    def test_redirect_handler(self):
        with self.assertRaisesRegex(Refusal,'REDIRECT_REFUSED'):
            t.NoRedirect().redirect_request(None,io.BytesIO(),302,'',{},'https://example.invalid/')
    def test_invalid_token_path_refused(self):
        op=Opener([])
        for token in ('123:'+ 'x'*32 + '/sendMessage', '123:'+ 'x'*32+'?foo', None):
            with self.assertRaisesRegex(Refusal,'TOKEN_FORMAT'):t.call(op,token,'getMe')
        self.assertEqual(op.requests,[])
    def test_redirect_closes_response(self):
        body=io.BytesIO(b'private')
        with self.assertRaises(Refusal):
            t.NoRedirect().redirect_request(None,body,302,'',{},'https://example.invalid/')
        self.assertTrue(body.closed)
    def test_tls_logging_refused(self):
        with patch.dict(t.os.environ,{'SSLKEYLOGFILE':'private'}):
            with self.assertRaisesRegex(Refusal,'TLS_KEY_LOGGING_REFUSED'):t.trusted_opener()
    def test_response_controls(self):
        cases=[{'status':302},{'url':'https://example.invalid/'}, {'raw':b'{"ok":true,"ok":true,"result":{}}'},
               {'raw':b'{"ok":false,"result":{}}'}, {'raw':b'\xff'}, {'raw':b'x'*(t.LIMIT+1)},
               {'headers':[('Content-Type','text/html')]},
               {'headers':[('Content-Type','application/json'),('Content-Encoding','gzip')]},
               {'headers':[('Content-Type','application/json'),('Content-Length','1')]},
               {'headers':[('Content-Type','application/json'),('Content-Length','10'),('Content-Length','10')]}]
        for case in cases:
            with self.subTest(case=list(case)):
                class Bad:
                    def open(self,request,timeout):return Response(request,ME,**case)
                with self.assertRaisesRegex(Refusal,'TELEGRAM_READ_REFUSED'):t.call(Bad(),TOKEN,'getMe')
    def test_http_error_closes(self):
        stream=io.BytesIO(b'private'); err=HTTPError('https://api.telegram.org/bot'+TOKEN,429,TOKEN,{},stream)
        with self.assertRaisesRegex(Refusal,'^TELEGRAM_HTTP_REFUSED$'):t.call(Opener([err]),TOKEN,'getMe')
        self.assertTrue(stream.closed)
    def test_invalid_expect_preflight(self):
        self.expect['mode']='unknown'; op=Opener([])
        with self.assertRaises(Refusal):t.observe(self.expect,TOKEN,opener=op,clock=lambda:TIME)
        self.assertEqual(op.requests,[])

if __name__ == '__main__': unittest.main()
