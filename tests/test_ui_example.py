from pathlib import Path
import sys
import json
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills/design-direction/scripts"))
from ui_catalog import Catalog
from ui_compose import compose


class ExampleTests(unittest.TestCase):
    def test_installed_skill_serves_bundled_catalog_without_checkout(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "skills"
            install = subprocess.run(
                [sys.executable, "-B", str(ROOT / "tools/install_codex.py"),
                 "--target-root", str(target), "--skill", "design-direction", "--apply"],
                capture_output=True, text=True, check=False)
            self.assertEqual(install.returncode, 0, install.stderr)
            messages = [
                {"jsonrpc": "2.0", "id": 1, "method": "initialize",
                 "params": {"protocolVersion": "2025-11-25", "capabilities": {},
                            "clientInfo": {"name": "test", "version": "1"}}},
                {"jsonrpc": "2.0", "method": "notifications/initialized"},
                {"jsonrpc": "2.0", "id": 2, "method": "tools/call",
                 "params": {"name": "ui_get", "arguments": {"id": "search-filter"}}},
            ]
            process = subprocess.run(
                [sys.executable, "-B", str(target / "design-direction/scripts/ui_mcp.py")],
                input="".join(json.dumps(m) + "\n" for m in messages),
                cwd=tmp, capture_output=True, text=True, check=False)
            self.assertEqual(process.returncode, 0, process.stderr)
            responses = [json.loads(line) for line in process.stdout.splitlines()]
            component = json.loads(responses[1]["result"]["content"][0]["text"])
            self.assertIn("export function SearchFilter", component["content"])

    def test_examples_are_retrievable_and_plannable(self):
        root = ROOT / "skills/design-direction/assets/ui-workbench"
        catalog = Catalog(root / "catalog.json", root)
        self.assertEqual(len(catalog.entries), 3)
        self.assertEqual(catalog.search("поиск", "react")[0]["id"], "search-filter")
        for id in catalog.entries:
            with self.subTest(id=id):
                component = catalog.get(id)
                self.assertIn("export function", component["content"])
                plan = catalog.plan(id, f"src/{id}.tsx", [f"src/{id}.tsx"])
                self.assertTrue(plan["conflict"])
                self.assertFalse(plan["writes"])

    def test_compose_real_components(self):
        root = ROOT / "skills/design-direction/assets/ui-workbench"
        catalog = Catalog(root / "catalog.json", root)
        result = compose(catalog, "SearchPage", "src/SearchPage.tsx", [
            {"id": "search-filter", "path": "src/SearchFilter.tsx", "props": {"label": "Search"}, "state": ""},
            {"id": "empty-state", "path": "src/EmptyState.tsx", "props": {"title": "No results", "description": "Try another search."}},
        ])
        self.assertIn("SearchFilter as Component1", result["tsx"])
        self.assertEqual(len(result["files"]), 2)
