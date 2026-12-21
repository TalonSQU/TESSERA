import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills/design-direction/scripts"
sys.path.insert(0, str(SCRIPTS))
from ui_catalog import Catalog
from ui_tool import build, doctor, theme_css
import design_contract
from ui_mcp import dispatch


class UIToolTests(unittest.TestCase):
    def setUp(self):
        self.root = ROOT / "skills/design-direction/assets/ui-workbench"
        self.catalog = Catalog(self.root / "catalog.json", self.root)

    def test_templates_build_verified_sources_without_writes(self):
        self.assertEqual(doctor(self.catalog)["components"], 6)
        for template in self.catalog.list_templates():
            with self.subTest(template=template["id"]):
                result = build(self.catalog, template["id"], "Screen", "src/Screen.tsx")
                self.assertFalse(result["writes"])
                self.assertIn("export function Screen", result["tsx"])
                self.assertTrue(all("export function" in f["content"] for f in result["files"]))
        with self.assertRaisesRegex(ValueError, "unknown template"):
            build(self.catalog, "missing", "Screen", "src/Screen.tsx")
        with self.assertRaises(ValueError):
            build(self.catalog, "search-results", "Screen", "../Screen.tsx")

    def test_cli_and_mcp_share_the_same_builder(self):
        command = [sys.executable, "-B", str(SCRIPTS / "ui_tool.py")]
        proc = subprocess.run(command + ["build", "metrics-overview", "--name", "Screen",
                                         "--target", "src/Screen.tsx"],
                              capture_output=True, text=True, check=True)
        expected = json.loads(proc.stdout)
        state = {}
        dispatch(self.catalog, {"jsonrpc": "2.0", "id": 1, "method": "initialize",
                                "params": {"protocolVersion": "2025-11-25", "capabilities": {},
                                           "clientInfo": {"name": "test", "version": "1"}}}, state)
        dispatch(self.catalog, {"jsonrpc": "2.0", "method": "notifications/initialized"}, state)
        response = dispatch(self.catalog, {"jsonrpc": "2.0", "id": 2, "method": "tools/call",
                            "params": {"name": "ui_build", "arguments": {
                                "id": "metrics-overview", "name": "Screen",
                                "target": "src/Screen.tsx"}}}, state)
        self.assertEqual(json.loads(response["result"]["content"][0]["text"]), expected)
        failed = subprocess.run(command + ["build", "missing", "--name", "Screen",
                                            "--target", "src/Screen.tsx"],
                                capture_output=True, text=True)
        self.assertEqual(failed.returncode, 2)
        self.assertIn("BLOCKED", failed.stderr)

    def test_invalid_templates_are_rejected(self):
        data = json.loads((self.root / "catalog.json").read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "catalog.json"
            for templates in ([data["templates"][0]] * 2,
                              [dict(data["templates"][0], items=[{"id": "missing"}])],
                              [{"id": "../bad"}]):
                path.write_text(json.dumps(dict(data, templates=templates)), encoding="utf-8")
                with self.assertRaises(ValueError):
                    Catalog(path, self.root)

    def test_custom_composition_requires_explicit_spec(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "spec.json"
            path.write_text('{"name":"Screen","name":"Other","target":"Screen.tsx","items":[]}',
                            encoding="utf-8")
            proc = subprocess.run([sys.executable, "-B", str(SCRIPTS / "ui_tool.py"),
                                   "compose", "--spec", str(path)], capture_output=True, text=True)
            self.assertEqual(proc.returncode, 2)

    def test_theme_tokens_match_component_variables(self):
        contract = design_contract.load(ROOT / "skills/design-direction/tests/fixtures/contract.json")
        css = theme_css(contract)
        for token in ("surface", "text", "accent", "on-accent", "border"):
            self.assertIn("--ui-" + token + ":", css)
        self.assertIn('[data-theme="dark"]', css)
        self.assertIn('[data-theme="light"]', css)
