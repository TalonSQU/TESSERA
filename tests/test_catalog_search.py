import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import catalog_index as catalog


class CatalogSearchTests(unittest.TestCase):
    def test_purpose_descriptions_cover_natural_task_wording(self):
        cases = {
            "Review an existing service against its documented acceptance criteria": "project-audit",
            "Remove obsolete build outputs and temporary caches safely": "project-cleanup",
            "Compare user journeys between the old and migrated application": "flow-parity",
            "Найди устаревшие сборки и временные кеши проекта": "project-cleanup",
            "Разреши конфликт слияния веток перед проверкой PR": "repository-workflow",
            "Разработай визуальную концепцию интерфейса приложения": "design-direction",
        }
        for query, expected in cases.items():
            with self.subTest(query=query):
                matches = catalog.search_catalog(ROOT, query, 3)["matches"]
                self.assertIn(expected, [row["id"] for row in matches])

    def test_explicit_negative_clauses_do_not_rank_as_requested_work(self):
        cases = (
            ("audit project requirements; do not clean temporary files", "project-audit"),
            ("do not clean temporary files; audit project requirements", "project-audit"),
            ("проверь архитектуру проекта; не удаляй временные файлы", "project-audit"),
            ("не удаляй временные файлы; проверь архитектуру проекта", "project-audit"),
        )
        for query, expected in cases:
            with self.subTest(query=query):
                matches = catalog.search_catalog(ROOT, query, 3)["matches"]
                self.assertEqual(matches[0]["id"], expected)
                self.assertNotIn("project-cleanup", [row["id"] for row in matches])

    def test_only_negative_requests_have_no_matches(self):
        for query in ("do not clean temporary files", "don't publish a release or create a tag",
                      "не удаляй временные файлы", "не готовь релиз проекта"):
            with self.subTest(query=query):
                result = catalog.search_catalog(ROOT, query)
                self.assertEqual(result["matches"], [])
                self.assertFalse(result["installation_authorized"])

    def test_additive_and_without_phrases_remain_searchable(self):
        for query in ("not only audit project requirements", "не только аудит проекта",
                      "compose real photographs without replacing objects",
                      "audit project requirements; review architecture"):
            with self.subTest(query=query):
                result = catalog.search_catalog(ROOT, query, 3)
                self.assertTrue(result["matches"])
                self.assertFalse(result["installation_authorized"])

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

    def test_english_cleanup_query_uses_translation(self):
        result = catalog.search_catalog(ROOT, "safely remove generated temporary project files", 1)
        self.assertEqual([row["id"] for row in result["matches"]], ["project-cleanup"])

    def test_unrelated_english_query_does_not_match_one_translation_word(self):
        result = catalog.search_catalog(ROOT, "sourdough fermentation hydration ratios", 5)
        self.assertEqual(result["matches"], [])

    def test_unrelated_english_queries_do_not_match_incidental_prose(self):
        for query in ("what is the capital of France", "what is the weather tomorrow",
                      "when is sunrise", "write a python function to sort numbers"):
            with self.subTest(query=query):
                self.assertEqual(catalog.search_catalog(ROOT, query)["matches"], [])

    def test_english_git_workflow_beats_bootstrap(self):
        result = catalog.search_catalog(ROOT, "synchronize the git branch and review pull requests", 3)
        self.assertEqual(result["matches"][0]["id"], "repository-workflow")

    def test_english_product_foundation_finds_bootstrap(self):
        result = catalog.search_catalog(ROOT, "create the foundation for a new product", 3)
        self.assertEqual(result["matches"][0]["id"], "project-bootstrap")

    def test_english_plural_capabilities_and_repositories(self):
        result = catalog.search_catalog(ROOT, "discover reusable capabilities in repositories", 3)
        self.assertEqual(result["matches"][0]["id"], "capability-discovery")
        self.assertNotIn("in", result["matches"][0]["matched_terms"])
        for singular, plural in (("capability", "capabilities"), ("repository", "repositories")):
            self.assertGreater(catalog.search_word_match(singular, plural), 0)
            self.assertGreater(catalog.search_word_match(plural, singular), 0)

    def test_english_task_smoke_cases(self):
        cases = {
            "inventory disk storage caches old builds": "project-cleanup",
            "audit project requirements architecture risks": "project-audit",
            "prepare annotated release tags version": "microversion-release",
            "research sources citations": "deep-research",
        }
        for query, expected in cases.items():
            with self.subTest(query=query):
                self.assertEqual(catalog.search_catalog(ROOT, query, 1)["matches"][0]["id"], expected)

    def test_english_task_shortlist(self):
        cases = {
            "synchronize git branches and review a pull request": "repository-workflow",
            "prepare an annotated version tag and release": "microversion-release",
            "audit project architecture risks and acceptance criteria": "project-audit",
            "safely remove temporary files and stale build artifacts": "project-cleanup",
            "find reusable capabilities across repositories": "capability-discovery",
            "evaluate commercial readiness and marketing content": "commercial-readiness",
            "research primary sources and gather evidence": "deep-research",
            "develop a distinctive brand name and naming strategy": "naming-studio",
            "create the foundation for a new product": "project-bootstrap",
            "calculate customer value and return on investment": "customer-value-assessment",
            "define visual design direction and art style": "design-direction",
            "compare user flows and functional parity": "flow-parity",
            "operate GitHub Telegram Cloudflare integrations": "integration-operations",
            "prepare photo collage for printing": "photo-collage-print",
            "compose real photographs without replacing objects": "real-asset-composer",
        }
        for query, expected in cases.items():
            with self.subTest(query=query):
                matches = catalog.search_catalog(ROOT, query, 3)["matches"]
                self.assertIn(expected, [row["id"] for row in matches])

    def test_unrelated_queries_with_incidental_catalog_words(self):
        for query in (
            "how do I clean coffee stains from a carpet",
            "write a song about a new product",
            "what is the weather in Git City tomorrow",
            "give me a recipe for a photo cake",
            "explain the meaning of the word release in music",
            "как приготовить борщ из свеклы",
            "как удалить пятно с фотографии на одежде",
            "How can I clean a cast iron pan without rust?",
            "What does a release clause mean in a rental contract?",
            "Как проверить версию прошивки кофеварки?",
        ):
            with self.subTest(query=query):
                self.assertEqual(catalog.search_catalog(ROOT, query)["matches"], [])

    def test_task_paraphrases_rank_expected_skill_first(self):
        cases = {
            "check project architecture against acceptance evidence": "project-audit",
            "исследуй первоисточники и проверь доказательства": "deep-research",
            "подготовь безопасный план очистки проекта": "project-cleanup",
            "create a new product from requirements with a safe file plan": "project-bootstrap",
            "Identify obsolete build caches and disposable artifacts in a repository": "project-cleanup",
            "Crop and rotate a single photograph preserving original pixels": "real-asset-composer",
            "Create a minimal new application from requirements": "project-bootstrap",
            "Согласуй ветки Git и проверь состояние pull request": "repository-workflow",
        }
        for query, expected in cases.items():
            with self.subTest(query=query):
                matches = catalog.search_catalog(ROOT, query, 3)["matches"]
                self.assertTrue(matches)
                self.assertEqual(matches[0]["id"], expected)

    def test_commercial_growth_purposes_find_commercial_skill(self):
        for query in ("marketing content pipeline", "sales funnel analytics",
                      "revenue optimization scenarios", "business process automation"):
            with self.subTest(query=query):
                matches = catalog.search_catalog(ROOT, query, 3)["matches"]
                self.assertEqual(matches[0]["id"], "commercial-readiness")
        matches = catalog.search_catalog(ROOT, "проверь коммерческий контент и воронку продаж", 3)["matches"]
        self.assertEqual(matches[0]["id"], "commercial-readiness")

    def test_translation_is_optional_bounded_and_not_redirected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            folder = root / "skills" / "alpha" / "references"
            folder.mkdir(parents=True)
            path = folder / "SKILL.en.md"
            self.assertEqual(catalog.translation_terms(root, "skills/alpha"), ((), ()))
            path.write_bytes(b"temporary files")
            self.assertEqual(catalog.translation_terms(root, "skills/alpha"),
                             (("temporary", "files"), ("temporary", "files")))
            path.write_bytes(b"x" * 65537)
            with self.assertRaises(ValueError):
                catalog.translation_terms(root, "skills/alpha")
            path.unlink()
            target = root / "outside.md"
            target.write_bytes(b"private content")
            try:
                path.symlink_to(target)
            except OSError as exc:
                self.skipTest(f"symlink unavailable: {exc}")
            with self.assertRaises(ValueError):
                catalog.translation_terms(root, "skills/alpha")

    def test_translation_rejects_hardlinks(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            folder = root / "skills" / "alpha" / "references"
            folder.mkdir(parents=True)
            target = root / "outside.md"
            target.write_bytes(b"private content")
            try:
                os.link(target, folder / "SKILL.en.md")
            except OSError as exc:
                self.skipTest(f"hard links unavailable: {exc}")
            with self.assertRaises(ValueError):
                catalog.translation_terms(root, "skills/alpha")

    def test_english_exact_ids_keep_priority(self):
        with mock.patch.object(catalog, "translation_terms", side_effect=AssertionError("unexpected read")):
            for row in catalog.check_source(ROOT):
                with self.subTest(id=row["id"]):
                    self.assertEqual(catalog.search_catalog(ROOT, row["id"], 1)["matches"][0]["id"], row["id"])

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
