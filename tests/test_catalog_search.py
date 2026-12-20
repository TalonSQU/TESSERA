import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import catalog_index as catalog


class CatalogSearchTests(unittest.TestCase):
    def test_exact_id_and_pin(self):
        result = catalog.search_catalog(ROOT, "project-audit", 3)
        self.assertEqual(result["matches"][0]["id"], "project-audit")
        self.assertEqual(result["matches"][0]["ref"],
                         "refs/tags/project-audit/v" + result["matches"][0]["version"])

    def test_russian_task_and_limit(self):
        result = catalog.search_catalog(ROOT, "доказательный аудит проекта", 1)
        self.assertEqual([r["id"] for r in result["matches"]], ["project-audit"])

    def test_no_match_and_invalid_input(self):
        self.assertEqual(catalog.search_catalog(ROOT, "zzzzzzzz", 5)["matches"], [])
        self.assertEqual(catalog.search_catalog(ROOT, "сделай интерфейс приложения", 5)["matches"], [])
        self.assertEqual(catalog.search_catalog(ROOT, "обнови навыки", 5)["matches"], [])
        self.assertEqual(catalog.search_catalog(ROOT, "подготовь релиз проекта", 1)["matches"][0]["id"],
                         "microversion-release")
        for query, limit in [("", 5), ("x" * 257, 5), ("audit", 0), ("audit", 101)]:
            with self.subTest(query=query, limit=limit), self.assertRaises(ValueError):
                catalog.search_catalog(ROOT, query, limit)

    def test_cli_json_is_read_only(self):
        run = subprocess.run([sys.executable, "-B", str(ROOT / "tools/catalog_index.py"),
                              "search", "project-audit", "--limit", "1", "--json"],
                             capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(run.returncode, 0, run.stderr)
        result = json.loads(run.stdout)
        self.assertEqual(result["matches"][0]["id"], "project-audit")
        self.assertFalse(result["installation_authorized"])

    def test_curated_task_smoke_cases(self):
        cases = {
            "доказательный аудит проекта": "project-audit",
            "очистка временных файлов": "project-cleanup",
            "версии релиз теги": "microversion-release",
            "ветки Git CI": "repository-workflow",
            "исследование источников": "deep-research",
            "название продукта": "naming-studio",
        }
        for query, expected in cases.items():
            with self.subTest(query=query):
                self.assertEqual(catalog.search_catalog(ROOT, query, 1)["matches"][0]["id"], expected)

    def test_frontmatter_is_bounded_and_name_checked(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "SKILL.md"
            path.write_bytes("---\nname: alpha\ndescription: >-\n  Проверка проекта.\n---\n".encode()
                             + b"x" * 65500 + "я".encode())
            self.assertEqual(catalog.skill_description(path, "alpha"), "Проверка проекта.")
            with self.assertRaises(ValueError):
                catalog.skill_description(path, "beta")
            path.write_bytes(b"---\nname: alpha\ndescription: " + b"x" * 65536)
            with self.assertRaises(ValueError):
                catalog.skill_description(path, "alpha")


if __name__ == "__main__":
    unittest.main()
