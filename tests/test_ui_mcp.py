import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / "skills" / "design-direction" / "scripts"
sys.path.insert(0, str(SCRIPTS))
from ui_mcp import dispatch, serve


class FakeCatalog:
    def search(self, query, **kwargs):
        return [query]


def request(method, params=None, id=1):
    return {"jsonrpc": "2.0", "id": id, "method": method, "params": params or {}}


INIT = request("initialize", {"protocolVersion": "2025-11-25", "capabilities": {},
                              "clientInfo": {"name": "test", "version": "1"}})
INITIALIZED = {"jsonrpc": "2.0", "method": "notifications/initialized"}


class ProtocolTests(unittest.TestCase):
    def setUp(self):
        self.state = {}
        self.cat = FakeCatalog()

    def send(self, message):
        return dispatch(self.cat, message, self.state)

    def ready(self):
        self.send(INIT)
        self.send(INITIALIZED)

    def test_initialize_and_list(self):
        self.assertIn("error", self.send(request("tools/list")))
        response = self.send(INIT)
        self.assertEqual(response["result"]["protocolVersion"], "2025-11-25")
        self.assertIn("error", self.send(request("tools/list")))
        self.assertIsNone(self.send(INITIALIZED))
        self.assertEqual(len(self.send(request("tools/list"))["result"]["tools"]), 6)
        self.assertIn("error", self.send(INIT))
        self.assertIn("error", self.send(request("tools/list", {"cursor": "bad"})))

    def test_call_and_errors(self):
        self.ready()
        result = self.send(request("tools/call", {"name": "ui_search", "arguments": {"query": "button"}}))
        self.assertEqual(json.loads(result["result"]["content"][0]["text"]), ["button"])
        self.assertIn("error", self.send(request("tools/call", {"name": "ui_search", "arguments": {"extra": 1}})))
        self.assertEqual(self.send(request("unknown"))["error"]["code"], -32601)

    def test_client_request_metadata(self):
        self.ready()
        self.assertIn("tools", self.send(request("tools/list", {"_meta": {}}))["result"])
        reply = self.send(request("tools/call", {"name": "ui_search", "arguments": {"query": "button"}, "_meta": {}}))
        self.assertIn("content", reply["result"])
        self.assertIn("error", self.send(request("tools/list", {"_meta": "invalid"})))

    def test_stdio_notification_bad_json_and_oversize(self):
        inp = io.BytesIO(b'{"jsonrpc":"2.0","method":"notifications/initialized"}\n{bad\n' + b"x" * 64001)
        out = io.StringIO()
        serve(self.cat, inp, out)
        lines = [json.loads(line) for line in out.getvalue().splitlines()]
        self.assertEqual([x["error"]["code"] for x in lines], [-32700, -32600])

    def test_subprocess(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "button.tsx").write_bytes(b"button")
            entry = dict(id="button", name="Button", description="Action", stack="react",
                         tags=["action"], path="button.tsx", sha256=hashlib.sha256(b"button").hexdigest(),
                         license="MIT", source="local")
            catalog = root / "catalog.json"
            catalog.write_text(json.dumps({"schema_version": 1, "components": [entry]}), encoding="utf-8")
            messages = [INIT, INITIALIZED,
                        request("tools/call", {"name": "ui_get", "arguments": {"id": "button"}}, 2),
                        request("tools/call", {"name": "ui_get", "arguments": {"id": "missing"}}, 3)]
            proc = subprocess.run([sys.executable, str(SCRIPTS / "ui_mcp.py"), "--catalog", str(catalog),
                                   "--root", str(root)], input="".join(json.dumps(m) + "\n" for m in messages),
                                  capture_output=True, text=True, timeout=10)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            responses = [json.loads(line) for line in proc.stdout.splitlines()]
            self.assertEqual(len(responses), 3)
            self.assertEqual(json.loads(responses[1]["result"]["content"][0]["text"])["content"], "button")
            self.assertTrue(responses[2]["result"]["isError"])
