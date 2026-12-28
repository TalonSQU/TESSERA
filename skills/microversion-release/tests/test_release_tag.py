import json
import os
import pathlib
import shutil
import sys
import subprocess
import tempfile
import unittest
from unittest import mock

PATH = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "release_tag.py"
# A test must exercise this checkout, not an unrelated installed/cached module.
cached = sys.modules.get("release_tag")
if cached is not None and pathlib.Path(getattr(cached, "__file__", "") or ".").resolve() != PATH:
    raise RuntimeError("Unexpected cached test module")
sys.path.insert(0, str(PATH.parent))
try:
    import release_tag as module
finally:
    sys.path.pop(0)
if pathlib.Path(module.__file__).resolve() != PATH:
    raise RuntimeError("Unexpected test module origin")


def context_cli_fixture_env():
    # Keep child output independent of the host's legacy Windows code page.
    env = {key: value for key in ("PATH", "SystemRoot", "WINDIR",
            "COMSPEC", "PATHEXT", "TEMP", "TMP", "TMPDIR", "LANG", "LC_ALL",
            "LC_CTYPE", "TZ") if (value := os.getenv(key)) is not None}
    env.update(PYTHONUTF8="1", PYTHONIOENCODING="utf-8")
    return env


def fixture_git_executable():
    found = shutil.which("git")
    if not found:
        raise RuntimeError("FIXTURE_GIT_EXECUTABLE_MISSING")
    return str(pathlib.Path(found).resolve(strict=True))


def require_fixture_context():
    # Kept as a testable preflight for production calls: fixture commands may
    # opt in explicitly to the local-only child environment below.
    blockers = module.blocking_context_names(isolate_indexed_config=True)
    if blockers:
        raise RuntimeError("FIXTURE_GIT_CONTEXT_UNSAFE")


