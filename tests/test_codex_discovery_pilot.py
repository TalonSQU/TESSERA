"""Offline contract checks for the disposable Codex discovery probe."""
import pathlib
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "tools"))
import check_codex_discovery_pilot as pilot


class DiscoveryProbeTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = pathlib.Path(temporary.name)
        self.path = self.root / "example" / "SKILL.md"
        self.expected = {"example": self.path}
        self.row = {"name": "example", "path": str(self.path), "scope": "repo", "enabled": True}

    def test_exact_enabled_repo_identity(self):
        pilot.observed({"data": [{"skills": [self.row]}]}, self.expected)
        for rows in ([], [self.row, self.row], [{**self.row, "enabled": False}],
                     [{**self.row, "scope": "user"}], [{**self.row, "path": str(self.root / "other")}]):
            with self.subTest(rows=rows), self.assertRaises(pilot.ProbeError):
                pilot.observed({"data": [{"skills": rows}]}, self.expected)

    def test_other_scope_collision_is_reported_without_selecting_it(self):
        response = {"data": [{"skills": [self.row, {**self.row, "scope": "user"}]}]}
        self.assertTrue(pilot.observed(response, self.expected))

    def test_user_scope_observation_requires_exact_enabled_identity(self):
        row = {**self.row, "scope": "user"}
        response = lambda rows: {"data": [{"skills": rows}]}
        self.assertEqual(pilot.observed_user_scope(response([]), self.expected), "NOT_OBSERVED")
        self.assertEqual(pilot.observed_user_scope(response([row]), self.expected), "PASS")
        for rows in ([row, row], [{**row, "enabled": False}],
                     [{**row, "path": str(self.root / "other")}]):
            with self.subTest(rows=rows), self.assertRaises(pilot.ProbeError):
                pilot.observed_user_scope(response(rows), self.expected)

    def test_user_scope_probe_checks_control_on_each_process_and_reload(self):
        calls = []

        class FakeServer:
            def __init__(self, executable, cwd, env):
                self.env = env

            def initialize(self):
                pass

            def request(self, number, method, options):
                calls.append((number, method, options.get("forceReload", False)))
                skills = pathlib.Path(self.env["CODEX_HOME"]) / "skills"
                rows = [{"name": p.parent.name, "scope": "user", "enabled": True,
                         "path": str(p)} for p in skills.glob("*/SKILL.md")]
                return {"data": [{"skills": rows}]}

            def close(self):
                pass

        executable = self.root / ("codex.exe" if os.name == "nt" else "codex")
        executable.write_bytes(b"fixture")
        with mock.patch.object(pilot, "Server", FakeServer):
            result = pilot.probe_user_scope(executable.resolve())
        self.assertEqual(calls, [(2, "skills/list", False), (3, "skills/list", True),
                                 (2, "skills/list", False)])
        for phase in ("initial", "force_reload", "fresh_process"):
            self.assertEqual(result[phase], {"agents": "NOT_OBSERVED", "codex_home": "PASS"})
        self.assertEqual(result["owner_user_scope"], "NOT_VERIFIED")
        self.assertFalse(result["production_apply"])

        with mock.patch.object(FakeServer, "request", return_value={"data": [{"skills": []}]}), \
             mock.patch.object(pilot, "Server", FakeServer):
            with self.assertRaisesRegex(pilot.ProbeError, "PROBE_USER_CONTROL"):
                pilot.probe_user_scope(executable.resolve())

    def test_tessera_self_source_is_copied_exactly(self):
        path, digest = pilot.tessera_skill(self.root)
        source = pilot.ROOT / "skills" / "repository-workflow" / "SKILL.md"
        import hashlib
        self.assertEqual(path.read_bytes(), source.read_bytes())
        self.assertEqual(digest, hashlib.sha256(source.read_bytes()).hexdigest())

    def test_malformed_group_fails_with_bounded_error(self):
        with self.assertRaises(pilot.ProbeError):
            pilot.observed({"data": [None]}, self.expected)

    def test_synthetic_skill_uses_valid_frontmatter(self):
        path = pilot.synthetic_skill(self.root, "example")
        self.assertEqual(path.read_text(encoding="utf-8").splitlines()[:3],
                         ["---", "name: example", "description: Synthetic discovery probe example"])

    def test_probe_rejects_relative_executable(self):
        with self.assertRaisesRegex(pilot.ProbeError, "PROBE_EXECUTABLE"):
            pilot.probe(pathlib.Path("codex"))

    def test_self_source_rejects_hardlink(self):
        source = self.root / "source"
        folder = source / "skills" / "repository-workflow"
        folder.mkdir(parents=True)
        outside = self.root / "outside.md"
        outside.write_bytes(b"---\nname: repository-workflow\ndescription: Fixture\n---\n")
        try:
            os.link(outside, folder / "SKILL.md")
        except OSError:
            self.skipTest("Hardlinks unavailable")
        with mock.patch.object(pilot, "ROOT", source), self.assertRaises(pilot.ProbeError):
            pilot.tessera_skill(self.root)

    def test_close_cleans_process_when_stdin_close_fails(self):
        server = pilot.Server.__new__(pilot.Server)
        server.process = mock.Mock()
        server.process.stdin.close.side_effect = BrokenPipeError()
        server.process.wait.side_effect = [subprocess.TimeoutExpired("fixture", 8), 0]
        server.thread = mock.Mock()
        server.thread.is_alive.return_value = False
        server.close()
        server.process.kill.assert_called_once()
        self.assertEqual(server.process.wait.call_count, 2)
        server.process.stdout.close.assert_called_once()

    def test_native_launch_failure_is_classified_without_os_details(self):
        with mock.patch.object(pilot.subprocess, "Popen", side_effect=OSError("private detail")):
            with self.assertRaisesRegex(pilot.ProbeError, "^PROBE_PROCESS_START$"):
                pilot.Server("codex", self.root, {})

    def test_broken_request_pipe_is_classified_without_os_details(self):
        server = pilot.Server.__new__(pilot.Server)
        server.process = mock.Mock()
        server.process.stdin.write.side_effect = BrokenPipeError("private detail")
        with self.assertRaisesRegex(pilot.ProbeError, "^PROBE_PIPE_WRITE$"):
            server.send({"method": "initialized"})

    def test_temporary_cleanup_retries_only_permission_errors(self):
        temporary = mock.Mock()
        temporary.name = str(self.root)
        temporary.cleanup.side_effect = [PermissionError(), None]
        with mock.patch.object(pilot.tempfile, "TemporaryDirectory", return_value=temporary), \
             mock.patch.object(pilot.time, "sleep") as sleep:
            with pilot.disposable_directory() as folder:
                self.assertEqual(folder, self.root)
        self.assertEqual(temporary.cleanup.call_count, 2)
        sleep.assert_called_once()

    def test_persistent_cleanup_failure_is_bounded(self):
        temporary = mock.Mock()
        temporary.name = str(self.root)
        temporary.cleanup.side_effect = PermissionError()
        with mock.patch.object(pilot.tempfile, "TemporaryDirectory", return_value=temporary), \
             mock.patch.object(pilot.time, "sleep"):
            with self.assertRaisesRegex(pilot.ProbeError, "^PROBE_CLEANUP$"):
                with pilot.disposable_directory():
                    pass
        self.assertEqual(temporary.cleanup.call_count, len(pilot.CLEANUP_DELAYS) + 1)

    def test_cleanup_allows_late_windows_handle_release(self):
        temporary = mock.Mock()
        temporary.name = str(self.root)
        elapsed = 0

        def cleanup():
            if elapsed < 20:
                raise PermissionError("sharing violation")

        def sleep(delay):
            nonlocal elapsed
            elapsed += delay

        temporary.cleanup.side_effect = cleanup
        with mock.patch.object(pilot.tempfile, "TemporaryDirectory", return_value=temporary), \
             mock.patch.object(pilot.time, "sleep", side_effect=sleep):
            with pilot.disposable_directory():
                pass
        self.assertGreaterEqual(elapsed, 20)
        self.assertLessEqual(elapsed, 40)

    def test_first_and_fresh_discovery_do_not_force_reload(self):
        calls = []

        class FakeServer:
            def __init__(self, *args):
                pass

            def initialize(self):
                pass

            def request(self, number, method, params):
                calls.append((method, dict(params)))
                return {}

            def close(self):
                pass

        executable = self.root / "codex.exe"
        executable.touch()
        with mock.patch.object(pilot, "Server", FakeServer), \
             mock.patch.object(pilot, "observed", return_value=False), \
             mock.patch.object(pilot.shutil, "which", return_value="git"), \
             mock.patch.object(pilot.subprocess, "run"):
            pilot.probe(executable)
        self.assertEqual([method for method, _ in calls], ["skills/list"] * 3)
        self.assertFalse(calls[0][1].get("forceReload", False))
        self.assertTrue(calls[1][1]["forceReload"])
        self.assertFalse(calls[2][1].get("forceReload", False))

    def test_catalog_copy_uses_exact_validated_sources(self):
        source = self.root / "source"
        target = self.root / "target"
        source.mkdir()
        target.mkdir()
        rows = []
        for name in ("alpha", "beta"):
            folder = source / "skills" / name
            folder.mkdir(parents=True)
            (folder / "SKILL.md").write_text(f"---\nname: {name}\ndescription: Fixture\n---\n",
                                             encoding="utf-8")
            rows.append({"id": name, "path": f"skills/{name}", "version": "0.0.1",
                         "ref": f"refs/tags/{name}/v0.0.1"})
        (source / "CATALOG.json").write_text(json.dumps(
            {"schema_version": 1, "repository": "TalonSQU/TESSERA", "skills": rows}), encoding="utf-8")
        paths, digest = pilot.catalog_skills(target, source)
        self.assertEqual(list(paths), ["alpha", "beta"])
        expected = hashlib.sha256()
        for name, path in paths.items():
            raw = (source / "skills" / name / "SKILL.md").read_bytes()
            self.assertEqual(path.read_bytes(), raw)
            expected.update(name.encode() + b"\0" + hashlib.sha256(raw).digest())
        self.assertEqual(digest, expected.hexdigest())

    def test_catalog_copy_rejects_mismatched_frontmatter(self):
        source = self.root / "source"
        folder = source / "skills" / "alpha"
        folder.mkdir(parents=True)
        (folder / "SKILL.md").write_text("---\nname: other\n---\n", encoding="utf-8")
        (source / "CATALOG.json").write_text(json.dumps({"schema_version": 1,
            "repository": "TalonSQU/TESSERA", "skills": [{"id": "alpha", "path": "skills/alpha",
            "version": "0.0.1", "ref": "refs/tags/alpha/v0.0.1"}]}), encoding="utf-8")
        with self.assertRaises(pilot.ProbeError):
            pilot.catalog_skills(self.root, source)

    @unittest.skipUnless(os.name == "nt", "Windows junction policy")
    def test_catalog_copy_rejects_junction_source(self):
        source, outside = self.root / "source", self.root / "outside"
        source.mkdir()
        outside.mkdir()
        junction = source / "skills"
        result = subprocess.run(["cmd", "/d", "/c", "mklink", "/J", str(junction), str(outside)],
                                capture_output=True)
        if result.returncode:
            self.skipTest("Junction creation unavailable")
        try:
            with self.assertRaisesRegex(ValueError, "PROFILE_LINK_OR_IDENTITY"):
                pilot.catalog_skills(self.root, source)
        finally:
            junction.rmdir()

    @unittest.skipUnless(os.name == "nt", "Windows executable policy")
    def test_windows_rejects_command_wrappers(self):
        wrapper = self.root / "codex.cmd"
        wrapper.write_text("echo synthetic", encoding="utf-8")
        with self.assertRaisesRegex(pilot.ProbeError, "PROBE_EXECUTABLE"):
            pilot.probe(wrapper)
