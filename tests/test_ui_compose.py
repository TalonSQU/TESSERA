import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "design-direction" / "scripts"))
from ui_compose import compose, literal


class VerifiedCatalog:
    def get(self, id):
        if id == "search":
            return {"export_name": "SearchFilter", "binding": "string", "stack": "react", "sha256": "a" * 64}
        if id == "button":
            return {"export_name": "Button", "stack": "react", "sha256": "b" * 64}
        raise ValueError("unknown component")


class ComposeTests(unittest.TestCase):
    def setUp(self):
        self.cat = VerifiedCatalog()

    def test_composition(self):
        result = compose(self.cat, "Screen", "src/pages/Screen.tsx", [
            {"id": "search", "path": "src/components/Search.tsx", "state": "hello"},
            {"id": "button", "path": "src/components/Button.tsx", "props": {"disabled": True, "label": "Go"}}
        ])
        self.assertIn('import { SearchFilter as Component1 } from "../components/Search";', result["tsx"])
        self.assertTrue(result["tsx"].startswith('"use client";'))
        self.assertIn('useState("hello")', result["tsx"])
        self.assertIn("onChange={(value: string) => setValue1(value)}", result["tsx"])
        self.assertIn('disabled={true} label={"Go"}', result["tsx"])
        self.assertEqual(len(result["files"]), 2)

    def test_hostile_values_are_literals(self):
        payload = '</script>{alert("x")}'
        result = compose(self.cat, "Screen", "Screen.tsx", [
            {"id": "button", "path": "Button.tsx", "props": {"label": payload}}])
        self.assertNotIn("</script>", result["tsx"])
        self.assertIn("\\u003c", result["tsx"])

    def test_invalid_inputs(self):
        cases = [
            [{"id": "button", "path": "../bad.tsx"}],
            [{"id": "button", "path": "Screen.tsx"}],
            [{"id": "button", "path": "Button.tsx", "props": {"onClick": "evil"}}],
            [{"id": "button", "path": "Button.tsx", "props": {"dangerouslySetInnerHTML": "evil"}}],
            [{"id": "button", "path": "Button.tsx", "props": {"style": {}}}],
            [{"id": "button", "path": "Button.tsx", "state": "x"}],
            [{"id": "button", "path": "Button.tsx"}, {"id": "button", "path": "Other.tsx"}],
            [{"id": "button", "path": "Button.tsx"}, {"id": "search", "path": "button.tsx"}],
        ]
        for items in cases:
            with self.subTest(items=items), self.assertRaises(ValueError):
                compose(self.cat, "Screen", "Screen.tsx", items)
        for value in (float("nan"), float("inf"), 10**30):
            with self.assertRaises(ValueError):
                literal(value)

    def test_invalid_export_and_hash_failure(self):
        class Broken:
            def get(self, id):
                return {"export_name": "X} from 'evil'"}
        with self.assertRaises(ValueError):
            compose(Broken(), "Screen", "Screen.tsx", [{"id": "x", "path": "X.tsx"}])
        with self.assertRaises(ValueError):
            compose(self.cat, "Screen", "Screen.tsx", [{"id": "missing", "path": "X.tsx"}])
