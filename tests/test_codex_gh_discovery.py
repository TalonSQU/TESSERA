import hashlib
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


class HostedDiscoveryTests(unittest.TestCase):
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
            with self.assertRaisesRegex(ValueError, "^PROBE_CLEANUP$"):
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
            with self.assertRaisesRegex(ValueError, "blocked"):
                pilot.run(self.archive, self.dest, "")
        self.assertFalse(self.archive.exists())

    def test_workflow_is_manual_hosted_and_read_only(self):
        workflow = (pathlib.Path(__file__).resolve().parents[1] / ".github" / "workflows" /
                    "codex-gh-discovery-pilot.yml").read_text(encoding="utf-8")
        self.assertIn("\non:\n  workflow_dispatch:\n\npermissions:\n  contents: read\n", workflow)
        self.assertNotRegex(workflow, r"(?m)^\s+(?:push|pull_request|pull_request_target):")
        self.assertNotIn("write", workflow)
        self.assertNotIn("secrets.", workflow)
        self.assertIn("runs-on: windows-2022", workflow)
        actions = re.findall(r"(?m)^\s+uses: (\S+)", workflow)
        self.assertEqual(len(actions), 2)
        self.assertTrue(all(re.fullmatch(r"[^@]+@[0-9a-f]{40}", action) for action in actions))
        self.assertEqual(workflow.count("GH_TOKEN:"), 1)
        self.assertEqual(workflow.count("${{ github.token }}"), 1)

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
        self.assertEqual(result, dict.fromkeys(("initial", "force_reload", "fresh_process"), "PASS"))
        self.assertEqual([x[1:] for x in calls if len(x) == 4],
                         [(2, "skills/list", False), (3, "skills/list", True), (2, "skills/list", False)])
        self.assertEqual(sum(x[0] == "close" for x in calls), 2)


if __name__ == "__main__":
    unittest.main()
