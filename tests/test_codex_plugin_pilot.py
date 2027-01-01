"""Offline pilot packaging from an independently identified catalog archive."""
import hashlib
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import build_catalog_package as catalog
import build_codex_plugin_pilot as pilot


class PilotTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = pathlib.Path(temporary.name)
        source = self.root / "source"
        (source / "skills" / "example").mkdir(parents=True)
        for name, data in {"VERSION": b"0.0.14\n", "LICENSE": b"license\n",
                           "README.md": b"readme\n", "README.en.md": b"readme\n",
                           "skills/example/SKILL.md": b"---\nname: example\n---\n"}.items():
            (source / name).write_bytes(data)
        self.sha = "a" * 40
        self.archive = self.root / "catalog.zip"
        self.archive.write_bytes(catalog.package_bytes(source, "0.0.14", self.sha))
        self.digest = hashlib.sha256(self.archive.read_bytes()).hexdigest()
        self.output = self.root / "pilot"

    def build(self, **overrides):
        args = dict(archive=self.archive, version="0.0.14", source_commit=self.sha,
                    archive_sha256=self.digest, output=self.output)
        args.update(overrides)
        return pilot.build(**args)

    def test_build_isolated_marketplace_and_skill(self):
        result = self.build()
        marketplace = json.loads((self.output / ".agents/plugins/marketplace.json").read_text())
        self.assertEqual(marketplace["plugins"][0]["source"]["path"], "./plugins/tessera")
        manifest = json.loads((self.output / "plugins/tessera/.codex-plugin/plugin.json").read_text())
        self.assertEqual(manifest["skills"], "./skills/")
        self.assertEqual(manifest["version"], "0.0.14")
        self.assertTrue((self.output / "plugins/tessera/skills/example/SKILL.md").is_file())
        self.assertIn("eol=lf", (self.output / "plugins/tessera/.gitattributes").read_text())
        self.assertEqual(result["native_client"], "NOT_VERIFIED")

    def test_wrong_digest_or_commit_never_writes_output(self):
        for change in ({"archive_sha256": "b" * 64}, {"source_commit": "b" * 40}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.build(**change)
            self.assertFalse(self.output.exists())

    def test_existing_output_is_preserved(self):
        self.output.mkdir()
        marker = self.output / "local.txt"
        marker.write_text("keep", encoding="utf-8")
        with self.assertRaises(ValueError):
            self.build()
        self.assertEqual(marker.read_text(encoding="utf-8"), "keep")

    def compare(self):
        files, receipt = pilot.prepare(archive=self.archive, version="0.0.14",
                                       source_commit=self.sha, archive_sha256=self.digest)
        return pilot.compare_existing(self.output, files, receipt)

    def test_existing_comparison_preserves_local_changes(self):
        self.build()
        self.assertEqual(self.compare()["result"], "MATCH")
        marker = self.output / "plugins/tessera/skills/example/SKILL.md"
        marker.write_bytes(b"local edit")
        (self.output / "extra.txt").write_bytes(b"private")
        result = self.compare()
        self.assertEqual((result["result"], result["changed"], result["unexpected"]),
                         ("DIFFERENT", 1, 1))
        self.assertEqual(marker.read_bytes(), b"local edit")
        marker.unlink()
        self.assertEqual(self.compare()["missing"], 1)

    def test_existing_comparison_rejects_symlink(self):
        self.build()
        marker = self.output / "plugins/tessera/skills/example/SKILL.md"
        marker.unlink()
        try:
            marker.symlink_to(self.archive)
        except OSError:
            self.skipTest("symlinks unavailable")
        result = self.compare()
        self.assertEqual(result["invalid"], 1)
        self.assertEqual(result["result"], "DIFFERENT")

    def test_existing_comparison_rejects_redirected_ancestor(self):
        self.build()
        alias = self.root / "alias"
        try:
            alias.symlink_to(self.output, target_is_directory=True)
        except OSError:
            self.skipTest("symlinks unavailable")
        files, receipt = pilot.prepare(archive=self.archive, version="0.0.14",
                                       source_commit=self.sha, archive_sha256=self.digest)
        with self.assertRaisesRegex(ValueError, "PILOT_OUTPUT_INVALID"):
            pilot.compare_existing(alias / "plugins", files, receipt)

    def test_check_existing_cli_returns_difference_without_writing(self):
        self.build()
        (self.output / "extra.txt").write_bytes(b"keep")
        run = subprocess.run(
            [sys.executable, "-B", str(ROOT / "tools/build_codex_plugin_pilot.py"),
             "--archive", str(self.archive), "--version", "0.0.14",
             "--source-commit", self.sha, "--archive-sha256", self.digest,
             "--output", str(self.output), "--check-existing"], capture_output=True, text=True)
        self.assertEqual(run.returncode, 2)
        self.assertEqual(json.loads(run.stdout)["unexpected"], 1)
        self.assertEqual((self.output / "extra.txt").read_bytes(), b"keep")

    def test_cli_previews_without_creating_output(self):
        run = subprocess.run(
            [sys.executable, "-B", str(ROOT / "tools/build_codex_plugin_pilot.py"),
             "--archive", str(self.archive), "--version", "0.0.14",
             "--source-commit", self.sha, "--archive-sha256", self.digest,
             "--output", str(self.output)], capture_output=True, text=True, check=True,
        )
        self.assertEqual(json.loads(run.stdout)["mode"], "PREVIEW")
        self.assertFalse(self.output.exists())

    def test_cache_check_preserves_edits_and_rejects_extra_files(self):
        self.build()
        cache = self.root / "cache"
        shutil.copytree(self.output / "plugins/tessera", cache)
        command = [sys.executable, "-B", str(ROOT / "tools/build_codex_plugin_pilot.py"),
                   "--archive", str(self.archive), "--version", "0.0.14",
                   "--source-commit", self.sha, "--archive-sha256", self.digest,
                   "--check-cache", str(cache)]
        matched = subprocess.run(command, capture_output=True, text=True)
        self.assertEqual((matched.returncode, json.loads(matched.stdout)["result"]), (0, "MATCH"))
        marker = cache / "skills/example/SKILL.md"
        marker.write_bytes(b"local edit")
        (cache / "extra.txt").write_bytes(b"private")
        changed = subprocess.run(command, capture_output=True, text=True)
        result = json.loads(changed.stdout)
        self.assertEqual((changed.returncode, result["result"], result["changed"], result["unexpected"]),
                         (2, "DIFFERENT", 1, 1))
        self.assertEqual(marker.read_bytes(), b"local edit")
        self.assertNotIn("private", changed.stdout)

    def test_cache_check_rejects_hardlinks_and_missing_files(self):
        self.build()
        files, _ = pilot.prepare(archive=self.archive, version="0.0.14",
                                 source_commit=self.sha, archive_sha256=self.digest)
        cache = self.output / "plugins/tessera"
        marker = cache / "skills/example/SKILL.md"
        marker.unlink()
        self.assertEqual(pilot.compare_cache(cache, files)["missing"], 1)
        try:
            os.link(self.archive, marker)
        except OSError:
            self.skipTest("hard links unavailable")
        result = pilot.compare_cache(cache, files)
        self.assertEqual((result["result"], result["invalid"]), ("DIFFERENT", 1))

    def test_cache_cli_rejects_output_argument(self):
        run = subprocess.run(
            [sys.executable, "-B", str(ROOT / "tools/build_codex_plugin_pilot.py"),
             "--archive", str(self.archive), "--version", "0.0.14",
             "--source-commit", self.sha, "--archive-sha256", self.digest,
             "--check-cache", str(self.root / "cache"), "--output", str(self.output)],
            capture_output=True, text=True)
        self.assertEqual(run.returncode, 1)
        self.assertFalse(self.output.exists())

    def test_modified_archive_is_rejected(self):
        self.archive.write_bytes(self.archive.read_bytes() + b"changed")
        with self.assertRaisesRegex(ValueError, "PILOT_DIGEST_MISMATCH"):
            self.build()
        self.assertFalse(self.output.exists())

    def test_cli_preview_rejects_existing_output(self):
        self.output.mkdir()
        run = subprocess.run(
            [sys.executable, "-B", str(ROOT / "tools/build_codex_plugin_pilot.py"),
             "--archive", str(self.archive), "--version", "0.0.14",
             "--source-commit", self.sha, "--archive-sha256", self.digest,
             "--output", str(self.output)], capture_output=True, text=True,
        )
        self.assertNotEqual(run.returncode, 0)
        self.assertTrue(self.output.is_dir())


if __name__ == "__main__":
    unittest.main()
