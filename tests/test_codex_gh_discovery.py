import hashlib
import contextlib
import io
import pathlib
import re
import sys
import tarfile
import tempfile
import unittest
import zipfile
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "tools"))
import check_codex_gh_discovery as pilot
from check_official_local_install import InstallCheckError


class HostedDiscoveryTests(unittest.TestCase):
    def test_install_arms_verify_distinct_destinations_and_home_lock(self):
        for placement in ("DEFAULT", "CODEX_HOME"):
            with self.subTest(placement=placement):
                root = self.root / placement
                home, codex_home, repo = (root / part for part in ("home", "codex", "repo"))
                for directory in (home, codex_home, repo):
                    directory.mkdir(parents=True)
                lock = home / ".agents" / ".skill-lock.json"
                lock.parent.mkdir()
                lock.write_bytes(b"lock")
                stage = (home / ".agents" / "skills" if placement == "DEFAULT" else codex_home / "skills")
                result = mock.Mock(returncode=0)
                row = {"path": "skills/example", "ref": "refs/tags/example"}
                with mock.patch.object(pilot, "run_command", return_value=result) as command, \
                     mock.patch.object(pilot, "verify_lock") as verify_lock, \
                     mock.patch.object(pilot, "verify", return_value={"proof": 1}) as verify, \
                     mock.patch.object(pilot, "synthetic_at", return_value=codex_home / "control") as control, \
                     mock.patch.object(pilot, "observe_install", return_value={"initial": ("PASS", [])}) as observe:
                    observations = pilot.probe_arm("codex", "gh", home, codex_home, repo, {}, {},
                                                   self.root / "raw", {}, row, placement=placement)
                self.assertEqual(observations["observations"], {"initial": ("PASS", [])})
                metrics = observations["metrics"]
                self.assertEqual(metrics["gh_install_invocations"], 1)
                self.assertEqual(metrics["skills_list_requests"], 1)
                self.assertEqual(metrics["github_http_requests"], "NOT_MEASURED")
                for key in ("install_ms", "prepare_check_ms", "discovery_ms", "final_check_ms", "total_ms"):
                    self.assertGreaterEqual(metrics[key], 0)
                self.assertEqual(pilot.arm_report(observations)["metrics"], metrics)
                self.assertEqual(command.call_args.args[1][-2:], ["--dir", str(stage)])
                self.assertEqual(command.call_args.kwargs["cwd"], home)
                self.assertEqual([call.args[0] for call in verify_lock.call_args_list], [lock, lock])
                self.assertEqual([call.args[1] for call in verify.call_args_list], [stage, stage])
                control.assert_called_once_with(codex_home / "skills", "tessera-hosted-control")
                self.assertEqual(observe.call_args.args[3], stage / pilot.UPDATED / "SKILL.md")

    def test_source_counts_are_separate_from_native_http(self):
        report = pilot.source_request_metrics({"api_calls": 7}, {"download_api_calls": 36})
        self.assertEqual(report["total_gh_api_invocations"], 43)
        self.assertEqual(report["native_install_http_requests"], "NOT_MEASURED")
        for bad in (None, 0, -1, True, "7"):
            with self.subTest(bad=bad), self.assertRaisesRegex(pilot.HostedProbeError, "HOSTED_SOURCE_COUNTS"):
                pilot.source_request_metrics({"api_calls": bad}, {"download_api_calls": 36})

    def test_timing_uses_monotonic_clock_and_milliseconds(self):
        metrics = {}
        with mock.patch.object(pilot.time, "perf_counter_ns", side_effect=[10, 2_500_010]):
            result = pilot.timed(metrics, "phase_ms", lambda value: value + 1, 4)
        self.assertEqual(result, 5)
        self.assertEqual(metrics, {"phase_ms": 2})

    def test_explicit_arm_rejects_lock_change_during_discovery(self):
        home, codex_home, repo = (self.root / part for part in ("home", "codex", "repo"))
        lock = home / ".agents" / ".skill-lock.json"
        lock.parent.mkdir(parents=True)
        lock.write_bytes(b"before")

        def mutate(*args):
            lock.write_bytes(b"after")
            return {"initial": ("PASS", [])}

        with mock.patch.object(pilot, "run_command", return_value=mock.Mock(returncode=0)), \
             mock.patch.object(pilot, "verify_lock"), \
             mock.patch.object(pilot, "verify", return_value={"proof": 1}), \
             mock.patch.object(pilot, "synthetic_at", return_value=codex_home / "control"), \
             mock.patch.object(pilot, "observe_install", side_effect=mutate):
            with self.assertRaisesRegex(pilot.HostedProbeError, "HOSTED_INSTALL_CHANGED"):
                pilot.probe_arm("codex", "gh", home, codex_home, repo, {}, {}, self.root / "raw", {},
                                {"path": "skills/example", "ref": "refs/tags/example"}, placement="CODEX_HOME")

    def test_discovery_evidence_is_bounded_and_does_not_expose_paths(self):
        expected = self.root / "expected" / "SKILL.md"
        response = {"data": [{"skills": [
            {"name": pilot.UPDATED, "scope": "repo", "enabled": True,
             "path": str(self.root / "private" / "SKILL.md")},
            {"name": pilot.UPDATED, "scope": "user", "enabled": False, "path": str(expected)},
            {"name": "unrelated-private-name", "scope": "user", "path": "private"},
            {"name": pilot.UPDATED, "scope": "private-scope", "path": None},
        ]}]}
        evidence = pilot.discovery_evidence(response, pilot.UPDATED, expected)
        self.assertEqual(evidence, ["OTHER:UNKNOWN:UNKNOWN", "REPO:OTHER:ENABLED", "USER:EXPECTED:DISABLED"])
        self.assertNotIn(str(self.root), repr(evidence))
        self.assertEqual(pilot.discovery_evidence({"data": [{"skills": []}]}, pilot.UPDATED, expected), [])

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = pathlib.Path(self.tmp.name)
        self.archive = self.root / "input.tar.gz"
        self.dest = self.root / "codex.exe"
        self.package = self.root / "package"

    def make_archive(self, names, link=False):
        with tarfile.open(self.archive, "w:gz") as tar:
            for name in names:
                entry = tarfile.TarInfo(name)
                if link:
                    entry.type = tarfile.SYMTYPE
                    entry.linkname = "elsewhere"
                    tar.addfile(entry)
                else:
                    entry.size = 4
                    tar.addfile(entry, io.BytesIO(b"test"))
        return hashlib.sha256(self.archive.read_bytes()).hexdigest()

    def test_version_timeout_is_a_fixed_phase_code(self):
        private = "private path and credential"
        timeout = pilot.subprocess.TimeoutExpired(private, 60)
        failure = InstallCheckError("INSTALL_PROCESS_UNAVAILABLE_TIMEOUT")
        failure.__cause__ = timeout
        with self.assertRaisesRegex(pilot.HostedProbeError, "^HOSTED_CODEX_VERSION_TIMEOUT$"):
            pilot.checked("HOSTED_CODEX_VERSION", mock.Mock(side_effect=failure))

    def test_untrusted_exception_text_never_becomes_a_phase_code(self):
        for error in (OSError("private path"), pilot.HostedProbeError("private token")):
            with self.subTest(error=type(error).__name__):
                with self.assertRaisesRegex(pilot.HostedProbeError, "^HOSTED_FIXTURE$"):
                    pilot.checked("HOSTED_FIXTURE", mock.Mock(side_effect=error))
        with self.assertRaisesRegex(pilot.HostedProbeError, "^HOSTED_GH_VERSION_TIMEOUT$"):
            pilot.checked("HOSTED_GH_VERSION", mock.Mock(
                side_effect=pilot.subprocess.TimeoutExpired("private command", 60)))

    def test_cleanup_preserves_original_failure_without_private_output(self):
        @contextlib.contextmanager
        def broken_cleanup(**kwargs):
            try:
                yield self.root
            finally:
                raise OSError("private path and credential")

        with mock.patch.object(pilot, "disposable_directory", broken_cleanup):
            with self.assertRaisesRegex(pilot.HostedProbeError, "^HOSTED_CODEX_VERSION$"):
                with pilot.hosted_directory(self.root):
                    raise pilot.HostedProbeError("HOSTED_CODEX_VERSION")
            with self.assertRaisesRegex(pilot.HostedProbeError, "^HOSTED_CLEANUP$"):
                with pilot.hosted_directory(self.root):
                    pass

    def test_hash_is_checked_before_extract(self):
        self.make_archive(["bin/codex.exe"])
        with self.assertRaisesRegex(pilot.HostedProbeError, "HOSTED_ARCHIVE_HASH"):
            pilot.extract_codex(self.archive, self.package, "0" * 64)
        self.assertFalse(self.package.exists())

    def test_hosted_cleanup_retries_sharing_violation(self):
        temporary = mock.MagicMock()
        temporary.name = str(self.root / "hosted")
        temporary.cleanup.side_effect = [PermissionError("sharing violation"), None]
        with mock.patch.object(pilot, "windows_runner_temp", return_value=self.root), \
             mock.patch("check_codex_discovery_pilot.tempfile.TemporaryDirectory", return_value=temporary) as create, \
             mock.patch("check_codex_discovery_pilot.time.sleep") as sleep, \
             mock.patch.object(pilot, "extract_codex", side_effect=pilot.HostedProbeError("HOSTED_ARCHIVE")):
            with self.assertRaisesRegex(pilot.HostedProbeError, "HOSTED_ARCHIVE"):
                pilot.run(self.archive, self.archive, "fixture-token")
        create.assert_called_once_with(prefix="tessera-hosted-discovery-", dir=self.root)
        self.assertEqual(temporary.cleanup.call_count, 2)
        sleep.assert_called_once_with(0.1)

    def test_hosted_cleanup_exhaustion_blocks_without_exposing_path(self):
        temporary = mock.MagicMock()
        temporary.name = str(self.root / "hosted")
        temporary.cleanup.side_effect = PermissionError(str(self.root))
        with mock.patch.object(pilot, "windows_runner_temp", return_value=self.root), \
             mock.patch("check_codex_discovery_pilot.tempfile.TemporaryDirectory", return_value=temporary), \
             mock.patch("check_codex_discovery_pilot.time.sleep") as sleep, \
             mock.patch.object(pilot, "extract_codex", side_effect=pilot.HostedProbeError("HOSTED_ARCHIVE")):
            with self.assertRaisesRegex(pilot.HostedProbeError, "^HOSTED_ARCHIVE$"):
                pilot.run(self.archive, self.archive, "fixture-token")
        self.assertEqual(temporary.cleanup.call_count, 10)
        self.assertEqual(sum(call.args[0] for call in sleep.call_args_list), 28.7)

    def test_only_unique_regular_member_is_copied(self):
        digest = self.make_archive(["bin/codex.exe", "codex-resources/other.txt"])
        executable = pilot.extract_codex(self.archive, self.package, digest)
        self.assertEqual(executable.read_bytes(), b"test")
        self.assertEqual((self.package / "codex-resources" / "other.txt").read_bytes(), b"test")
        with self.assertRaises(FileExistsError):
            pilot.extract_codex(self.archive, self.package, digest)

    def test_rejects_duplicate_traversal_and_link(self):
        for names, link in ((["bin/codex.exe", "bin/CODEX.exe"], False),
                            (["../bin/codex.exe"], False), (["bin/codex.exe"], True)):
            with self.subTest(names=names, link=link):
                digest = self.make_archive(names, link)
                with self.assertRaisesRegex(pilot.HostedProbeError, "HOSTED_ARCHIVE_MEMBER"):
                    pilot.extract_codex(self.archive, self.package, digest)
                self.assertFalse(self.package.exists())

    def test_gh_zip_requires_pinned_unique_safe_member(self):
        archive = self.root / "gh.zip"
        with zipfile.ZipFile(archive, "w") as z:
            z.writestr("package/bin/gh.exe", b"gh")
        digest = hashlib.sha256(archive.read_bytes()).hexdigest()
        with self.assertRaisesRegex(pilot.HostedProbeError, "HOSTED_ARCHIVE_HASH"):
            pilot.extract_gh(archive, self.dest, "0" * 64)
        pilot.extract_gh(archive, self.dest, digest)
        self.assertEqual(self.dest.read_bytes(), b"gh")
        self.dest.unlink()
        with zipfile.ZipFile(archive, "w") as z:
            z.writestr("../bin/gh.exe", b"gh")
        digest = hashlib.sha256(archive.read_bytes()).hexdigest()
        with self.assertRaisesRegex(pilot.HostedProbeError, "HOSTED_ARCHIVE_MEMBER"):
            pilot.extract_gh(archive, self.dest, digest)
        self.assertFalse(self.dest.exists())

    def test_local_execution_is_blocked_before_inputs_are_used(self):
        with mock.patch.object(pilot, "windows_runner_temp", side_effect=ValueError("blocked")):
            with self.assertRaisesRegex(pilot.HostedProbeError, "^HOSTED_RUNNER$"):
                pilot.run(self.archive, self.dest, "")
        self.assertFalse(self.archive.exists())

    def test_workflow_is_manual_hosted_and_read_only(self):
        workflow = (pathlib.Path(__file__).resolve().parents[1] / ".github" / "workflows" /
                    "codex-gh-discovery-pilot.yml").read_text(encoding="utf-8")
        self.assertIn("\non:\n  workflow_dispatch:\n    inputs:\n", workflow)
        self.assertIn("\npermissions:\n  contents: read\n", workflow)
        self.assertIn("type: boolean\n        default: false", workflow)
        self.assertIn("TESSERA_FOUR_SKILLS: ${{ inputs.four_skills }}", workflow)
        self.assertNotRegex(workflow, r"(?m)^\s+(?:push|pull_request|pull_request_target):")
        self.assertNotIn("write", workflow)
        self.assertNotIn("secrets.", workflow)
        self.assertIn("runs-on: windows-2022", workflow)
        actions = re.findall(r"(?m)^\s+uses: (\S+)", workflow)
        self.assertEqual(len(actions), 2)
        self.assertTrue(all(re.fullmatch(r"[^@]+@[0-9a-f]{40}", action) for action in actions))
        self.assertEqual(workflow.count("GH_TOKEN:"), 1)
        self.assertEqual(workflow.count("${{ github.token }}"), 1)

    def test_observe_preserves_primary_error_when_close_fails(self):
        for close_error in (OSError("private path"), pilot.subprocess.TimeoutExpired("private", 8)):
            with self.subTest(error=type(close_error).__name__):
                server = mock.Mock()
                server.initialize.side_effect = pilot.HostedProbeError("HOSTED_CONTROL")
                server.close.side_effect = close_error
                with mock.patch.object(pilot, "Server", return_value=server):
                    with self.assertRaisesRegex(pilot.HostedProbeError, "^HOSTED_CONTROL$"):
                        pilot.observe_install("codex", self.root, {}, self.root / "skill", self.root / "control")
                server.close.assert_called_once()

    def test_successful_observation_with_failed_close_is_blocked(self):
        server = mock.Mock()
        server.close.side_effect = OSError("private path")
        with mock.patch.object(pilot, "Server", return_value=server), \
             mock.patch.object(pilot, "observed_user_scope", return_value="PASS"):
            with self.assertRaisesRegex(pilot.HostedProbeError, "^HOSTED_DISCOVERY$"):
                pilot.checked("HOSTED_DISCOVERY", pilot.observe_install, "codex", self.root, {},
                              self.root / "skill", self.root / "control")
        server.close.assert_called_once()

    def test_reload_uses_same_server_and_fresh_uses_new_server(self):
        calls = []

        class FakeServer:
            def __init__(self, executable, repo, env):
                self.index = len(calls)
                calls.append(("start", env))

            def initialize(self):
                pass

            def request(self, number, method, params):
                calls.append((self.index, number, method, params.get("forceReload", False)))
                return {"data": [{"skills": [
                    {"name": pilot.UPDATED, "scope": "user", "enabled": True,
                     "path": str(self_outer.root / "skill")},
                    {"name": "tessera-hosted-control", "scope": "user", "enabled": True,
                     "path": str(self_outer.root / "control")}]}]}

            def close(self):
                calls.append(("close",))

        self_outer = self
        with mock.patch.object(pilot, "Server", FakeServer):
            result = pilot.observe_install("codex", self.root, {}, self.root / "skill",
                                           self.root / "control")
        self.assertEqual(result, dict.fromkeys(("initial", "force_reload", "fresh_process"),
                                               ("PASS", ["USER:EXPECTED:ENABLED"])))
        self.assertEqual([x[1:] for x in calls if len(x) == 4],
                         [(2, "skills/list", False), (3, "skills/list", True), (2, "skills/list", False)])
        self.assertEqual(sum(x[0] == "close" for x in calls), 2)


if __name__ == "__main__":
    unittest.main()
