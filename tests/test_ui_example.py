from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills/design-direction/scripts"))
from ui_catalog import Catalog
from ui_compose import compose


class ExampleTests(unittest.TestCase):
    def test_examples_are_retrievable_and_plannable(self):
        root = ROOT / "docs/examples/ui-workbench"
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
        root = ROOT / "docs/examples/ui-workbench"
        catalog = Catalog(root / "catalog.json", root)
        result = compose(catalog, "SearchPage", "src/SearchPage.tsx", [
            {"id": "search-filter", "path": "src/SearchFilter.tsx", "props": {"label": "Search"}, "state": ""},
            {"id": "empty-state", "path": "src/EmptyState.tsx", "props": {"title": "No results", "description": "Try another search."}},
        ])
        self.assertIn("SearchFilter as Component1", result["tsx"])
        self.assertEqual(len(result["files"]), 2)