class FixtureContextTests(unittest.TestCase):

    def test_context_cli_fixture_uses_utf8_without_inheriting_python_settings(self):
        with mock.patch.object(os, "environ", {"PYTHONUTF8": "0", "PYTHONIOENCODING": "cp1251"}):
            env = context_cli_fixture_env()
        self.assertEqual(env["PYTHONUTF8"], "1")
        self.assertEqual(env["PYTHONIOENCODING"], "utf-8")

    def test_context_cli_fixture_only_required_values(self):
        with mock.patch.object(os, "environ", {"TESSERA_PRIVATE_FIXTURE": "synthetic",
                                           "GIT_CONFIG_COUNT": "synthetic",
                                           "SSH_AUTH_SOCK": "synthetic"}):
            env = context_cli_fixture_env()
            for name in ("TESSERA_PRIVATE_FIXTURE", "GIT_CONFIG_COUNT", "SSH_AUTH_SOCK"):
                self.assertNotIn(name, env)

    def test_inherited_context_refuses_before_mutation(self):
        for name in ("GIT_DIR", "GIT_WORK_TREE", "GIT_CONFIG_COUNT", "GIT_CONFIG_KEY_0"):
            with self.subTest(name=name), mock.patch.object(os, 'environ', {name: "fixture"}), \
                    mock.patch.object(subprocess, "run") as git:
                with self.assertRaisesRegex(module.TagError, "GIT_CONTEXT_UNSAFE"):
                    module.child_environment(isolate_indexed_config=True)
                git.assert_not_called()


    def test_context_cli_isolates_credential_and_network_overrides(self):
        env = context_cli_fixture_env()
        env.update({
            "GIT_CONFIG_COUNT": "2",
            "GIT_CONFIG_KEY_0": "credential.helper",
            "GIT_CONFIG_VALUE_0": "SYNTHETIC_PRIVATE_HELPER",
            "GIT_CONFIG_KEY_1": "url.https://example.invalid/.insteadOf",
            "GIT_CONFIG_VALUE_1": "https://synthetic.invalid/",
        })
        proc = subprocess.run([sys.executable, "-B", str(PATH), "context",
                               "--isolate-indexed-config-for-local-only"],
                              env=env, capture_output=True, encoding="utf-8", check=False, timeout=15)
        output = proc.stdout + proc.stderr
        self.assertEqual(proc.returncode, 0)
        self.assertFalse(any(value in output for value in (
            "SYNTHETIC_PRIVATE_HELPER", "synthetic.invalid", "credential.helper")),
            "context output must redact indexed configuration details")
        report = json.loads(proc.stdout)
        self.assertEqual(report["context_status"], "GIT_CONFIG_ISOLATED_FOR_LOCAL_ONLY")
        self.assertEqual(report["isolated_config_categories"], {"credential": 1, "network": 1})
        self.assertEqual(report["git_execution"], "NOT_EXECUTED")
        self.assertEqual(report["release_readiness"], "NOT_VERIFIED")


    def test_create_requires_explicit_opt_in_before_isolating_indexed_overrides(self):
        with tempfile.TemporaryDirectory() as root:
            repo = pathlib.Path(root) / "repo"
            repo.mkdir()
            fixture_env = context_cli_fixture_env()
            fixture_env.update({"HOME": root, "USERPROFILE": root,
                                "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
                                "GIT_ALLOW_PROTOCOL": "", "GIT_NO_LAZY_FETCH": "1",
                                "GIT_TERMINAL_PROMPT": "0"})

            def fixture_git(*args):
                return subprocess.run(["git", "-C", str(repo), *args], env=fixture_env,
                                      capture_output=True, text=True, check=True, timeout=15)

            fixture_git("init", "-q")
            fixture_git("config", "user.name", "TESSERA Fixture")
            fixture_git("config", "user.email", "fixture@example.invalid")
            (repo / "README.md").write_text("# disposable fixture\n", encoding="utf-8")
            fixture_git("add", "README.md")
            fixture_git("commit", "-qm", "fixture")
            env = context_cli_fixture_env()
            env.update({"HOME": root, "USERPROFILE": root,
                        "GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "credential.helper",
                        "GIT_CONFIG_VALUE_0": "SYNTHETIC_PRIVATE_HELPER"})

            result = subprocess.run([sys.executable, "-B", str(PATH), "create", "0.1.0",
                                     "--repo", str(repo), "--message", "Релиз — disposable test",
                                     "--git-executable", fixture_git_executable()],
                                    env=env, capture_output=True, encoding="utf-8", check=False, timeout=20)
            self.assertEqual(result.returncode, 1)
            self.assertIn("GIT_CONFIG_ISOLATION_REQUIRES_OPT_IN", result.stderr)
            self.assertEqual(fixture_git("tag", "--list").stdout.strip(), "")


    def test_create_requires_an_explicit_git_executable(self):
        with tempfile.TemporaryDirectory() as root:
            repo = pathlib.Path(root) / "repo"
            repo.mkdir()
            fixture_env = context_cli_fixture_env()
            fixture_env.update({"HOME": root, "USERPROFILE": root,
                                "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
                                "GIT_ALLOW_PROTOCOL": "", "GIT_NO_LAZY_FETCH": "1",
                                "GIT_TERMINAL_PROMPT": "0"})

            def fixture_git(*args):
                return subprocess.run(["git", "-C", str(repo), *args], env=fixture_env,
                                      capture_output=True, text=True, check=True, timeout=15)

            fixture_git("init", "-q")
            fixture_git("config", "user.name", "TESSERA Fixture")
            fixture_git("config", "user.email", "fixture@example.invalid")
            (repo / "README.md").write_text("# disposable fixture\n", encoding="utf-8")
            fixture_git("add", "README.md")
            fixture_git("commit", "-qm", "fixture")
            env = context_cli_fixture_env()
            env.update({"HOME": root, "USERPROFILE": root})
            result = subprocess.run([sys.executable, "-B", str(PATH), "create", "0.1.0",
                                     "--repo", str(repo), "--message", "Релиз — disposable test"],
                                    env=env, capture_output=True, encoding="utf-8",
                                    check=False, timeout=20)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("--git-executable", result.stderr)
            self.assertEqual(fixture_git("tag", "--list").stdout.strip(), "")


    def test_create_and_verify_local_tag_with_indexed_overrides(self):
        with tempfile.TemporaryDirectory() as root:
            repo = pathlib.Path(root) / "repo"
            repo.mkdir()
            fixture_env = context_cli_fixture_env()
            fixture_env.update({
                "HOME": root,
                "USERPROFILE": root,
                "GIT_CONFIG_NOSYSTEM": "1",
                "GIT_CONFIG_GLOBAL": os.devnull,
                "GIT_ALLOW_PROTOCOL": "",
                "GIT_NO_LAZY_FETCH": "1",
                "GIT_TERMINAL_PROMPT": "0",
            })

            def fixture_git(*args):
                return subprocess.run(["git", "-C", str(repo), *args], env=fixture_env,
                                      capture_output=True, text=True, check=True, timeout=15)

            fixture_git("init", "-q")
            fixture_git("config", "user.name", "TESSERA Fixture")
            fixture_git("config", "user.email", "fixture@example.invalid")
            fixture_git("config", "tag.gpgsign", "false")
            (repo / "README.md").write_text("# disposable fixture\n", encoding="utf-8")
            fixture_git("add", "README.md")
            fixture_git("commit", "-qm", "fixture")

            env = context_cli_fixture_env()
            env.update({
                "HOME": root,
                "USERPROFILE": root,
                # Exercise a legacy Windows console even when this test runs
                # under a UTF-8 terminal.
                "PYTHONIOENCODING": "cp1252:strict",
                "GIT_CONFIG_COUNT": "2",
                "GIT_CONFIG_KEY_0": "credential.helper",
                "GIT_CONFIG_VALUE_0": "SYNTHETIC_PRIVATE_HELPER",
                "GIT_CONFIG_KEY_1": "url.https://example.invalid/.insteadOf",
                "GIT_CONFIG_VALUE_1": "https://synthetic.invalid/",
            })
            create = subprocess.run([sys.executable, "-B", str(PATH), "create", "0.1.0",
                                     "--repo", str(repo), "--message", "Релиз — disposable test",
                                     "--isolate-indexed-config-for-local-only",
                                     "--git-executable", fixture_git_executable()],
                                    env=env, capture_output=True, encoding="utf-8", check=False, timeout=20)
            self.assertEqual(create.returncode, 0, "local tag creation should use the isolated Git child environment: " + create.stderr)
            self.assertIn("PASS:", create.stdout)
            verify = subprocess.run([sys.executable, "-B", str(PATH), "verify", "0.1.0", "--repo", str(repo),
                                     "--isolate-indexed-config-for-local-only",
                                     "--git-executable", fixture_git_executable()],
                                    env=env, capture_output=True, encoding="utf-8", check=False, timeout=20)
            self.assertEqual(verify.returncode, 0, "local tag verification should use the isolated Git child environment")
            self.assertEqual(fixture_git("cat-file", "-t", "refs/tags/v0.1.0").stdout.strip(), "tag")
            self.assertEqual(fixture_git("remote").stdout.strip(), "")

    def test_unsafe_and_malformed_indexed_contexts_stay_blocked(self):
        cases = (
            ("core", {"GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "core.hooksPath",
                      "GIT_CONFIG_VALUE_0": "SYNTHETIC_PRIVATE_VALUE"}),
            ("protocol", {"GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "protocol.ext.allow",
                          "GIT_CONFIG_VALUE_0": "SYNTHETIC_PRIVATE_VALUE"}),
            ("missing_pair", {"GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "credential.helper"}),
            ("malformed_count", {"GIT_CONFIG_COUNT": "synthetic private marker"}),
            ("unindexed_parameters", {"GIT_CONFIG_PARAMETERS": "SYNTHETIC_PRIVATE_VALUE"}),
        )
        for label, overrides in cases:
            with self.subTest(case=label):
                env = context_cli_fixture_env()
                env.update(overrides)
                proc = subprocess.run([sys.executable, "-B", str(PATH), "context"],
                                      env=env, capture_output=True, encoding="utf-8", check=False, timeout=15)
                output = proc.stdout + proc.stderr
                self.assertEqual(proc.returncode, 1)
                self.assertFalse(any(value in output for value in (
                    "SYNTHETIC_PRIVATE_VALUE", "synthetic private marker", "core.hooksPath",
                    "protocol.ext.allow", "credential.helper")),
                    "unsafe context diagnostics must not disclose configuration contents")
                report = json.loads(proc.stdout)
                self.assertEqual(report["context_status"], "GIT_CONTEXT_UNSAFE")
                self.assertEqual(report["git_execution"], "NOT_EXECUTED")
                self.assertEqual(report["release_readiness"], "NOT_VERIFIED")

    def test_indexed_parser_rejects_case_alias_duplicates_without_reading_values(self):
        class ValuesUnread(dict):
            def get(self, key, default=None):
                if "VALUE_" in key.upper():
                    raise AssertionError("indexed configuration values must never be read")
                return super().get(key, default)

        duplicate = ValuesUnread({
            "GIT_CONFIG_COUNT": "1",
            "git_config_key_0": "core.hooksPath",
            "GIT_CONFIG_KEY_0": "credential.helper",
            "GIT_CONFIG_VALUE_0": "SYNTHETIC_PRIVATE_VALUE",
        })
        result = module.indexed_config_overrides(duplicate)
        self.assertFalse(result["isolatable"])

class ReleaseTagTests(unittest.TestCase):
    def test_import_origin(self):
        self.assertEqual(pathlib.Path(module.__file__).resolve(), PATH)

    def setUp(self):
        self.git_executable_path = fixture_git_executable()
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.repo = pathlib.Path(self.tmp.name)
        self.cmd("init", "-q")
        self.cmd("config", "user.name", "Test User")
        self.cmd("config", "user.email", "example@example.invalid")
        (self.repo / "README.md").write_text("# Test\n", encoding="utf-8")
        self.cmd("add", "README.md")
        self.cmd("commit", "-qm", "Добавлен проверочный репозиторий")

    def cmd(self, *args):
        return subprocess.run([self.git_executable_path, "-C", str(self.repo), *args],
                              env=module.child_environment(isolate_indexed_config=True),
                              check=True, capture_output=True, text=True).stdout.strip()

    def fixture_git(self, repo, *args, **kwargs):
        kwargs.setdefault("isolate_indexed_config", True)
        kwargs.setdefault("git_executable_path", self.git_executable_path)
        return module.git(repo, *args, **kwargs)

    def fixture_create(self, *args, **kwargs):
        kwargs.setdefault("isolate_indexed_config", True)
        kwargs.setdefault("git_executable_path", self.git_executable_path)
        return module.create(*args, **kwargs)

    def fixture_verify(self, *args, **kwargs):
        kwargs.setdefault("isolate_indexed_config", True)
        kwargs.setdefault("git_executable_path", self.git_executable_path)
        return module.verify(*args, **kwargs)

    def test_scoped_safe_directory_real_tag(self):
        root = self.repo.resolve()
        values = {"GIT_CONFIG_COUNT": "2", "GIT_CONFIG_KEY_0": "safe.directory",
                  "GIT_CONFIG_VALUE_0": root.as_posix(), "GIT_CONFIG_KEY_1": "safe.directory",
                  "GIT_CONFIG_VALUE_1": root.as_posix() + "/*"}
        env = dict(os.environ, **values)
        args = {"git_executable_path": self.git_executable_path,
                "allow_scoped_safe_directory": True}
        with mock.patch.object(os, "environ", env):
            with self.assertRaisesRegex(module.TagError, "GIT_CONTEXT_UNSAFE"):
                module.verify(root, "0.1.0", git_executable_path=self.git_executable_path)
            with self.assertRaisesRegex(module.TagError, "отсутствует тег"):
                module.verify(root, "0.1.0", **args)
            child = module.child_environment(scoped_repo=root)
            self.assertEqual(child["GIT_CONFIG_COUNT"], "1")
            self.assertEqual(child["GIT_CONFIG_VALUE_0"], root.as_posix())
            self.assertNotIn("GIT_CONFIG_VALUE_1", child)
            sha = module.create(root, "0.1.0", "Проверен локальный релиз", **args)
            self.assertEqual(module.verify(root, "0.1.0", **args), sha)
            self.assertEqual(env["GIT_CONFIG_COUNT"], "2")
        self.assertEqual(self.cmd("cat-file", "-t", "refs/tags/v0.1.0"), "tag")

    def test_scoped_safe_directory_rejects_broad_or_foreign_context(self):
        root = self.repo.resolve()
        config = {"GIT_CONFIG_COUNT": "2", "GIT_CONFIG_KEY_0": "safe.directory",
                  "GIT_CONFIG_VALUE_0": root.as_posix(), "GIT_CONFIG_KEY_1": "safe.directory",
                  "GIT_CONFIG_VALUE_1": root.as_posix() + "/*"}
        for update in ({"GIT_CONFIG_VALUE_0": "*"}, {"GIT_CONFIG_VALUE_1": "*"},
                       {"GIT_CONFIG_VALUE_0": root.parent.as_posix()},
                       {"GIT_CONFIG_VALUE_1": root.parent.as_posix() + "/*"},
                       {"GIT_CONFIG_KEY_1": "core.hooksPath"},
                       {"GIT_CONFIG_KEY_1": "credential.helper"},
                       {"GIT_CONFIG_COUNT": "3"}, {"GIT_CONFIG_KEY_2": "safe.directory"},
                       {"GIT_CONFIG_VALUE_0": ""}, {"GIT_CONFIG_VALUE_0": "~/repo"},
                       {"GIT_DIR": "fixture"}, {"GIT_ALLOW_PROTOCOL": "fixture"}):
            with self.subTest(keys=tuple(update)), mock.patch.object(os, "environ", {**config, **update}):
                with mock.patch.object(module.subprocess, "run") as run:
                    with self.assertRaises(module.TagError):
                        module.git(root, "rev-parse", "HEAD", allow_scoped_safe_directory=True,
                                   git_executable_path=self.git_executable_path)
                    run.assert_not_called()
        with mock.patch.object(os, "environ", config):
            with self.assertRaisesRegex(module.TagError, "OPT_IN_CONFLICT"):
                module.child_environment(scoped_repo=root, isolate_indexed_config=True)
        self.assertEqual(self.cmd("tag", "--list"), "")

    def test_missing_tag_rejected(self):
        with self.assertRaisesRegex(module.TagError, "RELEASE_NOT_TAGGED"):
            self.fixture_verify(self.repo, "0.1.0")

    def test_create_and_verify_annotated(self):
        sha = self.fixture_create(self.repo, "0.1.0", "Релиз 0.1.0 — проверена работа приложения")
        self.assertEqual(sha, self.fixture_verify(self.repo, "0.1.0"))
        self.assertEqual(self.cmd("cat-file", "-t", "refs/tags/v0.1.0"), "tag")
        self.assertEqual(sha, self.fixture_create(self.repo, "0.1.0", "Релиз повторно не создаётся"))

    def test_lightweight_tag_rejected(self):
        self.cmd("tag", "v0.1.0")
        with self.assertRaisesRegex(module.TagError, "не аннотирован"):
            self.fixture_verify(self.repo, "0.1.0")

    def test_wrong_target_rejected(self):
        self.fixture_create(self.repo, "0.1.0", "Релиз 0.1.0 — первая запись")
        (self.repo / "new.txt").write_text("changed", encoding="utf-8")
        self.cmd("add", "new.txt")
        self.cmd("commit", "-qm", "Добавлен дополнительный файл")
        with self.assertRaisesRegex(module.TagError, "не на HEAD"):
            self.fixture_verify(self.repo, "0.1.0")

    def test_namespaced_tag(self):
        sha = self.fixture_create(self.repo, "1.0.0", "Релиз навыка — закончена проверка", "microversion-release/")
        self.assertEqual(self.fixture_verify(self.repo, "1.0.0", "microversion-release/"), sha)

    def test_invalid_release_version(self):
        for number in ("0.0.0", "0.0.99", "0.0.100", "0.1.1", "v0.1.0", "../0.1.0"):
            with self.subTest(number=number):
                with self.assertRaises(module.TagError):
                    module.name_for(number)

    def test_existing_incorrect_tag_never_overwritten(self):
        self.cmd("tag", "v0.1.0")
        with self.assertRaisesRegex(module.TagError, "не аннотирован"):
            self.fixture_create(self.repo, "0.1.0", "Релиз 0.1.0 — всё готово")
        self.assertEqual(self.cmd("cat-file", "-t", "refs/tags/v0.1.0"), "commit")

    def test_expected_head_mismatch_refuses_before_tagging(self):
        previous = self.cmd("rev-parse", "HEAD")
        self.cmd("commit", "--allow-empty", "-qm", "Новый коммит")
        with self.assertRaisesRegex(module.TagError, "проверенным коммитом"):
            self.fixture_create(self.repo, "0.1.0", "Релиз — проверка SHA", expected_head=previous)
        self.assertEqual(self.cmd("tag", "--list", "v0.1.0"), "")

    def test_moved_head_does_not_tag_unverified_commit(self):
        previous = self.cmd("rev-parse", "HEAD")
        original = module.git

        def move_head(repo, *args, **kwargs):
            if args[0] == "tag":
                self.cmd("commit", "--allow-empty", "-qm", "Конкурентное изменение")
            return original(repo, *args, **kwargs)

        with mock.patch.object(module, "git", side_effect=move_head):
            with self.assertRaisesRegex(module.TagError, "проверенным коммитом"):
                self.fixture_create(self.repo, "0.1.0", "Релиз — проверка гонки")
        self.assertEqual(self.cmd("rev-parse", "refs/tags/v0.1.0^{commit}"), previous)
        self.assertNotEqual(self.cmd("rev-parse", "HEAD"), previous)

    def test_nested_tag_rejected(self):
        self.cmd("tag", "-a", "inner", "-m", "Внутренний тег")
        self.cmd("tag", "-a", "v0.1.0", "-m", "Внешний тег", "inner")
        with self.assertRaisesRegex(module.TagError, "не на HEAD напрямую"):
            self.fixture_verify(self.repo, "0.1.0")

    def test_alias_of_different_annotated_tag_rejected(self):
        self.cmd("tag", "-a", "other", "-m", "Другой тег")
        self.cmd("update-ref", "refs/tags/v0.1.0", self.cmd("rev-parse", "refs/tags/other"))
        with self.assertRaisesRegex(module.TagError, "имя объекта"):
            self.fixture_verify(self.repo, "0.1.0")

    def test_inherited_git_dir_and_worktree_cannot_redirect_tag(self):
        with tempfile.TemporaryDirectory() as folder:
            other = pathlib.Path(folder).resolve()
            subprocess.run(["git", "-C", str(other), "init", "-q"], check=True)
            subprocess.run(["git", "-C", str(other), "-c", "user.name=Test User",
                            "-c", "user.email=example@example.invalid", "commit",
                            "--allow-empty", "-qm", "Other fixture"], check=True)
            with mock.patch.object(os, "environ", {"GIT_DIR": str(other / ".git"),
                                              "GIT_WORK_TREE": str(self.repo.resolve())}):
                with self.assertRaisesRegex(module.TagError, "внешнее окружение"):
                    self.fixture_create(self.repo, "0.1.0", "Релиз — проверка окружения")
            self.assertEqual(self.cmd("tag", "--list"), "")
            result = subprocess.run(["git", "-C", str(other), "tag", "--list"],
                                    check=True, capture_output=True, text=True)
            self.assertEqual(result.stdout.strip(), "")

    def test_inherited_git_config_override_rejected(self):
        for overrides in ({"GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "core.worktree",
                           "GIT_CONFIG_VALUE_0": str(self.repo)},
                          {"GIT_NAMESPACE": "fixture"}, {"GIT_OBJECT_DIRECTORY": "fixture"}):
            with self.subTest(overrides=tuple(overrides)), mock.patch.object(os, 'environ', overrides):
                with self.assertRaisesRegex(module.TagError, "внешнее окружение"):
                    self.fixture_verify(self.repo, "0.1.0")

    def test_orphan_indexed_config_overrides_refused_before_git(self):
        for key in ("GIT_CONFIG_KEY_0", "GIT_CONFIG_VALUE_0", "GIT_CONFIG_KEY_unexpected"):
            with self.subTest(key=key), mock.patch.object(os, 'environ', {key: "synthetic"}):
                with mock.patch.object(module.subprocess, "run") as run:
                    with self.assertRaisesRegex(module.TagError, "GIT_CONTEXT_UNSAFE"):
                        self.fixture_create(self.repo, "0.1.0", "Релиз — проверка окружения")
                    run.assert_not_called()
        self.assertEqual(self.cmd("tag", "--list"), "")

    def test_unknown_and_restrictive_git_context_refused_before_git(self):
        for name, diagnostic in (
                ("GIT_ALLOW_PROTOCOL", "GIT_ALLOW_PROTOCOL"),
                ("GIT_PROTOCOL_FROM_USER", "GIT_PROTOCOL_FROM_USER"),
                ("GIT_NO_LAZY_FETCH", "GIT_NO_LAZY_FETCH"),
                ("GIT_TERMINAL_PROMPT", "GIT_TERMINAL_PROMPT"),
                ("GIT_OPTIONAL_LOCKS", "GIT_OPTIONAL_LOCKS"),
                ("GIT_PRIVATE_FIXTURE_MARKER", "GIT_CONTEXT_OTHER")):
            with self.subTest(name=name), mock.patch.object(os, 'environ', {name: "synthetic"}), \
                    mock.patch.object(module.subprocess, "run") as run:
                self.assertEqual(module.blocking_context_names(), [diagnostic])
                with self.assertRaisesRegex(module.TagError, "GIT_CONTEXT_UNSAFE"):
                    self.fixture_create(self.repo, "0.1.0", "Релиз — проверка окружения")
                run.assert_not_called()
        self.assertEqual(self.cmd("tag", "--list"), "")

    def test_unknown_git_name_and_value_redacted_in_context_cli(self):
        env = context_cli_fixture_env()
        env["GIT_PRIVATE_FIXTURE_MARKER"] = "synthetic private value"
        proc = subprocess.run([sys.executable, "-B", str(PATH), "context"],
                              env=env, capture_output=True, encoding="utf-8", check=False, timeout=15)
        self.assertEqual(proc.returncode, 1)
        self.assertNotIn("PRIVATE_FIXTURE_MARKER", proc.stdout + proc.stderr)
        self.assertNotIn("synthetic private value", proc.stdout + proc.stderr)
        self.assertEqual(json.loads(proc.stdout)["blocking_names"], ["GIT_CONTEXT_OTHER"])

    def test_context_cli_reports_names_only_without_git(self):
        env = context_cli_fixture_env()
        env.update({"GIT_CONFIG_COUNT": "synthetic private marker",
                    "GIT_CONFIG_KEY_0": "synthetic private marker",
                    "GIT_CONFIG_VALUE_private_marker": "synthetic private marker",
                    "GIT_PAGER": "synthetic private marker"})
        proc = subprocess.run([sys.executable, "-B", str(PATH), "context"],
                              env=env, capture_output=True, encoding="utf-8", check=False, timeout=15)
        self.assertEqual(proc.returncode, 1)
        self.assertNotIn("private marker", proc.stdout + proc.stderr)
        self.assertNotIn("private_marker", proc.stdout + proc.stderr)
        report = json.loads(proc.stdout)
        self.assertEqual(report["context_status"], "GIT_CONTEXT_UNSAFE")
        self.assertEqual(report["git_execution"], "NOT_EXECUTED")
        self.assertEqual(report["release_readiness"], "NOT_VERIFIED")
        self.assertEqual(report["blocking_names"], ["GIT_CONFIG_COUNT", "GIT_CONFIG_INDEXED_OTHER"])
        self.assertNotIn("GIT_PAGER", report["blocking_names"])

    def test_context_cli_without_blockers_does_not_prove_readiness(self):
        env = context_cli_fixture_env()
        proc = subprocess.run([sys.executable, "-B", str(PATH), "context"],
                              env=env, capture_output=True, encoding="utf-8", check=False, timeout=15)
        self.assertEqual(proc.returncode, 0)
        report = json.loads(proc.stdout)
        self.assertEqual(report["context_status"], "NO_BLOCKING_CONTEXT_OBSERVED")
        self.assertEqual(report["blocking_names"], [])
        self.assertEqual(report["release_readiness"], "NOT_VERIFIED")

    def test_git_child_receives_only_required_environment(self):
        synthetic = context_cli_fixture_env()
        synthetic.update({"TESSERA_PRIVATE_FIXTURE": "synthetic marker",
                          "GIT_COMMITTER_NAME": "Test Identity",
                          "GIT_PAGER": "synthetic marker",
                          "XDG_CONFIG_HOME": "synthetic config root"})
        with mock.patch.object(os, "environ", synthetic):
            with mock.patch.object(module.subprocess, "run") as run:
                run.return_value = subprocess.CompletedProcess([], 0, "", "")
                self.fixture_git(self.repo, "rev-parse", "HEAD")
                env = run.call_args.kwargs["env"]
                self.assertNotIn("TESSERA_PRIVATE_FIXTURE", env)
                self.assertNotIn("GIT_PAGER", env)
                self.assertEqual(env["GIT_COMMITTER_NAME"], "Test Identity")
                self.assertEqual(env["XDG_CONFIG_HOME"], "synthetic config root")
                self.assertEqual(set(env) - set(module.CHILD_ENV_KEYS), set(module.LOCAL_GIT_DEFAULTS))
                self.assertEqual({key: env[key] for key in module.LOCAL_GIT_DEFAULTS},
                                 module.LOCAL_GIT_DEFAULTS)
                self.assertIn("--no-pager", run.call_args.args[0])
                self.assertEqual(os.getenv("TESSERA_PRIVATE_FIXTURE"), "synthetic marker")


    def test_git_lookup_ignores_empty_and_relative_path(self):
        with self.assertRaisesRegex(module.TagError, "GIT_EXECUTABLE_NOT_ABSOLUTE"):
            module.git_executable("relative\\git.exe")
        with self.assertRaisesRegex(module.TagError, "GIT_EXECUTABLE_REQUIRED"):
            module.git_executable(None)

    def test_git_invocation_uses_absolute_executable_and_timeout(self):
        with mock.patch.object(module.subprocess, "run") as run:
            run.return_value = subprocess.CompletedProcess([], 0, "", "")
            self.fixture_git(self.repo, "rev-parse", "HEAD")
            argv = run.call_args.args[0]
            kwargs = run.call_args.kwargs
            self.assertTrue(pathlib.Path(argv[0]).is_absolute())
            self.assertEqual(kwargs["timeout"], module.GIT_TIMEOUT)
            self.assertEqual(kwargs["stdin"], subprocess.DEVNULL)
            self.assertIs(kwargs["shell"], False)

    def test_git_timeout_does_not_expose_diagnostics(self):
        with mock.patch.object(module.subprocess, "run", side_effect=subprocess.TimeoutExpired(
                ["git"], 60, output=b"synthetic private stdout", stderr=b"synthetic private stderr")):
            with self.assertRaisesRegex(module.TagError, "GIT_TIMEOUT") as caught:
                self.fixture_git(self.repo, "rev-parse", "HEAD")
            self.assertNotIn("synthetic private", str(caught.exception))

    def test_git_failure_does_not_expose_diagnostics(self):
        with mock.patch.object(module.subprocess, "run", return_value=subprocess.CompletedProcess(
                [], 1, "synthetic private stdout", "synthetic private stderr")):
            with self.assertRaisesRegex(module.TagError, "GIT_EXECUTION_FAILED") as caught:
                self.fixture_git(self.repo, "rev-parse", "HEAD")
            self.assertNotIn("synthetic private", str(caught.exception))

    def test_git_output_limit_applies_even_if_failure_allowed(self):
        with mock.patch.object(module, "MAX_GIT_OUTPUT", 10), mock.patch.object(
                module.subprocess, "run", return_value=subprocess.CompletedProcess([], 1, "123456", "12345")):
            with self.assertRaisesRegex(module.TagError, "GIT_OUTPUT_LIMIT"):
                self.fixture_git(self.repo, "rev-parse", "HEAD", check=False)

    def test_git_unavailable_fails_closed(self):
        with mock.patch.object(module, "git_executable", side_effect=OSError("synthetic private path")):
            with self.assertRaisesRegex(module.TagError, "GIT_EXECUTION_FAILED") as caught:
                self.fixture_git(self.repo, "rev-parse", "HEAD")
            self.assertNotIn("synthetic private", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
