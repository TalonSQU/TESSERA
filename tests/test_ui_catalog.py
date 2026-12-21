import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "design-direction" / "scripts"))
from ui_catalog import Catalog, relative_path


class CatalogTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / "button.tsx").write_text("button", encoding="utf-8")
        self.entry = dict(id="button", name="Button", description="Action button",
                          stack="react", tags=["action"], path="button.tsx",
                          sha256=hashlib.sha256(b"button").hexdigest(), license="MIT", source="local")
        self.file = self.root / "catalog.json"

    def catalog(self, entries=None):
        self.file.write_text(json.dumps({"schema_version": 1, "components": entries or [self.entry]}), encoding="utf-8")
        return Catalog(self.file, self.root)

    def test_search_get_plan(self):
        cat = self.catalog()
        self.assertEqual(cat.search("action", "react")[0]["id"], "button")
        self.assertEqual(cat.search("action", "vue"), [])
        self.assertEqual(cat.get("button")["content"], "button")
        self.assertTrue(cat.plan("button", "src/Button.tsx", ["src/button.tsx"])["conflict"])
        self.assertFalse(cat.plan("button", "src/Button.tsx")["writes"])

    def test_search_word_boundaries_and_prefixes(self):
        cat = self.catalog([dict(self.entry, tags=["поиск", "фильтр"])])
        self.assertEqual(cat.search("для поиска")[0]["id"], "button")
        self.assertEqual(cat.search("ton"), [])
        self.assertEqual(cat.search("для и"), [])

    def test_path_validation(self):
        for path in ("../x", "/tmp/x", "C:/x", "a\\b", "a/../b", "a//b", "CON", "a."):
            with self.subTest(path=path), self.assertRaises(ValueError):
                relative_path(path)

    def test_hash_and_duplicates(self):
        cat = self.catalog()
        (self.root / "button.tsx").write_text("changed", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "hash"):
            cat.get("button")
        with self.assertRaises(ValueError):
            self.catalog([self.entry, self.entry])

    def test_symlink_escape(self):
        with tempfile.TemporaryDirectory() as external:
            target = Path(external) / "outside"
            target.write_bytes(b"button")
            link = self.root / "link"
            try:
                link.symlink_to(target)
            except OSError:
                self.skipTest("symlink permission unavailable")
            cat = self.catalog([dict(self.entry, path="link")])
            with self.assertRaisesRegex(ValueError, "outside"):
                cat.get("button")

    def test_limit_and_conflicts(self):
        cat = self.catalog()
        with self.assertRaises(ValueError):
            cat.search("button", limit=True)
        with self.assertRaises(ValueError):
            cat.plan("button", "../unsafe")
        with self.assertRaises(ValueError):
            cat.plan("button", "ok", ["../unsafe"])
