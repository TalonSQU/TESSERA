import importlib.util
import json
import os
import shutil
import subprocess
import sys
import pathlib
import tempfile
import unittest

PATH = pathlib.Path(__file__).resolve().parents[1] / "tools" / "check_repository_version.py"
spec = importlib.util.spec_from_file_location("repo_version_check", PATH)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class RepositoryVersionTests(unittest.TestCase):
    def test_expected_work_microversions(self):
        cases = [
            ("0.0.0", "0.0.1"),
            ("0.0.98", "0.0.99"),
            ("0.0.99", "0.0.100"),
            ("0.0.100", "0.0.101"),
            ("0.99.99", "0.99.100"),
            ("1.0.99", "1.0.100"),
        ]
        for old, new in cases:
            with self.subTest(old=old):
                self.assertEqual(module.check_transition(old, new), [])

    def test_release_milestones(self):
        cases = [
            ("0.0.99", "0.1.0"),
            ("0.0.107", "0.1.0"),
            ("0.1.99", "0.2.0"),
            ("0.99.99", "1.0.0"),
            ("0.99.151", "1.0.0"),
            ("1.99.100", "2.0.0"),
        ]
        for old, new in cases:
            with self.subTest(old=old):
                self.assertEqual(module.check_transition(old, new), [])

    def test_rejects_skips_and_early_release(self):
        for old, new in [
            ("0.0.4", "0.0.6"),
            ("0.0.4", "0.1.0"),
            ("0.0.98", "0.1.0"),
            ("0.0.99", "0.1.1"),
            ("0.0.100", "0.0.100"),
            ("0.99.98", "1.0.0"),
        ]:
            with self.subTest(old=old, new=new):
                self.assertTrue(module.check_transition(old, new))

    def test_bootstrap_requires_first_microversion(self):
        self.assertEqual(module.check_transition(None, "0.0.1"), [])
        self.assertTrue(module.check_transition(None, "0.0.0"))
        self.assertTrue(module.check_transition(None, "0.1.0"))

    def test_invalid_version_strings(self):
        for value in ("", "0.0", "v0.0.1", "01.0.1", "0.100.1", "0.0.-1"):
            with self.subTest(value=value):
                self.assertTrue(module.check_transition("0.0.0", value))

    def test_changelog_both_languages_required(self):
        with tempfile.TemporaryDirectory() as folder:
            root = pathlib.Path(folder)
            (root / "CHANGELOG.md").write_text("## 0.0.1 — Изменения\n", encoding="utf-8")
            self.assertTrue(module.check_changelogs(root, "0.0.1"))
            (root / "CHANGELOG.en.md").write_text("## 0.0.1 — Updates\n", encoding="utf-8")
            self.assertEqual(module.check_changelogs(root, "0.0.1"), [])

    def test_commit_is_human_readable_russian(self):
        self.assertEqual(module.check_commit_title("Закреплена микроверсионность каталога"), [])
        self.assertTrue(module.check_commit_title("bump: 0.0.1"))
        self.assertTrue(module.check_commit_title("fix: updated"))


    def test_projection_cardinality_and_mismatch(self):
        expected = {"example": "0.1.0"}
        row = "| [Example](skills/example/README.md) | Detail | 0.1.0 — candidate |\n"
        clean = {"README.md": row, "README.en.md": row.replace("README.md", "README.en.md")}
        self.assertEqual(module.readme_projection_errors(expected, clean), [])
        self.assertEqual(module.readme_projection_errors(
            expected, {p: text.replace("\n", "\r\n") for p, text in clean.items()}), [])
        for bad, reason in [(row.replace("0.1.0", "0.0.99"), "PROJECTION_MISMATCH"),
                            ("", "PROJECTION_CARDINALITY"), (row + row, "PROJECTION_CARDINALITY"),
                            (row + row.replace("0.1.0", "invalid"), "PROJECTION_CARDINALITY"),
                            (row + row.replace("skills/example/", "skills/EXAMPLE/"), "PROJECTION_CARDINALITY")]:
            with self.subTest(reason=reason):
                result = module.readme_projection_errors(expected, {**clean, "README.md": bad})
                self.assertIn({"path": "README.md", "reason": reason}, result)
                self.assertEqual(module.readme_projection_errors(expected, clean), [])

    @unittest.skipUnless(shutil.which("git"), "native Git unavailable")
    def test_projection_cli_reads_index_not_worktree(self):
        # Disposable fixture, no global config, no credentials or network.
        if any(k.upper().startswith("GIT_") for k in os.environ):
            self.skipTest("inherited Git context requires separate trusted fixture runner")
        with tempfile.TemporaryDirectory() as folder:
            root = pathlib.Path(folder).resolve()
            home = root / "home"
            home.mkdir()
            repo = root / "repo"
            repo.mkdir()
            env = {k: v for k, v in os.environ.items()
                   if k.upper() in {"PATH", "SYSTEMROOT", "WINDIR", "TEMP", "TMP", "COMSPEC"}}
            # Git fixture setup may use isolation variables; the observer refuses
            # redirected index/config and receives only the ordinary test environment.
            git_env = {**env, "HOME": str(home), "USERPROFILE": str(home),
                       "XDG_CONFIG_HOME": str(home), "GIT_CONFIG_NOSYSTEM": "1",
                       "GIT_CONFIG_GLOBAL": os.devnull}
            def git(*args):
                return subprocess.check_output(["git", "-C", str(repo), *args], env=git_env, timeout=15)
            git("init", "-q")
            git("config", "core.autocrlf", "false")
            names = ["microversion-release", "project-audit", "project-cleanup", "repository-workflow"]
            skills = [{"id": n, "path": "skills/" + n, "version": "0.1.0",
                       "ref": "refs/tags/" + n + "/v0.1.0"} for n in names]
            (repo / "CATALOG.json").write_bytes(json.dumps(
                {"schema_version": 1, "repository": "TalonSQU/TESSERA", "skills": skills}).encode())
            def table(suffix):
                return "".join(f"| [Skill](skills/{n}/README{suffix}.md) | Detail | 0.1.0 — candidate |\n"
                               for n in names).encode("utf-8")
            (repo / "README.md").write_bytes(table("").replace(b"0.1.0", b"0.0.99", 1))
            (repo / "README.en.md").write_bytes(table(".en"))
            git("add", "CATALOG.json", "README.md", "README.en.md")
            (repo / "README.md").write_bytes(table(""))
            def observe():
                result = subprocess.run([sys.executable, "-B", str(PATH), "--root", str(repo),
                                         "--catalog-projections"], env=git_env, capture_output=True, timeout=30)
                return result.returncode, json.loads(result.stdout)
            before = git("ls-files", "--stage", "-z")
            code, report = observe()
            self.assertEqual(code, 1)
            self.assertEqual(report["problems"], [{"path": "README.md", "reason": "PROJECTION_MISMATCH"}])
            self.assertEqual(git("ls-files", "--stage", "-z"), before)
            git("add", "README.md")
            code, report = observe()
            self.assertEqual(code, 0)
            self.assertEqual(report["status"], "PASS")
            self.assertFalse(report["release_authorized"])


if __name__ == "__main__":
    unittest.main()
